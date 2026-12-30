"""Histórico da partida para adversários UCI, que recebem só a FEN de cada posição.

Um motor que recebe apenas ``position fen ...`` não sabe quais posições já apareceram: ele
repete a posição mesmo ganhando, e o rating de quem se salva com o empate sai inflado.
"""

from __future__ import annotations

from typing import Optional

import chess


def mesma_posicao(a: chess.Board, b: chess.Board) -> bool:
    # O EPD só traz a casa de en passant quando a captura é legal, como a FEN recebida.
    return a.epd() == b.epd()


def segue(board: Optional[chess.Board], fen: str) -> chess.Board:
    """``board`` avançado até ``fen`` pelo lance do adversário, com os lances anteriores.

    Se ``fen`` não continua a partida guardada, devolve um tabuleiro novo, sem histórico.
    """
    alvo = chess.Board(fen)
    if board is None:
        return alvo
    if mesma_posicao(board, alvo):
        return board
    for lance in list(board.legal_moves):
        board.push(lance)
        if mesma_posicao(board, alvo):
            return board
        board.pop()
    return alvo
