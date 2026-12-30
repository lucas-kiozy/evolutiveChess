import chess
import pytest

from rating.historico import segue
from rating.stockfish_opponent import StockfishOpponent, find_stockfish

VAIVEM = ["g1f3", "g8f6", "f3g1", "f6g8"]


def test_segue_guarda_os_lances_anteriores():
    real, guardado = chess.Board(), None
    for uci in VAIVEM * 2:
        guardado = segue(guardado, real.fen())
        real.push_uci(uci)
    guardado = segue(guardado, real.fen())
    assert guardado.fen() == real.fen()
    assert guardado.move_stack == real.move_stack
    assert guardado.is_repetition(3)


def test_segue_atravessa_avanco_duplo_de_peao():
    real, guardado = chess.Board(), None
    for uci in ["e2e4", "c7c6", "d2d4", "d7d5", "e4e5", "f7f5"]:  # o último permite en passant
        guardado = segue(guardado, real.fen())
        real.push_uci(uci)
    guardado = segue(guardado, real.fen())
    assert guardado.move_stack == real.move_stack


def test_segue_recomeca_em_outra_partida():
    board = chess.Board()
    board.push_uci("e2e4")
    outra = chess.Board("8/8/8/4k3/8/8/4P3/4K3 w - - 0 1")
    assert segue(board, outra.fen()).move_stack == []


def _ida_e_volta(board, lance):
    """Lances que saem de ``board`` por ``lance`` e voltam a ele, para repetir a posição."""
    volta = chess.Move(lance.to_square, lance.from_square)
    board = board.copy()
    board.push(lance)
    for resposta in list(board.legal_moves):
        board.push(resposta)
        if volta in board.legal_moves:
            board.push(volta)
            fim = chess.Move(resposta.to_square, resposta.from_square)
            if fim in board.legal_moves:
                return [lance, resposta, volta, fim]
            board.pop()
        board.pop()
    raise AssertionError("sem ida e volta")


@pytest.mark.skipif(find_stockfish() is None, reason="Stockfish não instalado")
def test_stockfish_evita_a_tripla_repeticao_quando_ganha():
    """Rei e dama contra rei: o lance preferido sem histórico completa a tripla repetição."""
    board = chess.Board("4k3/8/8/8/8/8/8/3QK3 w - - 0 1")
    with StockfishOpponent(3190, movetime=0.1) as sf:
        def joga(b, guardado):
            sf.new_game()
            sf.board = guardado
            return chess.Move.from_uci(sf.choose_move(b.fen(), [m.uci() for m in b.legal_moves]))

        preferido = joga(board, None)
        for lance in _ida_e_volta(board, preferido) * 2:
            board.push(lance)
        guardado = board.copy()
        guardado.pop()
        lance = joga(board, guardado)
        assert sf.board.move_stack[:-1] == board.move_stack
        assert lance != preferido
