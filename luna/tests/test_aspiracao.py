"""Janelas de aspiração na raiz, passo 3 do ponto 3 aprovado pelo Lucas em 2026-11-27."""

import pytest

from luna.adapters import new_game
from luna.genome import Genome
from luna.search import SearchConfig, Searcher, TimeBudget

POSITIONS = [
    "r1bq1rk1/pp2bppp/2n1pn2/3p4/2PP4/2N1PN2/PP1B1PPP/R2QKB1R w KQ - 0 9",
    "r2q1rk1/ppp2ppp/2np1n2/2b1p1B1/2B1P1b1/2NP1N2/PPP2PPP/R2Q1RK1 w - - 0 8",
    "4k3/8/8/3q4/8/8/8/3RK3 w - - 0 1",
    "6k1/5ppp/8/8/8/8/5PPP/R5K1 w - - 0 1",
]


def _search(fen, aspiration):
    budget = TimeBudget(move_time=600, extended_time=600)
    config = SearchConfig(depth=5, budget=budget, null_move=True, aspiration=aspiration)
    searcher = Searcher(Genome.reference(), config)
    state = new_game("chess_engine", fen)
    move = searcher.choose_move(state)
    assert state.fen() == fen
    return state.uci(move), searcher.last_score, searcher.nodes


@pytest.mark.parametrize("fen", POSITIONS)
def test_aspiration_keeps_the_move_and_the_score(fen):
    a, b = _search(fen, False), _search(fen, True)
    assert a[0] == b[0]
    assert a[1] == pytest.approx(b[1], abs=1e-6)


def test_aspiration_is_off_by_default():
    assert SearchConfig().aspiration is False
