"""Invariantes da busca oficial e testes da quiescência em xeque (S4.2, S4.3 e S4.10 da
revisão de 2026-12-21).

- Simetria de cores: a avaliação da posição espelhada é a mesma.
- Limites da SEE: vítima − agressor <= SEE <= vítima.
- PVS não muda o valor minimax.
- A busca devolve o estado intacto, com e sem tabelas mantidas.
- Assinatura da busca oficial: lance, escore e nós de 8 posições do banco de bancada. Se
  este teste falhar, a árvore mudou: a mudança é funcional e precisa de teste em partidas.
  Uma otimização "de árvore idêntica" não pode mexer nele.
- Quiescência em xeque (``xfail``): hoje ela avalia a posição parada mesmo com o lado a
  jogar em xeque. Quando a correção entrar, os testes passam e o ``strict`` obriga a tirar
  a marca.
"""

import json
import random
import sys
from pathlib import Path

import pytest

chess = pytest.importorskip("chess")

from luna.adapters import new_game  # noqa: E402
from luna.adapters.chess_engine import SEE_VALUE, ChessEngineGame  # noqa: E402
from luna.evaluation import MATE_SCORE, evaluate  # noqa: E402
from luna.promotion import official_search  # noqa: E402
from luna.search import SearchConfig, Searcher  # noqa: E402
from luna.versions import load_version  # noqa: E402

_TOOLS = Path(__file__).resolve().parents[2] / "tools"
GENOME = load_version("luna-v8").genome
_SEE_INDEX = {"P": 1, "N": 2, "B": 3, "R": 4, "Q": 5}


def _random_fens(n: int, seed: int) -> list[str]:
    rng = random.Random(seed)
    fens: list[str] = []
    while len(fens) < n:
        board = chess.Board()
        for _ in range(rng.randint(4, 100)):
            moves = list(board.legal_moves)
            if not moves or board.is_game_over():
                break
            board.push(rng.choice(moves))
        if not board.is_game_over():
            fens.append(board.fen())
    return fens


FENS = _random_fens(60, 2026)


def test_avaliacao_simetrica_entre_cores():
    for fen in FENS:
        mirrored = chess.Board(fen).mirror().fen()
        a = evaluate(new_game("chess_engine", fen), GENOME)
        b = evaluate(new_game("chess_engine", mirrored), GENOME)
        assert a == pytest.approx(b, abs=1e-6), fen


def test_see_dentro_dos_limites():
    checked = 0
    for fen in FENS:
        state = ChessEngineGame(fen)
        for move in state.legal_captures():
            if state.is_promotion(move):
                continue
            attacker = state.moving_piece(move)
            if attacker == "K":
                continue
            victim = SEE_VALUE[_SEE_INDEX[state.captured_piece(move)]]
            value = state.see(move)
            assert victim - SEE_VALUE[_SEE_INDEX[attacker]] <= value <= victim, (fen, move)
            checked += 1
    assert checked > 100


def test_pvs_nao_muda_o_valor_minimax():
    for fen in FENS[:12]:
        scores = []
        for pvs in (False, True):
            searcher = Searcher(GENOME, SearchConfig(depth=3, null_move=False, pvs=pvs))
            state = new_game("chess_engine", fen)
            searcher.choose_move(state)
            scores.append(searcher.last_score)
        assert scores[0] == scores[1], fen


def test_order_see_nao_muda_o_valor_minimax():
    """Só a ordem muda: sem LMR, o valor na profundidade fixa é o mesmo."""
    for fen in FENS[:12]:
        scores = []
        for order_see in (False, True):
            config = SearchConfig(depth=3, null_move=False, order_see=order_see)
            searcher = Searcher(GENOME, config)
            state = new_game("chess_engine", fen)
            searcher.choose_move(state)
            scores.append(searcher.last_score)
        assert scores[0] == scores[1], fen


def test_order_see_sem_see_no_backend_da_erro():
    searcher = Searcher(GENOME, SearchConfig(depth=2, order_see=True))
    state = new_game("python-chess", FENS[0])
    with pytest.raises(RuntimeError, match="see"):
        searcher.choose_move(state)


@pytest.mark.parametrize("keep_tables", [False, True])
def test_busca_oficial_devolve_o_estado_intacto(keep_tables):
    flags = dict(null_move=True, lmr=True, pvs=True, qs_see=True, keep_tables=keep_tables)
    flags.update(qs_evasions=True, qs_checks=True, order_see=True)
    searcher = Searcher(GENOME, SearchConfig(depth=3, **flags))
    for fen in FENS[:10]:
        state = new_game("chess_engine", fen)
        move = searcher.choose_move(state)
        assert state.fen() == fen
        assert move in state.legal_moves()


def test_qs_see_sem_see_no_backend_da_erro():
    searcher = Searcher(GENOME, SearchConfig(depth=2, qs_see=True))
    state = new_game("python-chess", FENS[0])
    with pytest.raises(RuntimeError, match="see"):
        searcher.choose_move(state)


#: Assinatura da busca oficial, profundidade 3, nas 8 primeiras posições da bancada
#: (``python tools/bench_busca.py --oficial 3`` usa as 40). Atualize só junto com uma
#: mudança funcional da busca ou da avaliação aprovada em partidas.
ASSINATURA_OFICIAL_D3 = {"luna-v7": "f4a4a50a1f9fcccd", "luna-v8": "b1386b216d36c181"}


@pytest.mark.parametrize("nome", ["luna-v7", "luna-v8"])
def test_assinatura_da_busca_oficial(nome, monkeypatch):
    sys.path.insert(0, str(_TOOLS))
    try:
        import bench_busca
    finally:
        sys.path.remove(str(_TOOLS))
    fens = json.loads(bench_busca.POSICOES.read_text(encoding="utf-8"))["fens"][:8]
    flags = load_version(nome).official_flags()
    busca = official_search(depth=3, time_limit=None, flags=flags)
    monkeypatch.setattr(bench_busca, "busca", lambda oficial: busca)
    _, res = bench_busca.rodada(GENOME, fens, oficial=3)
    assert bench_busca.assinatura(res) == ASSINATURA_OFICIAL_D3[nome]


# Quiescência em xeque -------------------------------------------------------------------

#: Mate do louco: as brancas, a jogar, levaram mate.
MATE = "rnb1kbnr/pppp1ppp/8/4p3/6Pq/5P2/PPPPP2P/RNBQKBNR w KQkq - 1 3"
#: Garfo de cavalo: rei branco em xeque e dama em a1 atacada. Parada, a posição vale uma dama
#: contra um cavalo para as brancas; depois da fuga do rei, o cavalo leva a dama.
GARFO = "6k1/8/8/8/8/8/2n4P/Q3K3 w - - 0 1"


def _qs(fen: str) -> float:
    searcher = Searcher(GENOME, SearchConfig(depth=1, qs_see=True))
    state = new_game("chess_engine", fen)
    return searcher._quiescence(state, -float("inf"), float("inf"), 0, 8)


@pytest.mark.xfail(strict=True, reason="quiescência não trata xeque (S2.1, S4.10)")
def test_quiescencia_ve_o_mate_em_xeque():
    assert _qs(MATE) <= -MATE_SCORE / 2


@pytest.mark.xfail(strict=True, reason="quiescência não trata xeque (S2.1, S4.10)")
def test_quiescencia_ve_o_garfo_em_xeque():
    assert _qs(GARFO) < 0


def _qs_com(fen: str, **flags) -> float:
    searcher = Searcher(GENOME, SearchConfig(depth=1, qs_see=True, **flags))
    state = new_game("chess_engine", fen)
    score = searcher._quiescence(state, -float("inf"), float("inf"), 0, 8)
    assert state.fen() == fen
    return score


def test_qs_evasions_ve_o_mate_e_o_garfo_em_xeque():
    assert _qs_com(MATE, qs_evasions=True) <= -MATE_SCORE / 2
    assert _qs_com(GARFO, qs_evasions=True) < 0


#: As brancas dão mate com um xeque quieto: 1.Ra8# (mate do corredor).
XEQUE_QUIETO = "6k1/5ppp/8/8/8/8/8/R5K1 w - - 0 1"


def test_qs_checks_acha_o_mate_com_xeque_quieto():
    sem = _qs_com(XEQUE_QUIETO, qs_evasions=True)
    com = _qs_com(XEQUE_QUIETO, qs_evasions=True, qs_checks=True)
    assert com >= MATE_SCORE / 2 > sem


def test_time_parity_joga_um_lance_legal_no_orcamento_de_tempo():
    from luna.promotion import official_search

    config = official_search(time_limit=0.6)
    config.time_parity = True
    assert SearchConfig.from_dict({"time_parity": True}).time_parity
    searcher = Searcher(GENOME, config)
    state = new_game("chess_engine", FENS[0])
    move = searcher.choose_move(state)
    assert move in state.legal_moves()
    assert state.fen() == FENS[0]


def test_tabela_fixa_guarda_le_e_substitui():
    from luna.search import FixedTT

    tt = FixedTT(bits=4)
    tt.store(5, 3, 1.0, 0, "a")
    assert tt.get(5) == (3, 1.0, 0, "a")
    tt.store(5, 2, 9.0, 0, "b")  # mais rasa na mesma busca: mantém a funda
    assert tt.get(5) == (3, 1.0, 0, "a")
    tt.store(5 + 16, 1, 2.0, 0, None)  # mesmo índice, outra chave: vai para a 2ª vaga
    assert tt.get(5) == (3, 1.0, 0, "a") and tt.get(21) == (1, 2.0, 0, None)
    tt.new_search()  # keep_tables: as entradas continuam valendo
    assert tt.get(5) == (3, 1.0, 0, "a")
    tt.store(5, 1, 4.0, 0, None)  # busca nova: substitui e herda o lance
    assert tt.get(5) == (1, 4.0, 0, "a")
    tt.clear()
    assert tt.get(5) is None and tt.get(21) is None


def test_tabela_fixa_na_busca_oficial():
    flags = dict(null_move=True, lmr=True, pvs=True, qs_see=True, keep_tables=True)
    searcher = Searcher(GENOME, SearchConfig(depth=3, tt_fixed=True, **flags))
    for fen in FENS[:10]:
        state = new_game("chess_engine", fen)
        move = searcher.choose_move(state)
        assert state.fen() == fen
        assert move in state.legal_moves()
