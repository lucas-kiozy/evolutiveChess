"""Poda por lance nulo (passo 1 do ponto 3 aprovado pelo Lucas em 2026-11-27)."""

import pytest

from luna.adapters import new_game
from luna.genome import Genome
from luna.search import SearchConfig, Searcher

MIDDLEGAME = "r1bq1rk1/pp2bppp/2n1pn2/3p4/2PP4/2N1PN2/PP1B1PPP/R2QKB1R w KQ - 0 9"


@pytest.mark.parametrize("backend", ["chess_engine", "python-chess"])
def test_push_null_and_pop_restore_the_position(backend):
    state = new_game(backend, "r1bqkbnr/pppp1ppp/2n5/4p3/3PP3/5N2/PPP2PPP/RNBQKB1R b KQkq d3 0 3")
    fen, key, ply = state.fen(), state.key(), state.ply
    state.push_null()
    assert state.white_to_move and state.ply == ply + 1
    assert " - " in state.fen()  # o en passant some depois do lance nulo
    state.push(state.legal_moves()[0])
    state.pop()
    assert state.pop() is None or backend == "python-chess"
    assert (state.fen(), state.key(), state.ply) == (fen, key, ply)


def test_non_pawn_material():
    state = new_game("chess_engine", "4k3/pppp4/8/8/8/8/4P3/4KN2 w - - 0 1")
    assert state.has_non_pawn_material(True) and not state.has_non_pawn_material(False)


def _search(fen, depth, null_move):
    searcher = Searcher(Genome.reference(), SearchConfig(depth=depth, null_move=null_move))
    state = new_game("chess_engine", fen)
    move = searcher.choose_move(state)
    assert state.fen() == fen
    return state.uci(move), searcher


def test_null_move_still_finds_mates():
    assert _search("6k1/5ppp/8/8/8/8/5PPP/R5K1 w - - 0 1", 4, True)[0] == "a1a8"
    # mate em 2: Dh6! e Dg7#
    move, _ = _search("5rk1/5p1p/5PpQ/8/8/8/5PPP/6K1 w - - 0 1", 5, True)
    assert move in ("h6g7", "h6h7")


def test_null_move_is_off_in_pawn_endings_and_searches_fewer_nodes():
    # Final de peões: sem peças, o lance nulo não é tentado e o resultado não muda.
    fen = "8/8/1k6/2p5/2P5/1K6/8/8 w - - 0 1"
    assert _search(fen, 6, True)[0] == _search(fen, 6, False)[0]
    _, on = _search(MIDDLEGAME, 4, True)
    _, off = _search(MIDDLEGAME, 4, False)
    assert on.nodes < off.nodes


def test_official_games_use_null_move_and_training_does_not():
    from luna.evolution import TRAINING_SEARCH
    from luna.promotion import official_search

    assert official_search().null_move and official_search(3).null_move
    assert not TRAINING_SEARCH.null_move
