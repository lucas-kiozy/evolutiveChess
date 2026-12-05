"""SPSA nos 19 pesos contínuos da Luna (fase 2 da reavaliação de 2026-12-02).

A medição dos efeitos de mutação (``tools/efeitos_mutacao.py``, 24 mutantes x 150 pares)
deu sigma_M = 7 Elo e P(> +15) = 0,5%: pelos critérios pré-registrados, a fase 2 é o
SPSA, não um AG. Os parâmetros abaixo vêm do parecer consolidado dos quatro
especialistas de 2026-12-05 (aprovado pelo Lucas, com 19 genes), que trocou os ganhos da
proposta de 2026-12-02 porque nas quatro simulações eles perdiam de 24 a 130 Elo.

Algoritmo (Spall 1992, *IEEE Trans. Automatic Control* 37:332-341; Spall 1998, *IEEE
Trans. Aerospace and Electronic Systems* 34:817-823; citados de memória):

- theta são os 19 genes contínuos normalizados pela faixa, u = (g - lo) / (hi - lo);
  ``quiescence_depth`` e ``check_extension`` ficam fixos nos valores da base;
- na atualização k, cada um dos ``batch`` pares tem o seu Delta em {-1, +1}^19 e joga
  theta + c_k Delta contra theta - c_k Delta, com a mesma abertura do livro e os mesmos
  lances aleatórios nas duas partidas, cores trocadas (``promotion._pair_task``);
- g_i = média dos pares de (2 s - 1) / (2 c_k Delta_i), com s o placar de theta+ no par;
- theta <- proj(theta + a_k g), com c_k = c / k^gamma, a_k = a / (A + k)^alpha e a
  projeção em [c_{k+1}, 1 - c_{k+1}], para theta +- c Delta ficar sempre na faixa;
- controle de futilidade único depois de ``check_at`` atualizações: ``check_pairs``
  pares novos de theta contra a base; para se o Elo estimado ficar abaixo de
  ``check_min_elo``. Não há parada por sucesso: o theta final é a única candidata e vai
  para a catraca em duas etapas (``docs/CATRACA.md``).

Retomável: cada par vai para ``pares.jsonl`` assim que termina, e esse log é a fonte da
verdade; na retomada, theta é refeito a partir dele (determinístico: sementes por
atualização e por par, atualizações aplicadas na ordem de k). ``estado.json`` é só para
leitura. ``--horas`` encerra o bloco entre duas atualizações.
"""

from __future__ import annotations

import json
import math
import random
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Optional

from luna.genome import GENE_NAMES, GENE_SPECS, INTEGER_GENES, Genome
from luna.openings import BOOKS, book_hash

PROTOCOL = "spsa-2026-12-05"

#: Os 19 genes otimizados, na ordem fixa do vetor theta.
SPSA_GENES: tuple[str, ...] = tuple(n for n in GENE_NAMES if n not in INTEGER_GENES)


def _default_search() -> dict:
    from luna.promotion import parse_search

    return parse_search("treino")


@dataclass
class SPSAConfig:
    """Parâmetros pré-registrados (parecer consolidado de 2026-12-05)."""

    base: str = "luna-v5"
    seed: str = "spsa1-2026-12-05"
    updates: int = 1000  # atualizações; 1.000 x 8 = 8.000 pares
    batch: int = 8  # pares por atualização, cada um com o seu Delta
    c: float = 0.05  # c_k = c / k^gamma, em fração da faixa
    a: float = 0.013  # a_k = a / (A + k)^alpha
    A: float = 100.0
    alpha: float = 0.602
    gamma: float = 0.101
    check_at: int = 500  # controle depois de 500 atualizações (4.000 pares)
    check_pairs: int = 500
    check_min_elo: float = 7.5
    search: dict = field(default_factory=_default_search)
    book: str = "caro-kann"
    random_plies: int = 2
    max_plies: int = 200
    adjudicate_material: Optional[int] = 3

    def __post_init__(self) -> None:
        if self.search.get("time_limit") is not None or self.search.get("budget") is not None:
            # Com relógio, um theta mais lento perderia pela máquina, não pela força, e
            # as partidas deixariam de ser reprodutíveis na retomada.
            raise ValueError("o SPSA só aceita busca sem limite de tempo (ex.: treino)")
        if self.c <= 0 or self.c >= 0.5:
            raise ValueError("c deve ficar entre 0 e 0,5")

    def c_k(self, k: int) -> float:
        return self.c / k**self.gamma

    def a_k(self, k: int) -> float:
        return self.a / (self.A + k) ** self.alpha

    def pair_configs(self):
        from luna.promotion import PromotionConfig

        return PromotionConfig(
            search=self.search,
            book=self.book,
            random_plies=self.random_plies,
            max_plies=self.max_plies,
            adjudicate_material=self.adjudicate_material,
        ).pair_configs()


def to_u(genes: dict) -> list[float]:
    """Genes reais -> theta normalizado pela faixa."""
    out = []
    for n in SPSA_GENES:
        lo, hi, _ = GENE_SPECS[n]
        out.append((genes[n] - lo) / (hi - lo))
    return out


def from_u(u: list[float], fixed: dict) -> dict:
    """Theta normalizado -> genes reais, com os genes inteiros fixos da base."""
    genes = {n: fixed[n] for n in INTEGER_GENES}
    for n, x in zip(SPSA_GENES, u):
        lo, hi, _ = GENE_SPECS[n]
        genes[n] = lo + x * (hi - lo)
    return genes


def delta(seed: str, k: int, j: int) -> list[int]:
    rng = random.Random(f"{seed}-delta-{k}-{j}")
    return [rng.choice((-1, 1)) for _ in SPSA_GENES]


def project(u: list[float], margin: float) -> list[float]:
    return [min(1.0 - margin, max(margin, x)) for x in u]


def pair_args(cfg: SPSAConfig, theta: list[float], fixed: dict, k: int, j: int, configs):
    """Argumentos do ``promotion._pair_task`` do par j da atualização k."""
    ck = cfg.c_k(k)
    d = delta(cfg.seed, k, j)
    plus = [x + ck * s for x, s in zip(theta, d)]
    minus = [x - ck * s for x, s in zip(theta, d)]
    gp = Genome(from_u(plus, fixed), id=f"spsa-k{k:04d}-{j}-mais").to_dict()
    gm = Genome(from_u(minus, fixed), id=f"spsa-k{k:04d}-{j}-menos").to_dict()
    book = BOOKS[cfg.book]
    opening = book[((k - 1) * cfg.batch + j) % len(book)]
    game_seed = random.Random(f"{cfg.seed}-pair-{k}-{j}").randrange(2**32)
    return gp, gm, configs, opening, game_seed


def update(cfg: SPSAConfig, theta: list[float], k: int, scores: list[float]) -> list[float]:
    """Um passo do SPSA com os placares de theta+ nos ``batch`` pares da atualização k."""
    ck, ak = cfg.c_k(k), cfg.a_k(k)
    grad = [0.0] * len(theta)
    for j, s in enumerate(scores):
        d = delta(cfg.seed, k, j)
        for i, di in enumerate(d):
            grad[i] += (2.0 * s - 1.0) / (2.0 * ck * di)
    n = len(scores)
    new = [x + ak * g / n for x, g in zip(theta, grad)]
    return project(new, cfg.c_k(k + 1))


# --------------------------------------------------------------------------- arquivos


def _write_json(path: Path, data) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def read_pairs(path: Path) -> dict[tuple[int, int], dict]:
    """Pares gravados, por (k, j). Uma última linha incompleta (processo morto no meio da
    escrita) é descartada e cortada do arquivo; duas linhas do mesmo par com placares
    diferentes são erro de determinismo."""
    if not path.exists():
        return {}
    raw = path.read_bytes()
    if raw and not raw.endswith(b"\n"):
        raw = raw[: raw.rfind(b"\n") + 1]
        path.write_bytes(raw)
    out: dict[tuple[int, int], dict] = {}
    for line in raw.decode("utf-8").splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        key = (r["k"], r["j"])
        if key in out and (out[key]["s1"], out[key]["s2"]) != (r["s1"], r["s2"]):
            raise RuntimeError(f"par {key} gravado duas vezes com resultados diferentes")
        out[key] = r
    return out


def _append(path: Path, row: dict) -> None:
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(row) + "\n")
        f.flush()


def _canon(d: dict) -> str:
    return json.dumps(d, sort_keys=True)


def _trees_match(saved: Optional[dict], now: Optional[dict]) -> bool:
    if not saved or not now:
        return True
    return all(saved.get(d) == now.get(d) for d in ("luna", "chess_engine"))


def _version_dict(name: str, genes: dict, search: dict, source: dict, notes: str) -> dict:
    return {
        "name": name,
        "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "notes": notes,
        "source": source,
        "search": search,
        "genome": Genome(genes, id=name).to_dict(),
    }


def _replay(cfg: SPSAConfig, theta0: list[float], pairs: dict) -> tuple[list[float], int]:
    """Theta depois das atualizações completas no log, e quantas foram."""
    theta, k = theta0, 0
    while k < cfg.updates:
        rows = [pairs.get((k + 1, j)) for j in range(cfg.batch)]
        if any(r is None for r in rows):
            break
        theta = update(cfg, theta, k + 1, [(r["s1"] + r["s2"]) / 2 for r in rows])
        k += 1
    return theta, k


# --------------------------------------------------------------------------- execução


def run_spsa(
    out_dir: str | Path,
    cfg: Optional[SPSAConfig] = None,
    workers: int = 0,
    hours: Optional[float] = None,
    log: Callable[[str], None] = print,
    pair_task: Optional[Callable] = None,
    control: Optional[Callable] = None,
) -> dict:
    """Roda (ou retoma) o SPSA em ``out_dir``. Devolve o estado com ``status``:
    ``pausado`` (fim do bloco de ``hours``), ``parado_no_controle`` ou ``concluido``.

    ``pair_task`` e ``control`` existem para os testes; o padrão joga xadrez de verdade."""
    from luna.evolution import code_trees
    from luna.promotion import _pair_task
    from luna.versions import load_version

    pair_task = pair_task or _pair_task
    control = control or _control_match
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    cfg_path = out / "config.json"
    trees = code_trees()

    if cfg_path.exists():
        saved = json.loads(cfg_path.read_text(encoding="utf-8"))
        saved_cfg = SPSAConfig(**saved["spsa"])
        if cfg is not None and _canon(asdict(cfg)) != _canon(asdict(saved_cfg)):
            raise RuntimeError(f"{cfg_path} tem outros parâmetros; o SPSA não muda no meio")
        cfg = saved_cfg
        if saved["livro_hash"] != book_hash(cfg.book):
            raise RuntimeError("o livro mudou desde o início do SPSA")
        if saved["gene_specs"] != {n: list(GENE_SPECS[n]) for n in GENE_NAMES}:
            raise RuntimeError("as faixas dos genes mudaram desde o início do SPSA")
        if not _trees_match(saved.get("code_trees"), trees):
            raise RuntimeError(
                "o código de luna/ ou chess_engine/ mudou desde o início do SPSA "
                f"({saved.get('code_trees')} -> {trees}); volte ao commit gravado"
            )
        base_genes = saved["base_genes"]
        if trees and trees.get("modificado"):
            log("Aviso: há mudanças não commitadas em luna/ ou chess_engine/")
    else:
        cfg = cfg or SPSAConfig()
        base_v = load_version(cfg.base)
        base_genes = dict(base_v.genome.genes)
        u0 = to_u(base_genes)
        if any(x < cfg.c or x > 1 - cfg.c for x in u0):
            raise ValueError("a base tem genes fora de [c, 1 - c] da faixa")
        _write_json(
            cfg_path,
            {
                "protocolo": PROTOCOL,
                "spsa": asdict(cfg),
                "genes": list(SPSA_GENES),
                "base_genes": base_genes,
                "gene_specs": {n: list(GENE_SPECS[n]) for n in GENE_NAMES},
                "livro_hash": book_hash(cfg.book),
                "code_trees": trees,
                "inicio": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            },
        )

    theta0 = to_u(base_genes)
    pairs_path = out / "pares.jsonl"
    pairs = read_pairs(pairs_path)
    theta, k_done = _replay(cfg, theta0, pairs)
    if k_done:
        log(f"Retomando: {k_done} de {cfg.updates} atualizações já aplicadas")
    configs = cfg.pair_configs()
    t_start = time.monotonic()
    state: dict = {}

    def save_state(status: str, extra: Optional[dict] = None) -> dict:
        dist = math.sqrt(sum((x - y) ** 2 for x, y in zip(theta, theta0)))
        nonlocal state
        state = {
            "protocolo": PROTOCOL,
            "status": status,
            "atualizacoes": k_done,
            "pares": k_done * cfg.batch,
            "theta": theta,
            "genes": from_u(theta, base_genes),
            "distancia_da_base": dist,
            **(extra or {}),
        }
        _write_json(out / "estado.json", state)
        return state

    executor = ProcessPoolExecutor(max_workers=workers or None) if workers != 1 else None
    try:
        while k_done < cfg.updates:
            if k_done == cfg.check_at and cfg.check_pairs > 0:
                ctl_path = out / "controle.json"
                if ctl_path.exists():
                    ctl = json.loads(ctl_path.read_text(encoding="utf-8"))
                else:
                    log(f"Controle: {cfg.check_pairs} pares de theta contra {cfg.base}")
                    genes = from_u(theta, base_genes)
                    ctl = control(cfg, genes, base_genes, out / "controle", workers, log)
                    ctl["continuar"] = ctl["elo"] >= cfg.check_min_elo
                    _write_json(ctl_path, ctl)
                if not ctl["continuar"]:
                    log(f"Controle: Elo {ctl['elo']:+.1f} abaixo de {cfg.check_min_elo}; fim")
                    return save_state("parado_no_controle", {"controle": ctl})
            if hours is not None and time.monotonic() - t_start > hours * 3600:
                log("Fim do bloco; retome com o mesmo comando")
                return save_state("pausado")
            k = k_done + 1
            todo = [j for j in range(cfg.batch) if (k, j) not in pairs]
            tasks = [pair_args(cfg, theta, base_genes, k, j, configs) for j in todo]
            results = executor.map(pair_task, tasks) if executor else map(pair_task, tasks)
            for j, (s1, s2, g1, g2) in zip(todo, results):
                row = {"k": k, "j": j, "s1": s1, "s2": s2, "g1": g1, "g2": g2}
                row["t"] = round(time.time())
                _append(pairs_path, row)
                pairs[(k, j)] = row
            scores = [(pairs[(k, j)]["s1"] + pairs[(k, j)]["s2"]) / 2 for j in range(cfg.batch)]
            theta = update(cfg, theta, k, scores)
            k_done = k
            if k % 25 == 0 or k == cfg.updates:
                media = sum(scores) / len(scores)
                log(f"Atualização {k}/{cfg.updates}: placar médio de theta+ {media:.3f}")
                save_state("rodando")
    finally:
        if executor:
            executor.shutdown(cancel_futures=True)

    genes = from_u(theta, base_genes)
    cand = _version_dict(
        "spsa1-final",
        genes,
        cfg.search,
        {"spsa": str(out), "protocolo": PROTOCOL, "atualizacoes": k_done},
        "Theta final do SPSA (candidata única; vai para a catraca em duas etapas).",
    )
    _write_json(out / "candidata.json", cand)
    log(f"SPSA concluído: candidata em {out / 'candidata.json'}")
    return save_state("concluido")


def _control_match(cfg: SPSAConfig, genes: dict, base_genes: dict, out: Path, workers, log):
    """Controle de futilidade: pares novos (semente própria) de theta contra a base."""
    from luna.promotion import PromotionConfig, run_promotion_match

    pc = PromotionConfig(
        sequential=False,
        confirm=False,
        max_games=2 * cfg.check_pairs,
        seed=f"{cfg.seed}-controle",
        search=cfg.search,
        book=cfg.book,
        random_plies=cfg.random_plies,
        max_plies=cfg.max_plies,
        adjudicate_material=cfg.adjudicate_material,
        out_dir=str(out),
    )
    cand = Genome(genes, id="spsa-controle")
    base = Genome(base_genes, id=cfg.base)
    r = run_promotion_match(cand, base, pc, workers, log)
    return {"elo": r.elo, "erro": r.elo_error, "partidas": r.games, "placar": r.score}


def status(out_dir: str | Path) -> dict:
    """Estado atual, refeito do log, sem jogar."""
    out = Path(out_dir)
    saved = json.loads((out / "config.json").read_text(encoding="utf-8"))
    cfg = SPSAConfig(**saved["spsa"])
    theta0 = to_u(saved["base_genes"])
    theta, k = _replay(cfg, theta0, read_pairs(out / "pares.jsonl"))
    return {
        "atualizacoes": k,
        "de": cfg.updates,
        "pares": k * cfg.batch,
        "distancia_da_base": math.sqrt(sum((x - y) ** 2 for x, y in zip(theta, theta0))),
        "genes": from_u(theta, saved["base_genes"]),
    }
