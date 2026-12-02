"""Livro de aberturas Caro-Kann (decisão do Lucas em 2026-12-02)."""

import chess

from luna.openings import BOOK, BOOK_CARO_KANN, BOOKS, DEFAULT_BOOK, book_hash


def test_caro_kann_book_has_40_legal_distinct_lines_starting_with_e4_c6():
    assert len(BOOK_CARO_KANN) == 40
    positions = set()
    for line in BOOK_CARO_KANN:
        assert line[:2] == ("e2e4", "c7c6")
        assert 8 <= len(line) <= 20
        board = chess.Board()
        for uci in line:
            move = chess.Move.from_uci(uci)
            assert move in board.legal_moves, line
            board.push(move)
        positions.add(board.epd())
    assert len(positions) == 40


def test_books_registry_keeps_the_old_book_and_defaults_to_caro_kann():
    assert BOOKS["misto"] is BOOK and BOOKS["caro-kann"] is BOOK_CARO_KANN
    assert DEFAULT_BOOK == "caro-kann"
    assert book_hash("misto") != book_hash("caro-kann")
    assert book_hash("misto") == "dae73ad121d8"  # o livro antigo não pode mudar
