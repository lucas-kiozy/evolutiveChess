"""Laço evolutivo: partidas em paralelo, seleção, cruzamento e mutação.

Para reduzir o ruído da aptidão (poucas partidas fazem a ordem das Lunas sair quase
por sorteio), três medidas aprovadas pelo Lucas, seguindo a literatura sobre
algoritmos genéticos com avaliação ruidosa:

- cada Luna joga ``games_per_luna`` partidas por geração (padrão 18);
- a elite carrega os resultados das gerações anteriores, então sua pontuação é a
  média de mais partidas (média ao longo do tempo; Jin e Branke, 2005);
- parte das partidas é contra campeãs de gerações passadas, o "hall of fame" de
  Rosin e Belew (1997), que dá adversárias fixas e mostra se há progresso.

Depois da análise de 2026-10-08, o Lucas decidiu ordenar as Lunas pela força
estimada com Bradley–Terry (``luna.ranking``), e não mais pela soma da régua. Quando
a última vaga da elite fica separada da seguinte por menos que o erro das duas, elas
jogam ``boundary_games`` partidas extras pareadas antes de fechar a elite: é a ideia
das corridas, que gastam partidas onde a decisão está em jogo (Maron e Moore, 1997,
Artificial Intelligence Review 11:193-225).

Referências: Y. Jin, J. Branke, "Evolutionary optimization in uncertain
environments: a survey", IEEE Trans. Evolutionary Computation 9(3):303-317, 2005.
C. D. Rosin, R. K. Belew, "New methods for competitive coevolution", Evolutionary
Computation 5(1):1-29, 1997.
"""

from __future__ import annotations

import datetime
import hashlib
import math
import random
import subprocess
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path
from typing import Callable, Optional

from luna.fitness import RESULT_POINTS, Stats, collect_stats, rank, resign_bonus_games, sort_key
from luna.genome import Genome, crossover, mutate
from luna.match import GameRecord, MatchConfig, play_game
from luna.openings import BOOK
from luna.pgn import games_to_pgn
from luna.ranking import Strength, bradley_terry, game_results, results_of
from luna.search import MOVE_TIME_LIMIT, SearchConfig
from luna.storage import RunStorage

#: Escala de profundidade do treino, em meios-lances por lance da Luna: 2 do lance
#: 1 ao 10, 3 do 11 ao 29, 4 do 30 ao 45 e 5 do 46 em diante (decisão do Lucas em
#: 2026-10-31; antes era 2 com 3 só nos lances 8 a 12).
TRAINING_SCHEDULE: tuple[tuple[int, int], ...] = ((1, 2), (11, 3), (30, 4), (46, 5))
#: Nós por lance no treino, a partir do treino-v5 (revisão do AG de 2026-11-28,
#: aprovada pelo Lucas): de ~10 s a ~20 s, conforme a máquina (10 a 19 mil nós/s,
#: medidos em 2026-11-27 e 2026-11-28), perto dos 14 s de antes. Com nós em vez de
#: relógio a aptidão não depende da carga da máquina e a mesma semente reproduz a partida.
#: Na prática o limite quase nunca atua: com a escala de profundidade acima, as buscas do
#: treino-v5 usaram no máximo ~49 a 103 mil nós (revisão de 2026-11-30). Quem limita o
#: treino é a profundidade fixa, e não os nós; as partidas oficiais chegam a ~6 camadas.
TRAINING_NODE_LIMIT = 200_000
#: Busca padrão do treino.
TRAINING_SEARCH = SearchConfig(
    depth=2, noise=5.0, schedule=TRAINING_SCHEDULE, node_limit=TRAINING_NODE_LIMIT
)
#: Busca do treino-v5 (``luna-treinos/treino_v5.py``): a do treino com a poda por lance
#: nulo ligada (decisão do Lucas em 2026-11-29). É a busca "treino" da etapa rápida da
#: catraca e do confronto de genes.
TRAINING_SEARCH_V5 = replace(TRAINING_SEARCH, null_move=True)
#: Busca dos treinos até o treino-v4, com ``MOVE_TIME_LIMIT`` (14 s) por lance.
LEGACY_TRAINING_SEARCH = SearchConfig(
    depth=2, noise=5.0, schedule=TRAINING_SCHEDULE, time_limit=MOVE_TIME_LIMIT
)
RANKINGS = ("bradley_terry", "regua")

#: Valores das opções novas para configurações salvas antes delas (treinos até o
#: treino-v4): reproduzem como esses treinos rodavam. Cada opção nova que muda a
#: aptidão ou a variação entra aqui, para não mudar um treino em andamento.
LEGACY_CONFIG: dict = {
    "frozen": False,
    "paired": False,
    "integer_mutation_rate": None,
    "mutation_boundary": "clip",
    "resign_win_points": RESULT_POINTS["resign_win"],
    "elite_fresh": False,
}


@dataclass
class EvolutionConfig:
    population: int = 16
    elite: int = 2  # melhores copiados intactos para a próxima geração
    tournament_size: int = 3
    mutation_rate: float = 0.2  # chance de cada gene mutar
    mutation_scale: float = 0.05  # desvio da mutação, fração da faixa do gene
    games_per_luna: int = 18  # partidas de cada Luna por geração (par: cores trocadas)
    hall_of_fame: int = 2  # campeãs passadas que cada Luna enfrenta (2 partidas cada)
    workers: int = 0  # 0 = número de CPUs
    seed: int = 42
    ranking: str = "bradley_terry"  # ou "regua": soma da régua com os desempates
    boundary_games: int = 8  # partidas extras na fronteira da elite (par; 0 desliga)
    prior_games: float = 12.0  # partidas virtuais contra a média (Bradley–Terry)
    # Vitória por desistência. Desde a revisão de 2026-11-28 (aprovada pelo Lucas) vale
    # o mesmo que a vitória: o bônus de +1 entrava na aptidão sem medir força, e o
    # gatilho de desistência depende da escala da avaliação de cada genoma.
    resign_win_points: float = RESULT_POINTS["win"]
    match: MatchConfig = field(default_factory=lambda: MatchConfig(search=TRAINING_SEARCH))
    # Treino congelado (a partir do treino-v5): a configuração salva é lida como está,
    # sem migrações; mudou busca, limite ou avaliação, começa um treino novo.
    frozen: bool = True
    run_tag: str = ""  # prefixo dos ids das Lunas; vazio = sem prefixo (treinos antigos)
    origin: Optional[dict] = None  # de onde veio a população inicial (treino, geração)
    # Pares com a mesma abertura do livro e os mesmos lances aleatórios, cores trocadas,
    # em todas as partidas da geração, como já era na fronteira e na catraca (números
    # aleatórios comuns; Glasserman e Yao 1992, Management Science 38(6):884-908).
    # Medido no treino: ~10% menos variância por par, sem custo.
    paired: bool = True
    # Taxa de mutação própria dos genes inteiros (None = mutation_rate): um passo de 1 em
    # check_extension era 25% a 50% da faixa, e 10% dos filhos perdiam o valor bom.
    integer_mutation_rate: Optional[float] = 0.05
    mutation_boundary: str = "reflect"  # ou "clip": recorte nos limites (treinos antigos)
    # Elite sem o "ruído congelado": quem acabou de entrar na elite não leva as partidas
    # da geração em que foi escolhida (a sorte que a elegeu); quem continua acumula só as
    # partidas jogadas depois de entrar. Na simulação de 2026-11-28
    # (tools/simular_elite.py) a resposta à seleção ficou igual e a fração de cópias da
    # elite que seguem no top-2 caiu de ~29% para ~12%, perto do que o reteste prevê.
    elite_fresh: bool = True

    def __post_init__(self) -> None:
        if self.population < 2 or self.population % 2:
            raise ValueError("population deve ser par e >= 2")
        if not 0 <= self.elite < self.population:
            raise ValueError("elite deve estar entre 0 e population - 1")
        if self.games_per_luna < 2 or self.games_per_luna % 2:
            raise ValueError("games_per_luna deve ser par e >= 2")
        if not 0 <= 2 * self.hall_of_fame <= self.games_per_luna:
            raise ValueError("hall_of_fame deve caber em games_per_luna (2 partidas cada)")
        if self.ranking not in RANKINGS:
            raise ValueError(f"ranking deve ser um de {RANKINGS}")
        if self.boundary_games < 0 or self.boundary_games % 2:
            raise ValueError("boundary_games deve ser par e >= 0")

    @property
    def scale(self) -> dict[str, float]:
        """A régua deste treino: 5/2/-1 e a vitória por desistência."""
        return {**RESULT_POINTS, "resign_win": self.resign_win_points}

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "EvolutionConfig":
        d = dict(d)
        d.pop("code", None)  # SHA do código no início do treino (só informativo)
        d.pop("code_trees", None)  # hashes de árvore do código (conferidos na retomada)
        if d.get("frozen"):
            # Treino congelado: nenhuma migração, nenhum padrão novo.
            m = dict(d.pop("match", {}))
            m["search"] = SearchConfig.from_dict(m.get("search", {}))
            if isinstance(m.get("black_search"), dict):
                m["black_search"] = SearchConfig.from_dict(m["black_search"])
            return cls(match=MatchConfig(**m), **d)
        for key, value in LEGACY_CONFIG.items():
            d.setdefault(key, value)
        d.pop("fallback", None)  # opção antiga, substituída pela régua 5/2/-1
        if "rounds" in d:  # treinos antigos: 2 partidas por rodada e sem hall of fame
            d["games_per_luna"] = 2 * d.pop("rounds")
            d.setdefault("hall_of_fame", 0)
        m = dict(d.pop("match", {}))
        search = dict(m.get("search", {}))
        # Treinos antigos gravavam a quiescência e o contempt fixos da busca (sempre os
        # padrões 4 e 50). Hoje são genes; com os padrões fora, eles evoluem também
        # nesses treinos, partindo dos mesmos valores (luna.genome.LEGACY_DEFAULTS).
        for key, legacy in (("quiescence_depth", 4), ("contempt", 50.0)):
            if search.get(key) == legacy:
                search.pop(key)
        # Treinos de antes da escala por lance passam a usá-la também, como nas mudanças
        # de busca anteriores pedidas pelo Lucas.
        search.setdefault("schedule", TRAINING_SCHEDULE)
        search.setdefault("time_limit", MOVE_TIME_LIMIT)
        m["search"] = SearchConfig.from_dict(search)
        return cls(match=MatchConfig(**m), **d)


def _play_task(args: tuple) -> GameRecord:
    white, black, match_config, seed, *opening = args
    return play_game(Genome.from_dict(white), Genome.from_dict(black), match_config, seed, *opening)


def schedule(
    population: list[Genome], rounds: int, rng: random.Random
) -> list[tuple[Genome, Genome]]:
    """Em cada rodada, embaralha e emparelha; cada par joga duas partidas com cores trocadas."""
    pairs = []
    for _ in range(rounds):
        order = population[:]
        rng.shuffle(order)
        for a, b in zip(order[0::2], order[1::2]):
            pairs.append((a, b))
            pairs.append((b, a))
    return pairs


def play_generation(
    population: list[Genome],
    config: EvolutionConfig,
    generation: int,
    executor: Optional[ProcessPoolExecutor] = None,
    hall_of_fame: Optional[list[Genome]] = None,
) -> list[GameRecord]:
    """Joga as partidas da geração: cada Luna faz ``games_per_luna`` partidas, das quais
    2 contra cada uma de ``hall_of_fame`` campeãs sorteadas e o resto entre si."""
    rng = random.Random(f"{config.seed}-schedule-{generation}")
    hall = hall_of_fame or []
    k = min(config.hall_of_fame, len(hall))
    games = schedule(population, (config.games_per_luna - 2 * k) // 2, rng)
    for luna in population:
        for champion in rng.sample(hall, k):
            opponent = replace(champion, id=f"campea-{champion.id}", parents=())
            games.append((luna, opponent))
            games.append((opponent, luna))
    if config.paired:
        # ``games`` vem em pares (a, b), (b, a): cada par recebe uma abertura e uma semente.
        tasks = []
        for i in range(0, len(games), 2):
            opening, seed = BOOK[rng.randrange(len(BOOK))], rng.randrange(2**32)
            tasks += [
                (w.to_dict(), b.to_dict(), config.match, seed, opening) for w, b in games[i : i + 2]
            ]
    else:
        tasks = [(w.to_dict(), b.to_dict(), config.match, rng.randrange(2**32)) for w, b in games]
    if executor is None:
        return [_play_task(t) for t in tasks]
    return list(executor.map(_play_task, tasks))


def play_boundary(
    a: Genome,
    b: Genome,
    config: EvolutionConfig,
    generation: int,
    executor: Optional[ProcessPoolExecutor] = None,
) -> list[GameRecord]:
    """Partidas extras entre ``a`` e ``b``: pares com a mesma abertura do livro e os
    mesmos lances aleatórios, cores trocadas."""
    rng = random.Random(f"{config.seed}-fronteira-{generation}")
    tasks = []
    for _ in range(config.boundary_games // 2):
        opening, seed = BOOK[rng.randrange(len(BOOK))], rng.randrange(2**32)
        tasks.append((a.to_dict(), b.to_dict(), config.match, seed, opening))
        tasks.append((b.to_dict(), a.to_dict(), config.match, seed, opening))
    if executor is None:
        return [_play_task(t) for t in tasks]
    return list(executor.map(_play_task, tasks))


@dataclass
class GenerationRanking:
    ids: list[str]  # do melhor para o pior
    stats: dict[str, Stats]
    strengths: dict[str, Strength]  # vazio na ordenação pela régua
    results: list[tuple[str, str, float]]  # partidas usadas, com as acumuladas da elite
    records: list[GameRecord]  # partidas da geração, com as extras da fronteira
    boundary: Optional[tuple[str, str]] = None  # quem jogou as partidas extras


def rank_generation(
    population: list[Genome],
    records: list[GameRecord],
    carry: dict,
    config: EvolutionConfig,
    generation: int,
    executor: Optional[ProcessPoolExecutor] = None,
) -> GenerationRanking:
    by_id = {g.id: g for g in population}

    def build(records: list[GameRecord]) -> GenerationRanking:
        all_stats = collect_stats(records)
        stats = {i: all_stats.get(i, Stats()) for i in by_id}  # sem as campeãs
        results = game_results(records)
        for ident, previous in carry.items():
            if ident in stats:
                stats[ident].merge(Stats.from_dict(previous))
                results += [(ident, opp, s) for opp, s in previous.get("results", [])]
        scale = config.scale
        if config.ranking == "regua":
            return GenerationRanking(rank(stats, scale), stats, {}, results, records)
        per_resign = resign_bonus_games(scale)
        bonus = {i: per_resign * s.resign_wins for i, s in stats.items() if s.resign_wins}
        strengths = bradley_terry(results, config.prior_games, bonus=bonus)
        ids = sorted(
            by_id, key=lambda i: (-round(strengths[i].elo, 9), sort_key(stats[i], scale), i)
        )
        return GenerationRanking(ids, stats, strengths, results, records)

    ranking = build(records)
    elite = config.elite
    if ranking.strengths and config.boundary_games and 0 < elite < len(population):
        a, b = ranking.ids[elite - 1], ranking.ids[elite]
        sa, sb = ranking.strengths[a], ranking.strengths[b]
        if sa.elo - sb.elo < math.hypot(sa.error, sb.error):
            extra = play_boundary(by_id[a], by_id[b], config, generation, executor)
            ranking = build(records + extra)
            ranking.boundary = (a, b)
    return ranking


def elite_carry(
    parent: str,
    stats: dict[str, Stats],
    results: list[tuple[str, str, float]],
    carry: dict,
    config: EvolutionConfig,
) -> dict:
    """Resultados que a cópia de ``parent`` leva para a geração seguinte. Com
    ``elite_fresh``, quem acabou de entrar na elite (não era cópia de elite nesta
    geração, então não está em ``carry``) começa sem as partidas que a elegeram."""
    if config.elite_fresh and parent not in carry:
        return {**Stats().to_dict(), "results": []}
    return {**stats[parent].to_dict(), "results": results_of(parent, results)}


def tournament_select(ranked: list[Genome], size: int, rng: random.Random) -> Genome:
    """Torneio: sorteia ``size`` indivíduos e fica com o de melhor posição."""
    picks = [rng.randrange(len(ranked)) for _ in range(size)]
    return ranked[min(picks)]


def next_population(ranked: list[Genome], config: EvolutionConfig, generation: int) -> list[Genome]:
    rng = random.Random(f"{config.seed}-breed-{generation}")
    new: list[Genome] = []
    tag = config.run_tag
    for i, g in enumerate(ranked[: config.elite]):
        new.append(replace(g, genes=dict(g.genes), id=_ident(generation, i, tag), parents=(g.id,)))
    while len(new) < config.population:
        a = tournament_select(ranked, config.tournament_size, rng)
        b = tournament_select(ranked, config.tournament_size, rng)
        child = crossover(a, b, rng, id=_ident(generation, len(new), tag))
        child = mutate(
            child,
            rng,
            config.mutation_rate,
            config.mutation_scale,
            integer_rate=config.integer_mutation_rate,
            boundary=config.mutation_boundary,
        )
        new.append(child)
    return new


def initial_population(config: EvolutionConfig) -> list[Genome]:
    rng = random.Random(f"{config.seed}-init")
    tag = config.run_tag
    pop = [Genome.reference(id=_ident(1, 0, tag))]
    while len(pop) < config.population:
        pop.append(Genome.random(rng, id=_ident(1, len(pop), tag)))
    return pop


def _ident(generation: int, index: int, tag: str = "") -> str:
    """Id da Luna. Com ``tag`` (o nome do treino), ids de treinos diferentes nunca
    coincidem: antes, uma população copiada de outro treino trazia ids repetidos."""
    base = f"g{generation:04d}-i{index:02d}"
    return f"{tag}-{base}" if tag else base


def code_version() -> Optional[str]:
    """SHA do commit (com ``+modificado`` se houver mudanças não commitadas em ``luna/``
    ou ``chess_engine/``), gravado em cada geração; None fora de um repositório git.
    Só informativo: um commit novo só de documentação muda o SHA sem mudar o jogo. Para
    comparar o código de verdade, use ``code_trees``."""
    root = Path(__file__).resolve().parent.parent
    try:
        sha = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=root, capture_output=True, text=True, timeout=10
        ).stdout.strip()
        if not sha:
            return None
        return sha + ("+modificado" if _dirty(root) else "")
    except (OSError, subprocess.SubprocessError):
        return None


#: Pastas cujo conteúdo define como a Luna joga e evolui.
CODE_DIRS = ("luna", "chess_engine")

#: Partes dessas pastas que não mudam o jogo: as versões salvas (promover uma Luna grava
#: um JSON aqui) e os testes. Ficam fora do hash do código desde 2026-12-10.
CODE_EXCLUDED = ("luna/versions/", "luna/tests/", "chess_engine/tests/")

#: Formato atual de ``code_trees``. Registros sem ``formato`` usam o hash da árvore inteira.
CODE_TREES_FORMAT = 2


def _git(root: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=root, capture_output=True, text=True, timeout=10
    ).stdout


def _dirty(root: Path) -> bool:
    excl = [f":(exclude){p}" for p in CODE_EXCLUDED]
    return bool(
        subprocess.run(
            ["git", "status", "--porcelain", "--untracked-files=no", "--", *CODE_DIRS, *excl],
            cwd=root,
            capture_output=True,
            text=True,
            timeout=10,
        ).stdout.strip()
    )


def _legacy_trees(root: Path) -> Optional[dict]:
    """Hashes de árvore inteira (``git rev-parse HEAD:luna``), o formato de antes de
    2026-12-10, só para conferir registros antigos."""
    out: dict = {}
    for d in CODE_DIRS:
        h = _git(root, "rev-parse", f"HEAD:{d}").strip()
        if not h:
            return None
        out[d] = h
    return out


def code_trees() -> Optional[dict]:
    """Hash do código que define o jogo em ``luna/`` e ``chess_engine/``: o SHA-256 da lista
    ``git ls-tree -r`` de cada pasta, sem as versões salvas e os testes (``CODE_EXCLUDED``),
    mais ``modificado`` se houver mudanças não commitadas nessas partes. Não muda com
    commits só de documentação nem com a promoção de uma versão. None fora de um
    repositório git."""
    root = Path(__file__).resolve().parent.parent
    try:
        out: dict = {"formato": CODE_TREES_FORMAT}
        for d in CODE_DIRS:
            lines = [
                ln
                for ln in _git(root, "ls-tree", "-r", "HEAD", "--", d).splitlines()
                if not any(ln.split("\t", 1)[-1].startswith(p) for p in CODE_EXCLUDED)
            ]
            if not lines:
                return None
            out[d] = hashlib.sha256("\n".join(lines).encode()).hexdigest()
        out["modificado"] = _dirty(root)
        return out
    except (OSError, subprocess.SubprocessError):
        return None


def check_code_trees(saved: Optional[dict], what: str) -> Optional[dict]:
    """Confere o código atual contra o registrado no início de uma rodada congelada
    (treino, SPSA). Recusa a retomada se o código mudou, se o registro não tem hash ou se
    não dá para calcular o hash agora. Registros antigos (sem ``formato``) são conferidos
    pelo hash da árvore inteira. Devolve os hashes atuais."""
    now = code_trees()
    if not saved:
        raise RuntimeError(
            f"{what}: o registro não tem o hash do código, então não dá para conferir se "
            "o código é o mesmo do início; comece outra rodada"
        )
    if now is None:
        raise RuntimeError(
            f"{what}: não foi possível calcular o hash do código (fora de um repositório git?)"
        )
    if saved.get("formato") == CODE_TREES_FORMAT:
        cur = now
    else:
        cur = _legacy_trees(Path(__file__).resolve().parent.parent) or {}
    old = {d: saved.get(d) for d in CODE_DIRS}
    new = {d: cur.get(d) for d in CODE_DIRS}
    if old != new:
        raise RuntimeError(
            f"{what}: o código de luna/ ou chess_engine/ mudou desde o início ({old} -> {new}). "
            "Volte ao código original (git checkout <commit> -- luna chess_engine) ou comece "
            "outra rodada."
        )
    return now


def summarize(
    generation: int,
    ranked_ids: list[str],
    stats: dict,
    records: list[GameRecord],
    seconds: float,
    strengths: Optional[dict] = None,
    scale: dict[str, float] = RESULT_POINTS,
) -> dict:
    mates = [r for r in records if r.termination == "checkmate"]
    terminations: dict[str, int] = {}
    for r in records:
        terminations[r.termination] = terminations.get(r.termination, 0) + 1
    best = stats[ranked_ids[0]]
    return {
        "generation": generation,
        "games": len(records),
        "mate_rate": len(mates) / len(records) if records else 0.0,
        "mean_mate_moves": (sum(r.mate_moves for r in mates) / len(mates)) if mates else None,
        "mean_checks_per_game": sum(r.white_checks + r.black_checks for r in records)
        / max(1, len(records)),
        "terminations": terminations,
        "best_id": ranked_ids[0],
        "best_result_points": best.points(scale),
        "best_resign_wins": best.resign_wins,
        "best_record": [best.wins, best.draws, best.losses],
        "best_mean_win_checks": best.mean_win_checks,
        "best_mean_mate_moves": best.mean_mate_moves,
        "best_checks_per_game": best.checks_per_game,
        "best_games": best.games,
        "best_elo": strengths[ranked_ids[0]].elo if strengths else None,
        "best_elo_error": strengths[ranked_ids[0]].error if strengths else None,
        "seconds": round(seconds, 2),
    }


def evolve(
    run_dir: str,
    generations: int,
    config: Optional[EvolutionConfig] = None,
    workers: Optional[int] = None,
    log: Callable[[str], None] = print,
) -> list[dict]:
    """Roda ``generations`` gerações. Se ``run_dir`` já tiver um treino, retoma de onde parou
    (a configuração salva prevalece sobre ``config``)."""
    storage = RunStorage(run_dir)
    code = code_version()
    trees = code_trees()
    if storage.exists():
        saved = storage.load_config()
        config = EvolutionConfig.from_dict(saved)
        start, population = storage.load_state()
        hall, carry = storage.load_hall_of_fame()
        log(f"Retomando {run_dir} na geração {start}")
        if not config.frozen:
            log("Aviso: treino antigo, sem configuração congelada; a busca segue as migrações")
        else:
            trees = check_code_trees(saved.get("code_trees"), "Treino congelado")
            if trees["modificado"] or saved["code_trees"].get("modificado"):
                log(
                    "Aviso: há mudanças não commitadas em luna/ ou chess_engine/; não dá para "
                    "conferir se o código é o mesmo do início do treino"
                )
    else:
        config = config or EvolutionConfig()
        if config.frozen and not config.run_tag:
            config.run_tag = Path(run_dir).resolve().name
        storage.save_config({**config.to_dict(), "code": code, "code_trees": trees})
        start, population = 1, initial_population(config)
        hall, carry = [], {}
        storage.save_state(start, population)
        log(f"Novo treino em {run_dir}")

    n_workers = workers if workers is not None else config.workers
    summaries = []
    executor = ProcessPoolExecutor(max_workers=n_workers or None) if n_workers != 1 else None
    try:
        for generation in range(start, start + generations):
            t0 = time.perf_counter()
            records = play_generation(population, config, generation, executor, hall)
            by_id = {g.id: g for g in population}
            ranking = rank_generation(population, records, carry, config, generation, executor)
            records, stats, ranked_ids = ranking.records, ranking.stats, ranking.ids
            strengths = ranking.strengths
            ranked = [by_id[i] for i in ranked_ids]
            summary = summarize(
                generation,
                ranked_ids,
                stats,
                records,
                time.perf_counter() - t0,
                strengths,
                config.scale,
            )
            summary["boundary"] = list(ranking.boundary) if ranking.boundary else None
            storage.save_generation(
                generation,
                {
                    "generation": generation,
                    "summary": summary,
                    "code": code,
                    "code_trees": trees,
                    "config": config.to_dict(),
                    "population": [
                        {
                            **by_id[i].to_dict(),
                            "rank": r + 1,
                            "stats": stats[i].to_dict(),
                            "strength": asdict(strengths[i]) if strengths else None,
                        }
                        for r, i in enumerate(ranked_ids)
                    ],
                    "games": [rec.to_dict() for rec in records],
                },
            )
            storage.save_pgn(
                generation,
                games_to_pgn(
                    records,
                    event=f"Luna geração {generation}",
                    date=datetime.date.today().strftime("%Y.%m.%d"),
                    backend=config.match.backend,
                ),
            )
            champion = ranked[0]
            if all(champion.genes != h.genes for h in hall):
                hall.append(replace(champion, genes=dict(champion.genes), parents=()))
            population = next_population(ranked, config, generation + 1)
            # A elite (primeiras da nova população) leva os resultados acumulados, com a
            # lista de partidas para o Bradley–Terry da geração seguinte.
            carry = {
                g.id: elite_carry(g.parents[0], stats, ranking.results, carry, config)
                for g in population[: config.elite]
            }
            storage.save_state(generation + 1, population, hall, carry)
            summaries.append(summary)
            log(
                f"Geração {generation}: {summary['games']} partidas, "
                f"mates {summary['mate_rate']:.0%}, melhor {summary['best_id']} "
                f"(força {_fmt_elo(summary)}, "
                f"{summary['best_result_points']:g} pontos em {summary['best_games']} partidas, "
                f"V/E/D {summary['best_record']}, "
                f"xeques por vitória {summary['best_mean_win_checks']}, "
                f"mate médio {summary['best_mean_mate_moves']}), "
                f"{len(hall)} campeãs, em {summary['seconds']}s"
            )
    finally:
        if executor is not None:
            executor.shutdown()
    return summaries


def _fmt_elo(summary: dict) -> str:
    if summary.get("best_elo") is None:
        return "pela régua"
    return f"{summary['best_elo']:+.0f} ± {summary['best_elo_error']:.0f}"
