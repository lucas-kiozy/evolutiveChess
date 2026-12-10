"""Caminho rápido da avaliação (aceleração da busca, decisão D de 2026-12-10).

A avaliação lê o tabuleiro do motor próprio direto, mas tem de dar exatamente o mesmo
número que o caminho genérico, bit a bit, para a busca escolher os mesmos lances."""

import random

from luna.adapters import new_game
from luna.evaluation import _evaluate_generic, evaluate
from luna.genome import Genome


def _positions(n: int = 300, seed: int = 2026):
    rng = random.Random(seed)
    out = []
    while len(out) < n:
        s = new_game("chess_engine")
        for _ in range(rng.randrange(0, 120)):
            moves = sorted(s.legal_moves(), key=s.uci)
            if not moves or s.outcome() is not None:
                break
            s.push(rng.choice(moves))
        out.append(s)
    return out


def test_evaluate_fast_path_matches_generic():
    rng = random.Random(7)
    genomes = [Genome.reference()] + [Genome.random(rng) for _ in range(5)]
    for s in _positions():
        for g in genomes:
            assert evaluate(s, g) == _evaluate_generic(s, g.genes)


def test_mobility_diff_matches_mobility():
    for s in _positions(200, seed=11):
        assert s.mobility_diff() == s.mobility(True) - s.mobility(False)


def test_python_chess_backend_still_uses_the_generic_path():
    import pytest

    pytest.importorskip("chess")
    s = new_game("python-chess")
    e = new_game("chess_engine")
    g = Genome.reference()
    assert evaluate(s, g) == evaluate(e, g)
