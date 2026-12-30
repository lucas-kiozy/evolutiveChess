"""Distribuição dos efeitos de mutação (DFE) da Luna: há variação útil para a seleção?

Proposta de implementação de 2026-12-02 (reavaliação dos especialistas, aprovada pelo
Lucas). O treino-v5 não progrediu porque a seleção quase não enxergava diferenças de
força. Antes de escolher entre um AG com mais partidas por Luna e o SPSA, este
experimento mede quanto uma mutação típica muda a força: é o experimento clássico de
distribuição de efeitos de mutação (Eyre-Walker e Keightley 2007, *Nature Reviews
Genetics* 8:610-618; citado de memória).

Desenho:

- ``--mutantes`` mutantes da base, gerados pelo operador real do treino (``mutate``,
  com reflexão nos limites e taxa própria dos genes inteiros), com semente fixa;
- cada mutante joga ``--pares`` pares contra a base, **os mesmos pares para todos**
  (mesma semente: mesma abertura do livro e mesmos lances aleatórios), na busca dada
  (padrão: a do treino-v5);
- análise por ANOVA de dois fatores sem repetição (mutante x par) sobre o placar médio
  de cada par. A variância entre mutantes, já sem o ruído das partidas, é
  sigma_M^2 = (QM_mutante - QM_resíduo) / n_pares, convertida para Elo pela inclinação
  da curva logística no placar médio. Usar a variância simples dos Elo por mutante
  subestimaria sigma_M, porque os pares são os mesmos para todos;
- a cauda P(efeito > +15) = 1 - Phi((15 - mu) / sigma_M) e intervalos de 90% por
  bootstrap que reamostra mutantes e pares.

Critérios pré-registrados (proposta corrigida de 2026-12-02):

- sigma_M >= 15 Elo e P(> +15) >= 0,10, com o limite inferior de 90% da cauda acima de
  0,02: há matéria-prima para um AG (fase 2-AG);
- caso contrário: fase 2-SPSA;
- mu <= -20 Elo: a escala de mutação passa de 0,05 para 0,02 em qualquer desenho seguinte;
- erro-padrão por mutante acima de 25 Elo: manter os mutantes e estender os pares.

Custo: 24 x 150 pares = 7.200 partidas, ~18 h no ritmo do treino. Retomável: rode de
novo o mesmo comando. Rodar só com a máquina livre. Exemplo::

    python tools/efeitos_mutacao.py --base luna-v5 --mutantes 24 --pares 150 \\
        --busca treino --out /caminho/dfe
"""

from __future__ import annotations

import argparse
import json
import math
import random
import sys
from pathlib import Path
from statistics import NormalDist

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from luna import promotion  # noqa: E402
from luna.genome import Genome, exige_so_genes, mutate  # noqa: E402
from luna.versions import load_version, official_name  # noqa: E402

#: Critérios pré-registrados (ver o docstring).
SIGMA_AG = 15.0
TAIL_ELO = 15.0
TAIL_AG = 0.10
TAIL_LOWER_AG = 0.02
MU_SMALLER_STEP = -20.0
MAX_SE_PER_MUTANT = 25.0


def make_mutants(
    base: Genome,
    name: str,
    n: int,
    seed: str,
    rate: float = 0.2,
    scale: float = 0.05,
    integer_rate: float = 0.05,
) -> list[Genome]:
    """``n`` mutantes da base pelo operador do treino; um sorteio sem mudança é refeito."""
    rng = random.Random(f"{seed}-mutantes")
    out = []
    while len(out) < n:
        m = mutate(
            base,
            rng,
            rate,
            scale,
            id=f"{name}-mut{len(out):02d}",
            integer_rate=integer_rate,
            boundary="reflect",
        )
        if m.genes != base.genes:
            out.append(m)
    return out


def _elo(score: float) -> float:
    score = min(max(score, 1e-3), 1 - 1e-3)
    return -400.0 * math.log10(1.0 / score - 1.0)


def _slope(score: float) -> float:
    """dElo/dplacar no placar dado."""
    score = min(max(score, 1e-3), 1 - 1e-3)
    return 400.0 / (math.log(10) * score * (1 - score))


def anova(y: list[list[float]]) -> dict:
    """ANOVA mutante x par sobre ``y[mutante][par]`` (placar médio de cada par)."""
    m, p = len(y), len(y[0])
    grand = sum(map(sum, y)) / (m * p)
    rows = [sum(r) / p for r in y]
    cols = [sum(y[i][j] for i in range(m)) / m for j in range(p)]
    ss_m = p * sum((r - grand) ** 2 for r in rows)
    ss_res = sum((y[i][j] - rows[i] - cols[j] + grand) ** 2 for i in range(m) for j in range(p))
    qm_m = ss_m / (m - 1)
    qm_res = ss_res / ((m - 1) * (p - 1))
    var_m = max(0.0, (qm_m - qm_res) / p)
    slope = _slope(grand)
    sigma = slope * math.sqrt(var_m)
    mu = _elo(grand)
    tail = 1.0 - NormalDist().cdf((TAIL_ELO - mu) / sigma) if sigma > 0 else float(mu > TAIL_ELO)
    return {
        "mutantes": m,
        "pares": p,
        "placar_medio": grand,
        "mu_elo": mu,
        "sigma_m_elo": sigma,
        "cauda_acima_de_15": tail,
        "qm_mutante": qm_m,
        "qm_residuo": qm_res,
        "erro_por_mutante_elo": slope * math.sqrt(qm_res / p),
        "elo_por_mutante": [_elo(r) for r in rows],
    }


def bootstrap(y: list[list[float]], reps: int = 2000, seed: int = 0) -> dict:
    """Intervalos de 90% de sigma_M, mu e da cauda, reamostrando mutantes e pares."""
    rng = random.Random(seed)
    m, p = len(y), len(y[0])
    sig, mus, tails = [], [], []
    for _ in range(reps):
        ri = [rng.randrange(m) for _ in range(m)]
        ci = [rng.randrange(p) for _ in range(p)]
        a = anova([[y[i][j] for j in ci] for i in ri])
        sig.append(a["sigma_m_elo"])
        mus.append(a["mu_elo"])
        tails.append(a["cauda_acima_de_15"])

    def ci90(v: list[float]) -> list[float]:
        v = sorted(v)
        return [v[int(0.05 * (len(v) - 1))], v[int(0.95 * (len(v) - 1))]]

    return {"sigma_m_ic90": ci90(sig), "mu_ic90": ci90(mus), "cauda_ic90": ci90(tails)}


def decide(a: dict, b: dict) -> dict:
    """Aplica os critérios pré-registrados."""
    ag = (
        a["sigma_m_elo"] >= SIGMA_AG
        and a["cauda_acima_de_15"] >= TAIL_AG
        and b["cauda_ic90"][0] > TAIL_LOWER_AG
    )
    return {
        "fase2": "AG" if ag else "SPSA",
        "escala_de_mutacao": 0.02 if a["mu_elo"] <= MU_SMALLER_STEP else 0.05,
        "estender_pares": a["erro_por_mutante_elo"] > MAX_SE_PER_MUTANT,
    }


def pair_matrix(out: Path, names: list[str]) -> list[list[float]]:
    """Placar médio de cada par, por mutante, só com os pares que todos jogaram."""
    by_mutant = []
    for name in names:
        rows = (out / name / "pares.jsonl").read_text(encoding="utf-8").splitlines()
        scores = {}
        for line in rows:
            if line.strip():
                r = json.loads(line)
                scores[r["i"]] = (r["s1"] + r["s2"]) / 2
        by_mutant.append(scores)
    common = sorted(set.intersection(*(set(s) for s in by_mutant)))
    return [[s[i] for i in common] for s in by_mutant]


def run(args: argparse.Namespace, log=print) -> dict:
    base_v = load_version(args.base or official_name())
    exige_so_genes(base_v.genome, "efeitos_mutacao")
    base = Genome(dict(base_v.genome.genes), id=base_v.name)
    mutants = make_mutants(
        base, base_v.name, args.mutantes, args.seed, args.taxa, args.escala, args.taxa_inteiros
    )
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "mutantes.json").write_text(
        json.dumps([m.to_dict() for m in mutants], indent=1), encoding="utf-8"
    )
    search = promotion.parse_search(args.busca)
    for k, m in enumerate(mutants):
        d = out / f"mut{k:02d}"
        if (d / "resultado.json").exists():
            continue
        log(f"Mutante {k + 1}/{len(mutants)}: {args.pares} pares")
        cfg = promotion.PromotionConfig(
            sequential=False,
            confirm=False,
            max_games=2 * args.pares,
            seed=args.seed,  # os mesmos pares para todos os mutantes
            search=search,
            book=args.livro,
            out_dir=str(d),
        )
        promotion.run_promotion_match(m, base, cfg, args.workers, log)
    y = pair_matrix(out, [f"mut{k:02d}" for k in range(len(mutants))])
    a = anova(y)
    b = bootstrap(y, args.bootstrap)
    report = {
        "base": base_v.name,
        "busca": args.busca,
        "livro": args.livro,
        "semente": args.seed,
        **a,
        **b,
        "decisao": decide(a, b),
    }
    (out / "resumo.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument(
        "--base", default=None, help="versão da Luna (nome ou caminho; padrão: a oficial)"
    )
    ap.add_argument("--mutantes", type=int, default=24)
    ap.add_argument("--pares", type=int, default=150)
    ap.add_argument(
        "--busca", default="treino", help="treino, oficial, tempo:S, nos:N ou config.json"
    )
    ap.add_argument("--livro", default="caro-kann")
    ap.add_argument("--seed", default="dfe-2026-12-02")
    ap.add_argument("--taxa", type=float, default=0.2, help="taxa de mutação por gene")
    ap.add_argument("--escala", type=float, default=0.05, help="desvio, fração da faixa")
    ap.add_argument("--taxa-inteiros", type=float, default=0.05)
    ap.add_argument("--bootstrap", type=int, default=2000)
    ap.add_argument("--workers", type=int, default=0, help="0 = número de CPUs")
    ap.add_argument("--out", required=True)
    report = run(ap.parse_args(argv))
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
