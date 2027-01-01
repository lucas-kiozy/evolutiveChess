"""Redução de lances tardios (LMR), passo 2 do ponto 3 aprovado pelo Lucas em 2026-11-27."""

from luna.adapters import new_game
from luna.genome import Genome
from luna.search import SearchConfig, Searcher

MIDDLEGAME = "r1bq1rk1/pp2bppp/2n1pn2/3p4/2PP4/2N1PN2/PP1B1PPP/R2QKB1R w KQ - 0 9"


def _search(fen, depth, lmr):
    config = SearchConfig(depth=depth, null_move=True, lmr=lmr)
    searcher = Searcher(Genome.reference(), config)
    state = new_game("chess_engine", fen)
    move = searcher.choose_move(state)
    assert state.fen() == fen
    return state.uci(move), searcher


def test_lmr_still_finds_mates_and_wins_material():
    assert _search("6k1/5ppp/8/8/8/8/5PPP/R5K1 w - - 0 1", 4, True)[0] == "a1a8"
    assert _search("4k3/8/8/3q4/8/8/8/3RK3 w - - 0 1", 4, True)[0] == "d1d5"


def test_lmr_searches_fewer_nodes():
    _, on = _search(MIDDLEGAME, 5, True)
    _, off = _search(MIDDLEGAME, 5, False)
    assert on.nodes < off.nodes


def test_reducao_logaritmica():
    from luna.search import log_reduction

    assert [log_reduction(3, i) for i in (4, 15, 40)] == [1, 1, 1]  # sobra pelo menos 1
    assert [log_reduction(8, i) for i in (4, 12, 40)] == [1, 3, 4]
    assert log_reduction(200, 200) == log_reduction(63, 63)


def test_lmr_round_trips_and_is_off_by_default():
    from dataclasses import asdict

    assert SearchConfig().lmr is False
    config = SearchConfig(lmr=True)
    assert SearchConfig.from_dict(asdict(config)).lmr is True
