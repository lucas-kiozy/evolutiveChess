"""PVS, tabelas mantidas entre lances, gerador só de capturas e SEE com poda delta na
quiescência (opções 2 e 3 da revisão de 2026-12-17, aprovadas pelo Lucas)."""

import random
from dataclasses import asdict

import pytest

from chess_engine import Board
from luna.adapters import new_game
from luna.adapters.chess_engine import ChessEngineGame
from luna.genome import Genome
from luna.search import SearchConfig, Searcher

MIDDLEGAME = "r1bq1rk1/pp2bppp/2n1pn2/3p4/2PP4/2N1PN2/PP1B1PPP/R2QKB1R w KQ - 0 9"


def _search(fen, depth, **kw):
    searcher = Searcher(Genome.reference(), SearchConfig(depth=depth, null_move=True, **kw))
    state = new_game("chess_engine", fen)
    move = searcher.choose_move(state)
    assert state.fen() == fen
    return state.uci(move), searcher


def test_legal_captures_match_filtered_legal_moves():
    rng = random.Random(3)
    for _ in range(60):
        board = Board()
        for _ in range(rng.randint(0, 100)):
            moves = board.legal_moves()
            if not moves:
                break
            expected = sorted(m for m in moves if board.is_capture(m) or m >> 12)
            assert sorted(board.legal_captures()) == expected, board.fen()
            board.push(rng.choice(moves))


@pytest.mark.parametrize(
    "fen, uci, value",
    [
        ("4k3/8/8/3p4/4P3/8/8/4K3 w - - 0 1", "e4d5", 100),  # peão livre
        ("4k3/8/2p5/3p4/4P3/8/8/4K3 w - - 0 1", "e4d5", 0),  # peão por peão
        ("4k3/8/2p5/3n4/8/8/3Q4/4K3 w - - 0 1", "d2d5", -600),  # dama por cavalo defendido
        ("4k3/8/2p5/3n4/8/8/3R4/3RK3 w - - 0 1", "d2d5", -100),  # torre por cavalo e peão, raio-x
    ],
)
def test_see_values(fen, uci, value):
    game = ChessEngineGame(fen)
    assert game.see(game.parse_uci(uci)) == value


def test_new_options_still_find_mates_and_win_material():
    for kw in ({"pvs": True}, {"qs_see": True}, {"pvs": True, "lmr": True, "qs_see": True}):
        assert _search("6k1/5ppp/8/8/8/8/5PPP/R5K1 w - - 0 1", 4, **kw)[0] == "a1a8"
        assert _search("4k3/8/8/3q4/8/8/8/3RK3 w - - 0 1", 4, **kw)[0] == "d1d5"


def test_pvs_keeps_the_minimax_value():
    move_on, on = _search(MIDDLEGAME, 4, pvs=True)
    move_off, off = _search(MIDDLEGAME, 4)
    assert (move_on, on.last_score) == (move_off, off.last_score)


def test_qs_see_searches_fewer_nodes():
    _, on = _search(MIDDLEGAME, 4, qs_see=True)
    _, off = _search(MIDDLEGAME, 4)
    assert on.nodes < off.nodes


def test_keep_tables_reuses_and_clears_on_new_game():
    searcher = Searcher(Genome.reference(), SearchConfig(depth=3, null_move=True, keep_tables=True))
    state = new_game("chess_engine", MIDDLEGAME)
    searcher.choose_move(state)
    assert searcher._tt
    kept = dict(searcher._tt)
    state2 = new_game("chess_engine", MIDDLEGAME)
    searcher.choose_move(state2)  # mesmo lado na raiz: a tabela continua
    assert set(kept) <= set(searcher._tt)
    searcher.new_game()
    assert not searcher._tt


def test_new_options_round_trip_and_are_off_by_default():
    config = SearchConfig()
    assert (config.pvs, config.keep_tables, config.qs_see) == (False, False, False)
    on = SearchConfig(pvs=True, keep_tables=True, qs_see=True)
    back = SearchConfig.from_dict(asdict(on))
    assert (back.pvs, back.keep_tables, back.qs_see) == (True, True, True)


def test_busca_oficial_liga_o_pacote():
    from luna.promotion import OFFICIAL_SEARCH_FLAGS, official_search

    for cfg in (official_search(), official_search(depth=3), official_search(time_limit=0)):
        for campo, valor in OFFICIAL_SEARCH_FLAGS.items():
            assert getattr(cfg, campo) == valor
