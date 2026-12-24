"""Baralhos do modo "Ache a tática" (tools/taticas_tabuleiro.py)."""

import json
import sys
from pathlib import Path

import pytest

chess = pytest.importorskip("chess")

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))

import taticas_tabuleiro as tt  # noqa: E402


def test_linhas_do_lichess_batem_com_a_suite():
    linhas = tt.ler_linhas(tt.LINHAS)
    baralho = tt.juntar_lichess(tt.ler_epd(tt.SUITES / "puzzles-dev.epd"), linhas)
    assert len(baralho) == len(linhas) == 1556
    for p in baralho:
        board = chess.Board(p["fen"])
        for uci in p["line"]:
            board.push(board.parse_uci(uci))  # ValueError se o lance for ilegal
        assert len(p["line"]) % 2 == 1  # termina num lance de quem resolve
        assert "mate" not in p["temas"] or board.is_checkmate()
        assert p["info"].startswith("rating ") and "·" not in p["info"]


def test_cortar_linha():
    board = chess.Board()
    pv = [chess.Move.from_uci(u) for u in "e2e4 e7e5 g1f3 b8c6 f1b5 a7a6 b5a4 g8f6 e1g1".split()]
    assert tt.cortar_linha(board, pv) == [m.uci() for m in pv[:7]]
    assert tt.cortar_linha(board, pv[:4]) == [m.uci() for m in pv[:3]]
    mate = [chess.Move.from_uci(u) for u in "f2f3 e7e5 g2g4 d8h4".split()]
    assert tt.cortar_linha(board, mate) == [m.uci() for m in mate]


def test_baralhos_embutidos():
    html = (RAIZ / "tabuleiro" / "tabuleiro.html").read_text(encoding="utf-8")
    taticas = json.loads(tt.DATA_RE.search(html).group(2))["taticas"]
    for nome in ("luna", "wac"):
        for p in taticas[nome]:
            assert p["line"][0] == p["bm"][0] and not set(p.get("ok", [])) & set(p["bm"])
            board = chess.Board(p["fen"])
            assert all(
                chess.Move.from_uci(u) in board.legal_moves for u in p["bm"] + p.get("ok", [])
            )
    for p in taticas["luna"]:
        perda = tt.win_chance(p["cp"]) - tt.win_chance(p["jogou"]["cp"])
        assert perda > tt.ERRO_MINIMO - tt.QUASE_IGUAL, p["id"]
