"""Avaliação, profundidade, nós e tempo de cada lance da Luna nos comentários do PGN
(S2.3 e S6.1 da revisão de 2026-12-21)."""

import io

import chess.pgn

from luna.genome import Genome
from luna.player import FIRST_MOVES, LunaPlayer
from rating.match import analysis_comment, play_game


def test_comentario_no_formato_do_lichess():
    a = {"score": 35.0, "depth": 9, "nodes": 1234, "seconds": 6.24}
    assert analysis_comment(a, True) == "[%eval +0.35] [%depth 9] [%nodes 1234] [%emt 0:00:06.2]"
    assert analysis_comment(a, False).startswith("[%eval -0.35]")
    assert analysis_comment({"score": 100_000 - 3}, True) == "[%eval #2]"
    assert analysis_comment({"score": 100_000 - 3}, False) == "[%eval #-2]"
    assert analysis_comment(None, True) == ""


def test_partida_grava_a_analise_de_cada_lance_buscado():
    white = LunaPlayer(Genome.reference(), depth=1, time_limit=0, first_moves=FIRST_MOVES)
    black = LunaPlayer(Genome.reference(), depth=1, time_limit=0)
    res = play_game(white, black, max_plies=8)
    game = chess.pgn.read_game(io.StringIO(res.pgn))
    nodes = list(game.mainline())
    assert len(nodes) == 8
    assert nodes[0].eval() is None  # 1.e4 é lance fixo, sem busca
    for node in nodes[1:]:
        assert node.eval() is not None
    assert res.pgn.count("[%nodes ") == 7
