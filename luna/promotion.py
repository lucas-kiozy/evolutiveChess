"""Catraca de promoção: uma Luna nova só vira a oficial se vencer a oficial atual.

A "melhor" de cada geração é em grande parte a Luna com mais sorte. Na análise de
2026-10-08, as campeãs fizeram 71% dos pontos na geração em que foram escolhidas e
52% na seguinte. Por isso o Lucas decidiu que a troca da Luna oficial depende de um
match direto, como a regra desafiante contra campeão de Pollack e Blair (1998,
Machine Learning 32(3):225-240). Assim o rating oficial nunca cai por sorte.

O match segue o protocolo da seção 8 da análise:

- partidas em pares com a mesma abertura do livro (``luna.openings``) e as cores
  trocadas, para a sorte da abertura se cancelar no par (Glasserman e Yao, 1992);
- profundidade das partidas oficiais (``OFFICIAL_SCHEDULE``) e sem ruído na raiz;
- teste sequencial da razão de verossimilhança de Wald (1945, Annals of
  Mathematical Statistics 16(2):117-186), com H0 = 0 Elo, H1 = +30 Elo e
  alfa = beta = 5%. Ele decide com o menor número médio de partidas; a análise
  estima de 550 a 1.000 partidas;
- teto de 2.000 partidas: se o teste não decidir até lá, a candidata não é promovida.

Protocolo pré-registrado (revisão do AG de 2026-11-28, aprovada pelo Lucas; versão em
``PROTOCOL``, gravada em cada resultado, e descrição em ``docs/CATRACA.md``):

- **semente nova por desafio**: sem ``seed`` explícita, a semente vem dos nomes da
  candidata e da oficial, então cada desafio joga pares novos. Antes era sempre 2026,
  e todo desafio rejogava as mesmas aberturas e lances aleatórios (reuso do conjunto
  de teste; Dwork et al. 2015, Science 349(6248):636-638);
- **confirmação**: um H1 só promove se um segundo teste, com pares novos, também der
  H1. Com várias candidatas desafiando a mesma oficial, alfa = 5% por teste dava até
  ~15% de chance de alguma promoção falsa; com a confirmação, cada desafio tem alfa
  de ~0,25% (5% x 5%) e poder de ~90% em +30 Elo;
- **Elo corrigido pela parada**: o Elo estimado quando um teste sequencial para é
  viesado para cima (Whitehead 1986, Biometrika 73(3):573-581). O resultado traz
  também ``elo_corrigido``: o Elo verdadeiro cujo teste simulado, com a mesma regra
  de parada e a distribuição dos pares observada, dá em média o Elo observado;
- **retomável**: com ``out_dir``, cada par vai para ``pares.jsonl`` assim que termina
  (mesmo no meio de um lote), e um reinício continua de onde parou com as mesmas sementes;
- **regras fixas**: os parâmetros do teste não mudam durante um desafio. Uma correção
  do teste vale só para desafios novos, com nova versão de ``PROTOCOL``.

Protocolo de 2026-12-02 (reavaliação dos especialistas, aprovada pelo Lucas; ver
``docs/CATRACA.md``): a catraca passa a ter **duas etapas** (``run_ratchet``). A etapa
rápida (SPRT [0, +15] com confirmação, numa busca barata: a do treino, ou ~3 s por lance
para genes de busca) mede o ganho; a etapa oficial (SPRT [-10, +15], sem confirmação,
pares novos) confirma que ele vai na direção certa nas condições oficiais. As partidas
saem do livro ``caro-kann`` (só 1.e4 c6) e as que chegam a 200 meios-lances são
adjudicadas pelo material (3 pontos ou mais, com peça além de peões).

Sem ruído, cada abertura daria sempre as mesmas duas partidas, e o livro só tem 40.
Por isso, depois do livro vêm ``random_plies`` lances aleatórios, iguais nas duas
partidas do par, o que mantém o pareamento e gera partidas novas.

A razão de verossimilhança usa a aproximação normal sobre o placar médio de cada par
(cinco valores possíveis: 0, 1/4, 1/2, 3/4 e 1). A variância vem dos próprios pares,
então o empate e a correlação entre as duas partidas do par entram na conta. Essa
forma "generalizada" do teste é a usada na prática para testar motores de xadrez
(Fishtest, do Stockfish); ela não tem artigo revisado próprio, mas segue de Wald
com a aproximação normal.
"""

from __future__ import annotations

import gc
import json
import math
import random
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path
from typing import Callable, Optional, Union

from luna.genome import Genome
from luna.match import MatchConfig, play_game
from luna.openings import BOOKS, DEFAULT_BOOK, book_hash
from luna.search import SearchConfig, TimeBudget
from luna.storage import read_jsonl

#: Profundidade das partidas oficiais (rating, promoção, Lichess), em meios-lances,
#: por lance da partida: 2 do lance 1 ao 9, 4 do 10 ao 16 e 5 do 17 em diante
#: (decisão do Lucas em 2026-10-31). A quiescência (gene ``quiescence_depth``)
#: continua as capturas além desse limite.
OFFICIAL_SCHEDULE: tuple[tuple[int, int], ...] = ((1, 2), (10, 4), (17, 5))
# Nas partidas oficiais, com limite de tempo, a busca pode passar da escala em até
# tantos meios-lances enquanto sobra tempo. A escala continua sendo o mínimo de cada lance.
# Era 4 até 2026-12-18: na bancada (150 posições das partidas oficiais da luna-v6.2), metade
# dos lances parava nesse teto com mediana de 3 s dos 20 s. Sem o teto, só o tempo limita:
# a mesma luna-v6.2 venceu a busca com teto por +93 ± 27 Elo (corrigido +84) em 96
# partidas nas condições oficiais, SPRT [0, +25] H1 (revisão de 2026-12-17, opção 1,
# aprovada pelo Lucas; ``luna-treinos/teto-busca/``).
OFFICIAL_EXTRA_DEPTH = 40
#: Teto normal de tempo por lance nas partidas oficiais, em segundos (pedido do Lucas em
#: 2026-11-27: pelo menos 30 de 35 lances em até 20 s). Até então era o limite fixo de
#: 14 s (``luna.search.MOVE_TIME_LIMIT``), que o treino continua usando.
OFFICIAL_MOVE_TIME = 20.0
#: Orçamento de tempo das partidas oficiais (``luna.search.TimeBudget``): teto de 20 s,
#: até 5 lances por partida estendidos até 40 s quando a busca está instável.
OFFICIAL_BUDGET = TimeBudget(move_time=OFFICIAL_MOVE_TIME)
#: Poda por lance nulo nas partidas oficiais. Ligada em 2026-11-29 depois de vencer a
#: busca sem ela, com a luna-v5 e o orçamento de tempo dos dois lados: 32-14-18 em 64
#: partidas pareadas, +77 Elo (IC 95%: +11 a +149). Confirmada depois na SPRT de não
#: inferioridade nas condições oficiais (H1, ``luna-treinos/desafios/lance-nulo/``). O
#: ``TRAINING_SEARCH_V5`` (catraca rápida, SPSA e DFE) também a usa.
OFFICIAL_NULL_MOVE = True
#: Pacote de busca aceito em 2026-12-18 e 19 (revisão de 2026-12-17, opções 2 e 3), medido a
#: 3 s por lance com a mesma luna-v6.2 dos dois lados: LMR + PVS + tabelas mantidas entre lances
#: deu +45 ± 12 Elo (SPRT [0, +10], 632 partidas) e, por cima, a quiescência só com capturas,
#: SEE e poda delta deu +26 ± 8 Elo (1.244 partidas). Etapa oficial: luna-treinos/catraca-busca/.
#: As quatro últimas são o pacote da luna-v8, aceito em 2026-12-27 contra a busca da luna-v7 com
#: os mesmos pesos: +22 ± 8 Elo a 3 s por lance (1.466 partidas) e +50 ± 20 Elo na etapa
#: oficial, a 20 s (204 partidas, H1; luna-treinos/catraca-busca2/).
#: ``rescue`` entrou com a luna-v9: quando o tempo acaba logo depois de o melhor lance ser
#: refutado, a busca procura outro em vez de jogá-lo (luna-treinos/v9/oficial/).
#: As três seguintes são da luna-v10: poda por futilidade e parada antecipada que olha a queda da
#: nota (+106 ± 20 Elo a 1 s por lance, os dois lados em C, 216 partidas, H1;
#: luna-treinos/v10/futilidade-c/) e a busca em C (luna-treinos/v10/oficial/).
#: ``lmr_log`` (+11 ± 4 Elo) e ``late_prune`` (+44 ± 14 Elo) são da luna-v11, nos testes de
#: confirmação da etapa rápida, a 200 mil nós por lance (luna-treinos/v11/).
OFFICIAL_SEARCH_FLAGS = {
    "lmr": True,
    "pvs": True,
    "keep_tables": True,
    "qs_see": True,
    "qs_evasions": True,
    "order_see": True,
    "time_parity": True,
    "tt_fixed": True,
    "rescue": True,
    "futility": True,
    "stable_drop": True,
    "lmr_log": True,
    "late_prune": True,
    "native": True,
}
#: Opções da busca oficial de uma versão salva sem o campo ``busca_oficial`` (todas até a
#: luna-v6.2): lance nulo ligado, sem LMR, PVS, tabelas mantidas nem SEE. É a busca da
#: luna-v6.2 oficial de 2026-12-18 (sem teto), a mesma contra a qual a luna-v7 foi aprovada.
#: Até a revisão de 2026-12-21 (S4.4), qualquer versão carregada jogava com a busca da v7.
#: Também completa o ``busca_oficial`` das versões salvas antes de uma opção existir: a opção
#: que falta fica desligada, e a versão continua jogando como foi medida.
LEGACY_OFFICIAL_FLAGS = {
    "null_move": True,
    "lmr": False,
    "pvs": False,
    "keep_tables": False,
    "qs_see": False,
    "qs_evasions": False,
    "order_see": False,
    "time_parity": False,
    "tt_fixed": False,
    "rescue": False,
    "futility": False,
    "stable_drop": False,
    "lmr_log": False,
    "late_prune": False,
    "native": False,
}
#: Profundidade fixa usada até 2026-10-31 (luna-v2 a luna-v4 foram medidas assim).
OFFICIAL_DEPTH = 3


def official_search(
    depth: Optional[int] = None,
    time_limit: Optional[float] = OFFICIAL_MOVE_TIME,
    budget: Optional[TimeBudget] = None,
    flags: Optional[dict] = None,
) -> SearchConfig:
    """Busca das partidas oficiais: a escala por lance, ou ``depth`` fixo se dado.

    Com ``time_limit`` (teto normal, em segundos) a busca usa o orçamento de tempo
    ``budget`` (padrão ``OFFICIAL_BUDGET``) com esse teto. None ou 0 = sem limite.
    ``flags`` são as opções da busca (``null_move`` e as de ``OFFICIAL_SEARCH_FLAGS``), em
    geral o ``busca_oficial`` da versão (``LunaVersion.official_flags``); None = as da busca
    oficial atual."""
    time_limit = time_limit or None
    tb = replace(budget or OFFICIAL_BUDGET, move_time=time_limit) if time_limit else None
    opts = {"null_move": OFFICIAL_NULL_MOVE, **OFFICIAL_SEARCH_FLAGS, **(flags or {})}
    if depth is not None:
        return SearchConfig(depth=depth, noise=0.0, time_limit=time_limit, budget=tb, **opts)
    return SearchConfig(
        depth=OFFICIAL_SCHEDULE[0][1],
        noise=0.0,
        schedule=OFFICIAL_SCHEDULE,
        time_limit=time_limit,
        extra_depth=OFFICIAL_EXTRA_DEPTH if time_limit else 0,
        budget=tb,
        **opts,
    )


#: Versão do protocolo da catraca (docs/CATRACA.md). Mudou uma regra do teste, muda aqui.
PROTOCOL = "2026-12-10"

#: Margem dos lances aleatórios depois do livro (decisão G da revisão de 2026-12-10).
RANDOM_MARGIN_CP = 50.0
#: Adjudicação por material no protocolo de 2026-12-02 (``MatchConfig.adjudicate_material``).
ADJUDICATE_MATERIAL = 3
MIN_PAIRS = 16  # pares antes de o teste poder parar (a variância precisa de amostra)
# Um pseudo-par em cada resultado possível de um par (0, 1/4, 1/2, 3/4, 1), usado só na
# variância. Sem ele, quando quase todo par dá 1/2 (cada lado vence com as brancas), a
# variância observada fica quase zero e um único par diferente decidia o teste: foi o que
# aconteceu em 2026-11-18 (LLR -3,10 com 8,5/18). É uma regularização do mesmo tipo da que
# o Fishtest aplica às contagens pentanomiais antes de estimar a variância.
PRIOR_PAIRS = (0.0, 0.25, 0.5, 0.75, 1.0)


def expected_score(elo: float) -> float:
    """Placar esperado (0 a 1) de quem tem ``elo`` pontos a mais."""
    return 1.0 / (1.0 + 10.0 ** (-elo / 400.0))


@dataclass
class PromotionConfig:
    elo0: float = 0.0  # H0: a candidata não é melhor
    elo1: float = 30.0  # H1: a candidata é 30 Elo melhor
    alpha: float = 0.05  # chance de promover uma candidata que não é melhor
    beta: float = 0.05  # chance de recusar uma candidata 30 Elo melhor
    max_games: int = 2000
    depth: Optional[int] = None  # None = OFFICIAL_SCHEDULE; um número fixa a profundidade
    time_limit: Optional[float] = OFFICIAL_MOVE_TIME  # teto normal por lance; None = sem limite
    random_plies: int = 2  # lances aleatórios depois do livro, iguais no par
    # Só lances a até essa margem (cp) do melhor numa busca rasa (luna.match.random_candidates);
    # None = sorteio uniforme, o protocolo de antes de 2026-12-10.
    random_margin_cp: Optional[float] = RANDOM_MARGIN_CP
    max_plies: int = 200
    backend: str = "chess_engine"
    # None = semente do desafio, tirada dos nomes da candidata e da oficial (pares novos
    # em cada desafio). Um valor fixo repete os mesmos pares (testes, reprodução).
    seed: Optional[Union[int, str]] = None
    batch_pairs: int = 16  # pares jogados por lote antes de olhar o teste
    confirm: bool = True  # H1 só promove se um segundo teste, com pares novos, der H1
    sequential: bool = True  # False = joga exatamente max_games (pré-seleção)
    offset: int = 0  # primeiro índice de par (partidas novas com a mesma semente)
    out_dir: Optional[str] = None  # grava os pares e retoma de lá
    bias_sims: int = 400  # simulações por ponto na correção do Elo pela parada
    book: str = DEFAULT_BOOK  # livro de aberturas (luna.openings.BOOKS)
    # Busca dos dois lados, como dicionário de ``SearchConfig`` (por exemplo, a do treino).
    # None = ``official_search(depth, time_limit)``.
    search: Optional[dict] = None
    # Busca só da candidata, para comparar buscas com o mesmo genoma (lance nulo).
    # None = a mesma de ``search``.
    candidate_search: Optional[dict] = None
    adjudicate_material: Optional[int] = ADJUDICATE_MATERIAL  # None = empate no limite

    def __post_init__(self) -> None:
        if self.max_games < 2 * MIN_PAIRS or self.max_games % 2:
            raise ValueError(f"max_games deve ser par e >= {2 * MIN_PAIRS}")
        if not (0 < self.alpha < 1 and 0 < self.beta < 1) or self.elo1 <= self.elo0:
            raise ValueError("use 0 < alpha, beta < 1 e elo1 > elo0")
        if self.book not in BOOKS:
            raise ValueError(f"livro desconhecido: {self.book!r} (use um de {sorted(BOOKS)})")

    @property
    def bounds(self) -> tuple[float, float]:
        """Limites (inferior, superior) da razão de verossimilhança logarítmica."""
        return math.log(self.beta / (1 - self.alpha)), math.log((1 - self.beta) / self.alpha)

    def official_side_search(self) -> SearchConfig:
        """Busca da oficial (e da candidata, sem ``candidate_search``)."""
        if self.search is not None:
            return SearchConfig.from_dict(self.search)
        return official_search(self.depth, self.time_limit)

    def match_config(self) -> MatchConfig:
        """Partida com a mesma busca dos dois lados (a da oficial)."""
        return MatchConfig(
            search=self.official_side_search(),
            max_plies=self.max_plies,
            random_opening_plies=self.random_plies,
            random_margin_cp=self.random_margin_cp,
            backend=self.backend,
            adjudicate_material=self.adjudicate_material,
        )

    def pair_configs(self) -> tuple[MatchConfig, MatchConfig]:
        """(partida com a candidata de brancas, partida com a oficial de brancas). Com
        ``candidate_search``, cada lado joga com a sua busca nas duas cores."""
        base = self.match_config()
        off = base.search
        cand = (
            SearchConfig.from_dict(self.candidate_search)
            if self.candidate_search is not None
            else off
        )
        if cand == off:
            return base, base
        return replace(base, search=cand, black_search=off), replace(
            base, search=off, black_search=cand
        )

    def record(self) -> dict:
        """Configuração gravada no resultado: os campos, as buscas efetivas, o livro e o
        código (hashes de árvore), para o desafio poder ser conferido e repetido."""
        from luna.evolution import code_trees

        white_cand, _ = self.pair_configs()
        return {
            **asdict(self),
            "protocol": PROTOCOL,
            "busca_candidata": asdict(white_cand.search),
            "busca_oficial": asdict(white_cand.black_search or white_cand.search),
            "livro_hash": book_hash(self.book),
            "code_trees": code_trees(),
            "ambiente": run_environment(),
        }


def run_environment() -> dict:
    """Commit completo, interpretador e versão do python-chess, gravados em cada resultado
    para o experimento poder ser refeito (S4.7 da revisão de 2026-12-21)."""
    import platform
    import subprocess
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    try:
        commit = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        commit = None
    try:
        import chess

        chess_version = chess.__version__
    except ImportError:
        chess_version = None
    return {
        "commit": commit,
        "python": f"{platform.python_implementation()} {platform.python_version()}",
        "chess": chess_version,
    }


def llr(pair_scores: list[float], elo0: float, elo1: float) -> float:
    """Razão de verossimilhança logarítmica de H1 contra H0, aproximação normal."""
    n = len(pair_scores)
    if n < 2:
        return 0.0
    mean = sum(pair_scores) / n
    var = _variance(pair_scores, mean)
    if var <= 0:
        return 0.0
    s0, s1 = expected_score(elo0), expected_score(elo1)
    return n * (s1 - s0) * (2 * mean - s0 - s1) / (2 * var)


def _variance(pair_scores: list[float], mean: float) -> float:
    """Variância por par, com os pseudo-pares de ``PRIOR_PAIRS`` (o peso deles some com n)."""
    points = list(pair_scores) + list(PRIOR_PAIRS)
    return sum((x - mean) ** 2 for x in points) / len(points)


def elo_estimate(pair_scores: list[float]) -> tuple[float, float]:
    """Diferença de Elo estimada e seu erro-padrão (método delta), a partir dos pares."""
    n = len(pair_scores)
    if n == 0:
        return 0.0, float("inf")
    mean = min(max(sum(pair_scores) / n, 1e-3), 1 - 1e-3)
    var = _variance(pair_scores, mean)
    elo = -400.0 * math.log10(1.0 / mean - 1.0)
    slope = 400.0 / (math.log(10) * mean * (1 - mean))
    return elo, slope * math.sqrt(var / n)


@dataclass
class PromotionResult:
    candidate_id: str
    official_id: str
    promoted: bool
    decision: str  # "H1" (candidata melhor), "H0" (não melhor) ou "teto"
    games: int
    wins: int  # da candidata
    draws: int
    losses: int
    score: float  # placar da candidata, 0 a 1
    elo: float  # candidata menos oficial
    elo_error: float
    llr: float
    bounds: tuple[float, float]
    config: dict = field(default_factory=dict)
    games_detail: list[dict] = field(default_factory=list)
    elo_corrigido: Optional[float] = None  # corrigido pelo viés da parada (Whitehead 1986)
    confirmation: Optional[dict] = None  # o segundo teste, quando o primeiro deu H1

    def to_dict(self, with_games: bool = False) -> dict:
        d = asdict(self)
        if not with_games:
            d.pop("games_detail")
        return d


def _pair_task(args: tuple) -> tuple[float, float, dict, dict]:
    candidate, official, configs, opening, seed = args
    cand_white, off_white = configs if isinstance(configs, tuple) else (configs, configs)
    cand, off = Genome.from_dict(candidate), Genome.from_dict(official)
    t0 = time.monotonic()
    first = play_game(cand, off, cand_white, seed, opening)
    t1 = time.monotonic()
    second = play_game(off, cand, off_white, seed, opening)
    t2 = time.monotonic()
    s1 = {"white": 1.0, "black": 0.0, None: 0.5}[first.winner]
    s2 = {"white": 0.0, "black": 1.0, None: 0.5}[second.winner]
    g1 = {**first.to_dict(), "seconds": round(t1 - t0, 1)}
    g2 = {**second.to_dict(), "seconds": round(t2 - t1, 1)}
    # O coletor do PyPy não vê a memória do núcleo em C (~70 MB por jogador): sem isto, um
    # confronto longo acumula gigabytes por processo.
    gc.collect()
    return s1, s2, g1, g2


def challenge_seed(config: PromotionConfig, candidate_id: str, official_id: str) -> str:
    return str(config.seed) if config.seed is not None else f"{candidate_id}-x-{official_id}"


def _decide(pair_scores: list[float], config: PromotionConfig, value: float) -> str:
    lower, upper = config.bounds
    if not config.sequential or len(pair_scores) < MIN_PAIRS:
        return "teto"
    if value >= upper:
        return "H1"
    if value <= lower:
        return "H0"
    return "teto"


def _play_test(
    cand_d: dict,
    off_d: dict,
    config: PromotionConfig,
    seed: str,
    executor: Optional[ProcessPoolExecutor],
    log: Callable[[str], None],
    pairs_path: Optional[Path],
) -> tuple[list[float], list[float], list[dict], str, float]:
    """Um teste sequencial (ou de tamanho fixo); devolve pares, partidas e decisão."""
    lower, upper = config.bounds
    configs = config.pair_configs()
    book = BOOKS[config.book]
    max_pairs = config.max_games // 2

    def task(i: int) -> tuple:
        rng = random.Random(f"{seed}-pair-{i}")
        return (cand_d, off_d, configs, book[i % len(book)], rng.randrange(2**32))

    done: list[tuple] = []
    if pairs_path is not None and pairs_path.exists():
        rows = read_jsonl(pairs_path)
        done = [(r["s1"], r["s2"], r["g1"], r["g2"]) for r in sorted(rows, key=lambda r: r["i"])]
        log(f"Retomando: {len(done)} pares já jogados em {pairs_path}")

    scores: list[float] = []
    pair_scores: list[float] = []
    detail: list[dict] = []
    decision, value = "teto", 0.0

    def take(results) -> None:
        nonlocal decision, value
        for s1, s2, g1, g2 in results:
            if decision != "teto" or len(pair_scores) >= max_pairs:
                return
            scores.extend((s1, s2))
            pair_scores.append((s1 + s2) / 2)
            detail.extend((g1, g2))
            value = llr(pair_scores, config.elo0, config.elo1)
            decision = _decide(pair_scores, config, value)

    take(done)
    next_pair = len(done)
    while decision == "teto" and next_pair < max_pairs:
        batch = range(next_pair, min(max_pairs, next_pair + config.batch_pairs))
        tasks = [task(config.offset + i) for i in batch]
        # Cada par é gravado assim que termina (em ordem), não no fim do lote: um lote no
        # ritmo oficial pode levar mais que o processo vive, e um par perdido custa caro.
        results = []
        stream = executor.map(_pair_task, tasks) if executor else map(_pair_task, tasks)
        if pairs_path is not None:
            pairs_path.parent.mkdir(parents=True, exist_ok=True)
        for i, res in zip(batch, stream):
            results.append(res)
            if pairs_path is not None:
                s1, s2, g1, g2 = res
                row = {"i": i, "s1": s1, "s2": s2, "g1": g1, "g2": g2, "t": round(time.time())}
                with open(pairs_path, "a", encoding="utf-8") as f:
                    f.write(json.dumps(row) + "\n")
        take(results)
        next_pair = batch.stop
        elo, err = elo_estimate(pair_scores)
        log(
            f"{len(scores)} partidas: candidata {sum(scores):g}/{len(scores)}, "
            f"Elo {elo:+.0f} ± {err:.0f}, LLR {value:+.2f} (limites {lower:.2f} e {upper:.2f})"
        )
    return pair_scores, scores, detail, decision, value


def run_promotion_match(
    candidate: Genome,
    official: Genome,
    config: Optional[PromotionConfig] = None,
    workers: int = 0,
    log: Callable[[str], None] = print,
) -> PromotionResult:
    """Joga o match pareado até o teste sequencial decidir ou chegar ao teto e, com
    ``confirm``, repete com pares novos depois de um H1.

    Os pares são jogados em lotes em paralelo, mas o teste olha os resultados na
    ordem dos pares, então a decisão não depende do número de processos."""
    config = config or PromotionConfig()
    lower, upper = config.bounds
    cand_d = {**candidate.to_dict(), "id": candidate.id or "candidata"}
    off_d = {**official.to_dict(), "id": official.id or "oficial"}
    if cand_d["id"] == off_d["id"]:
        off_d["id"] += "-oficial"
    seed = challenge_seed(config, cand_d["id"], off_d["id"])
    out = Path(config.out_dir) if config.out_dir else None
    executor = ProcessPoolExecutor(max_workers=workers or None) if workers != 1 else None
    confirmation = None
    try:
        pair_scores, scores, detail, decision, value = _play_test(
            cand_d, off_d, config, seed, executor, log, out / "pares.jsonl" if out else None
        )
        if decision == "H1" and config.confirm and config.sequential:
            log("H1 no primeiro teste; confirmação com pares novos")
            c_pairs, c_scores, c_detail, c_decision, c_value = _play_test(
                cand_d,
                off_d,
                config,
                seed + "-confirmacao",
                executor,
                log,
                out / "pares-confirmacao.jsonl" if out else None,
            )
            c_elo, c_err = elo_estimate(c_pairs)
            confirmation = {
                "decision": c_decision,
                "games": len(c_scores),
                "score": sum(c_scores) / len(c_scores) if c_scores else 0.0,
                "elo": c_elo,
                "elo_error": c_err,
                "elo_corrigido": corrected_elo(c_pairs, config, c_decision),
                "llr": c_value,
            }
            detail = detail + c_detail
    finally:
        if executor is not None:
            executor.shutdown()

    elo, err = elo_estimate(pair_scores)
    promoted = decision == "H1" and (confirmation is None or confirmation["decision"] == "H1")
    result = PromotionResult(
        candidate_id=cand_d["id"],
        official_id=off_d["id"],
        promoted=promoted,
        decision=decision,
        games=len(scores),
        wins=scores.count(1.0),
        draws=scores.count(0.5),
        losses=scores.count(0.0),
        score=sum(scores) / len(scores) if scores else 0.0,
        elo=elo,
        elo_error=err,
        llr=value,
        bounds=(lower, upper),
        config={**config.record(), "seed_used": seed},
        games_detail=detail,
        elo_corrigido=corrected_elo(pair_scores, config, decision),
        confirmation=confirmation,
    )
    if out is not None:
        tmp = out / "resultado.json.tmp"
        tmp.write_text(json.dumps(result.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(out / "resultado.json")
    return result


def _tilt(values: list[float], probs: list[float], target: float) -> list[float]:
    """Pesos ``probs`` inclinados (família exponencial) até a média ``target``."""
    lo, hi = -60.0, 60.0
    w = probs
    for _ in range(80):
        lam = (lo + hi) / 2
        w = [p * math.exp(lam * v) for p, v in zip(probs, values)]
        total = sum(w)
        w = [x / total for x in w]
        if sum(x * v for x, v in zip(w, values)) < target:
            lo = lam
        else:
            hi = lam
    return w


def _simulate_stop(values, cum, config: PromotionConfig, rng: random.Random) -> float:
    """Elo estimado ao parar, num teste simulado com pares sorteados de ``values``/``cum``."""
    s0, s1 = expected_score(config.elo0), expected_score(config.elo1)
    lower, upper = config.bounds
    prior_n = len(PRIOR_PAIRS)
    p1, p2 = sum(PRIOR_PAIRS), sum(x * x for x in PRIOR_PAIRS)
    n, t1, t2 = 0, 0.0, 0.0
    max_pairs = config.max_games // 2
    while n < max_pairs:
        u = rng.random()
        x = values[next(i for i, c in enumerate(cum) if u <= c)]
        n, t1, t2 = n + 1, t1 + x, t2 + x * x
        if n >= MIN_PAIRS:
            mean = t1 / n
            var = (t2 + p2 - 2 * mean * (t1 + p1) + mean * mean * (n + prior_n)) / (n + prior_n)
            value = n * (s1 - s0) * (2 * mean - s0 - s1) / (2 * var) if var > 0 else 0.0
            if value >= upper or value <= lower:
                break
    mean = min(max(t1 / n, 1e-3), 1 - 1e-3)
    return -400.0 * math.log10(1.0 / mean - 1.0)


def corrected_elo(
    pair_scores: list[float], config: PromotionConfig, decision: str
) -> Optional[float]:
    """Elo corrigido pelo viés da parada (Whitehead 1986): o Elo verdadeiro cujo teste
    simulado dá, em média, o Elo observado. None se o teste não parou pela regra."""
    if decision not in ("H0", "H1") or len(pair_scores) < MIN_PAIRS:
        return None
    observed, _ = elo_estimate(pair_scores)
    values = list(PRIOR_PAIRS)
    counts = [sum(1 for x in pair_scores if abs(x - v) < 1e-9) + 0.5 for v in values]
    probs = [c / sum(counts) for c in counts]
    rng = random.Random(f"vies-{len(pair_scores)}-{sum(pair_scores)}")

    def mean_estimate(true_elo: float) -> float:
        w = _tilt(values, probs, expected_score(true_elo))
        cum, acc = [], 0.0
        for x in w:
            acc += x
            cum.append(acc)
        cum[-1] = 1.0
        sims = [_simulate_stop(values, cum, config, rng) for _ in range(config.bias_sims)]
        return sum(sims) / len(sims)

    lo, hi = observed - 150.0, observed + 50.0
    for _ in range(12):
        mid = (lo + hi) / 2
        if mean_estimate(mid) < observed:
            lo = mid
        else:
            hi = mid
    return round((lo + hi) / 2, 1)


# ------------------------------------------------------- catraca em duas etapas (2026-12-02)

#: Etapa rápida: mede o ganho numa busca barata. SPRT [0, +15] com confirmação; o teto
#: alto quase nunca é atingido (~5 h para uma candidata nula no ritmo do treino).
STAGE1 = {"elo0": 0.0, "elo1": 15.0, "max_games": 20000, "confirm": True}
#: Etapa oficial: confirma a direção nas condições oficiais, com pares novos. SPRT
#: [-10, +15] sem confirmação, teto de 2.000 partidas.
STAGE2 = {"elo0": -10.0, "elo1": 15.0, "max_games": 2000, "confirm": False}


def ratchet_configs(
    stage1_search: dict,
    seed: Optional[Union[int, str]] = None,
    out_dir: Optional[str] = None,
    book: str = DEFAULT_BOOK,
    **common,
) -> tuple[PromotionConfig, PromotionConfig]:
    """As duas etapas da catraca do protocolo de 2026-12-02. ``stage1_search`` é a
    busca da etapa rápida (por exemplo, ``asdict(TRAINING_SEARCH_V5)`` para pesos da
    avaliação ou ``asdict(official_search(time_limit=3))`` para genes de busca)."""
    out = Path(out_dir) if out_dir else None
    s1 = PromotionConfig(
        **STAGE1,
        search=stage1_search,
        seed=seed,
        out_dir=str(out / "etapa1-rapida") if out else None,
        book=book,
        **common,
    )
    s2_seed = None if seed is None else f"{seed}-oficial"
    s2 = PromotionConfig(
        **STAGE2,
        seed=s2_seed,
        offset=1_000_000,  # índices de par que a etapa rápida nunca usa
        out_dir=str(out / "etapa2-oficial") if out else None,
        book=book,
        **common,
    )
    return s1, s2


def run_ratchet(
    candidate: Genome,
    official: Genome,
    stage1_search: dict,
    workers: int = 0,
    log: Callable[[str], None] = print,
    seed: Optional[Union[int, str]] = None,
    out_dir: Optional[str] = None,
    **common,
) -> dict:
    """Catraca em duas etapas. A candidata só é promovida se a etapa rápida der H1
    (confirmado) e a etapa oficial também der H1. Grava ``resultado-catraca.json`` em
    ``out_dir``. Retomável: cada etapa continua dos pares já gravados."""
    s1_cfg, s2_cfg = ratchet_configs(stage1_search, seed, out_dir, **common)
    log("Etapa rápida: SPRT [0, +15] com confirmação")
    r1 = run_promotion_match(candidate, official, s1_cfg, workers, log)
    r2 = None
    if r1.promoted:
        log("Etapa rápida passou; etapa oficial: SPRT [-10, +15] com pares novos")
        r2 = run_promotion_match(candidate, official, s2_cfg, workers, log)
    summary = {
        "protocol": PROTOCOL,
        "candidate_id": r1.candidate_id,
        "official_id": r1.official_id,
        "promoted": bool(r1.promoted and r2 is not None and r2.promoted),
        "etapa1": r1.to_dict(),
        "etapa2": r2.to_dict() if r2 is not None else None,
    }
    if out_dir:
        out = Path(out_dir)
        out.mkdir(parents=True, exist_ok=True)
        tmp = out / "resultado-catraca.json.tmp"
        tmp.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(out / "resultado-catraca.json")
    return summary


def parse_search(spec: str) -> dict:
    """Busca dada na linha de comando: ``treino`` (a do treino-v5), ``oficial``,
    ``tempo:S`` (a oficial com teto de S segundos por lance), ``nos:N`` (a oficial sem
    relógio, com N nós por lance, sem teto de profundidade e usando o orçamento inteiro:
    ``node_start_fraction`` 1,0; S2.6/S4.6 da revisão de 2026-12-21) ou o caminho de um
    ``config.json`` de treino (usa ``match.search``) ou de um ``SearchConfig`` em JSON.
    Depois de vírgulas vêm campos trocados, em JSON: ``oficial,null_move=false``."""
    from luna.evolution import TRAINING_SEARCH_V5

    base, *overrides = spec.split(",")
    if base == "treino":
        search = TRAINING_SEARCH_V5
    elif base == "oficial":
        search = official_search()
    elif base.startswith("tempo:"):
        # Teto de S segundos e lances estendidos até 2S, na proporção do orçamento oficial.
        limit = float(base.split(":", 1)[1])
        budget = replace(OFFICIAL_BUDGET, extended_time=2 * limit)
        search = official_search(time_limit=limit, budget=budget)
    elif base.startswith("nos:"):
        search = official_search(time_limit=None)
        search.node_limit = int(base.split(":", 1)[1])
        search.extra_depth = OFFICIAL_EXTRA_DEPTH
        search.node_start_fraction = 1.0
    else:
        data = json.loads(Path(base).read_text(encoding="utf-8"))
        search = SearchConfig.from_dict(data.get("match", {}).get("search", data))
    d = asdict(search)
    for item in overrides:
        key, _, value = item.partition("=")
        if key not in d:
            raise ValueError(f"campo de busca desconhecido: {key!r}")
        d[key] = json.loads(value)
    if d["native"]:
        from luna import nativo

        if nativo.carrega() is None:
            raise RuntimeError(f"native=true pede a busca em C, indisponível: {nativo.motivo}")
    return asdict(SearchConfig.from_dict(d))
