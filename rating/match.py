"""Partida entre dois ``MovePlayer`` arbitrada pelo python-chess.

O python-chess é usado só como árbitro neutro (regras, fim de jogo, PGN), para
que a medição de rating não dependa do motor que a Luna usa internamente.
"""

from __future__ import annotations

import io
from dataclasses import dataclass, field
from typing import Optional

import chess
import chess.pgn

from rating.player import MovePlayer

#: Limite de lances (meios-lances) antes de declarar empate por adjudicação.
DEFAULT_MAX_PLIES = 500


@dataclass
class MatchResult:
    """Resultado de uma partida do ponto de vista das brancas e das pretas."""

    result: str  # "1-0", "0-1" ou "1/2-1/2"
    termination: str  # checkmate, stalemate, illegal_move, max_plies...
    plies: int
    moves: list[str] = field(default_factory=list)
    checks_by_white: int = 0
    checks_by_black: int = 0
    pgn: str = ""

    def score_for(self, color: chess.Color) -> float:
        if self.result == "1/2-1/2":
            return 0.5
        white_won = self.result == "1-0"
        return 1.0 if white_won == (color == chess.WHITE) else 0.0


#: Escores acima disto são mate (``luna.evaluation.MATE_SCORE`` menos o maior meio-lance).
_MATE_FROM = 100_000 - 1_000


def analysis_comment(analysis: Optional[dict], white_moved: bool) -> str:
    """Comentário PGN com o que o jogador viu no lance, na convenção do Lichess e do
    ChessBase: ``[%eval +0.35]`` (peões, do ponto de vista das brancas) ou ``[%eval #3]``,
    ``[%depth 9]``, ``[%nodes 123456]`` e ``[%emt 0:00:06.2]``. Vazio sem análise."""
    if not analysis:
        return ""
    parts = []
    score = analysis.get("score")
    if score is not None:
        white = score if white_moved else -score
        if abs(white) >= _MATE_FROM:
            plies = 100_000 - abs(white)
            moves = max(1, (int(plies) + 1) // 2)
            parts.append(f"[%eval #{'' if white > 0 else '-'}{moves}]")
        else:
            parts.append(f"[%eval {white / 100:+.2f}]")
    if analysis.get("depth"):
        parts.append(f"[%depth {int(analysis['depth'])}]")
    if analysis.get("nodes"):
        parts.append(f"[%nodes {int(analysis['nodes'])}]")
    seconds = analysis.get("seconds")
    if seconds is not None:
        m, sec = divmod(float(seconds), 60)
        h, m = divmod(int(m), 60)
        parts.append(f"[%emt {h}:{m:02d}:{sec:04.1f}]")
    return " ".join(parts)


def _set_comment(node, text: str) -> None:
    """Comentário de um lance, no python-chess 1.x (``comment``) e 2.x (``comments``)."""
    if hasattr(type(node), "comments"):
        node.comments = [text]
    else:
        node.comment = text


def _notify_new_game(player: MovePlayer, color: chess.Color) -> None:
    hook = getattr(player, "new_game", None)
    if callable(hook):
        hook(color)


def arbitra(board: chess.Board) -> Optional[chess.Outcome]:
    """Fim de jogo com os empates que já aconteceram: terceira repetição e 50 lances completos.

    ``board.outcome(claim_draw=True)`` não serve: ele também encerra quando *existe* um lance
    que completaria a repetição, mesmo que quem está ganhando não vá jogá-lo.
    """
    outcome = board.outcome(claim_draw=False)
    if outcome is None and board.is_repetition(3):
        return chess.Outcome(chess.Termination.THREEFOLD_REPETITION, None)
    if outcome is None and board.is_fifty_moves():
        return chess.Outcome(chess.Termination.FIFTY_MOVES, None)
    return outcome


def play_game(
    white: MovePlayer,
    black: MovePlayer,
    max_plies: int = DEFAULT_MAX_PLIES,
    start_fen: Optional[str] = None,
    headers: Optional[dict[str, str]] = None,
) -> MatchResult:
    """Joga uma partida completa e devolve o resultado.

    Lance ilegal (ou exceção do jogador) conta como derrota de quem errou, para
    que um bug no jogador nunca infle o rating.
    """
    board = chess.Board(start_fen) if start_fen else chess.Board()
    _notify_new_game(white, chess.WHITE)
    _notify_new_game(black, chess.BLACK)
    checks = {chess.WHITE: 0, chess.BLACK: 0}
    result: Optional[str] = None
    termination = ""
    comments: list[str] = []

    while True:
        outcome = arbitra(board)
        if outcome is not None:
            result = outcome.result()
            termination = outcome.termination.name.lower()
            break
        if board.ply() >= max_plies:
            result, termination = "1/2-1/2", "max_plies"
            break

        mover = board.turn
        player = white if mover == chess.WHITE else black
        legal = [m.uci() for m in board.legal_moves]
        try:
            uci = player.choose_move(board.fen(), legal)
            move = chess.Move.from_uci(uci)
            if move not in board.legal_moves:
                raise ValueError(f"lance ilegal {uci}")
        except Exception:  # noqa: BLE001 - qualquer falha do jogador = derrota
            result = "0-1" if mover == chess.WHITE else "1-0"
            termination = "illegal_move"
            break
        board.push(move)
        comments.append(analysis_comment(getattr(player, "last_analysis", None), mover))
        if board.is_check():
            checks[mover] += 1

    game = chess.pgn.Game.from_board(board)
    node = game
    for comment in comments:
        node = node.variations[0]
        if comment:
            _set_comment(node, comment)
    for key, value in (headers or {}).items():
        game.headers[key] = value
    game.headers["Result"] = result
    game.headers["Termination"] = termination
    buf = io.StringIO()
    print(game, file=buf, end="\n")

    return MatchResult(
        result=result,
        termination=termination,
        plies=board.ply(),
        moves=[m.uci() for m in board.move_stack],
        checks_by_white=checks[chess.WHITE],
        checks_by_black=checks[chess.BLACK],
        pgn=buf.getvalue(),
    )
