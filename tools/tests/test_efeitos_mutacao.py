"""Distribuição dos efeitos de mutação (proposta de 2026-12-02)."""

import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import efeitos_mutacao as dfe  # noqa: E402

from luna.genome import Genome  # noqa: E402


def _matrix(sigma_score: float, m=24, p=150, seed=1):
    rng = random.Random(seed)
    effects = [rng.gauss(0, sigma_score) for _ in range(m)]
    pair = [rng.gauss(0, 0.1) for _ in range(p)]  # mesmos pares para todos
    vals = (0.0, 0.25, 0.5, 0.75, 1.0)
    y = []
    for e in effects:
        row = []
        for j in range(p):
            x = 0.5 + e + pair[j] + rng.gauss(0, 0.2)
            row.append(min(vals, key=lambda v: abs(v - x)))
        y.append(row)
    return y


def test_anova_recovers_zero_and_real_variation():
    none = dfe.anova(_matrix(0.0))
    some = dfe.anova(_matrix(0.03))  # ~21 Elo
    assert none["sigma_m_elo"] < 10
    assert 12 < some["sigma_m_elo"] < 30
    assert abs(none["mu_elo"]) < 10


def test_decision_rules():
    a = {"sigma_m_elo": 20, "cauda_acima_de_15": 0.2, "mu_elo": 0, "erro_por_mutante_elo": 16}
    b = {"cauda_ic90": [0.05, 0.3]}
    assert dfe.decide(a, b) == {"fase2": "AG", "escala_de_mutacao": 0.05, "estender_pares": False}
    a2 = {**a, "sigma_m_elo": 8, "mu_elo": -25, "erro_por_mutante_elo": 30}
    assert dfe.decide(a2, b) == {"fase2": "SPSA", "escala_de_mutacao": 0.02, "estender_pares": True}


def test_mutants_are_reproducible_and_different_from_the_base():
    base = Genome.reference()
    one = dfe.make_mutants(base, "b", 5, "s")
    two = dfe.make_mutants(base, "b", 5, "s")
    assert [m.genes for m in one] == [m.genes for m in two]
    assert all(m.genes != base.genes for m in one)
    assert len({m.id for m in one}) == 5


def test_bootstrap_shapes():
    b = dfe.bootstrap(_matrix(0.02, m=6, p=20), reps=50)
    assert set(b) == {"sigma_m_ic90", "mu_ic90", "cauda_ic90"}
