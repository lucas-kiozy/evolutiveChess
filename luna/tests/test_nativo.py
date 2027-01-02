"""O núcleo em C (``luna/nativo``) joga exatamente como a busca do Python (2026-12-30)."""

import ctypes
import os
import random
import warnings
from dataclasses import replace

import pytest

from chess_engine import Board, perft
from luna import nativo
from luna.adapters import new_game
from luna.avaliacao_ampla import TABELAS
from luna.evaluation import evaluate
from luna.promotion import official_search, parse_search
from luna.search import SearchConfig, Searcher, TimeBudget
from luna.versions import load_version

GENOME = load_version("luna-v9").genome
POSICOES = [
    "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
    "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1",  # roques
    "8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1",  # en passant com o rei na linha
    "r2q1rk1/pP1p2pp/Q4n2/bbp1p3/Np6/1B3NBn/pPPP1PPP/R3K2R b KQ - 0 1",  # promoções
    "r4b1r/p1q5/2p5/1p1kp3/8/2P5/PP4Q1/1K3R2 b - - 14 36",  # rei exposto
    "8/8/8/4k3/8/8/1R6/4K3 w - - 0 1",  # final com "mop-up"
    "7k/5Q2/8/8/8/8/8/6K1 b - - 0 1",  # em volta de afogamento
    "4r1k1/5ppp/8/8/8/8/5PPP/4R1K1 w - - 98 70",  # perto dos 50 lances
]
TODAS = {"null_move": True, "futility": True, "stable_drop": True}


def busca(nativo_, **kw):
    flags = {**TODAS, **kw.pop("flags", {})}
    cfg = official_search(time_limit=None, flags=flags)
    for k, v in {"extra_depth": 20, "node_start_fraction": 1.0, "node_limit": 1500, **kw}.items():
        setattr(cfg, k, v)
    cfg.native = nativo_
    return Searcher(GENOME, cfg, random.Random(7))


@pytest.fixture(scope="module", autouse=True)
def nucleo_disponivel():
    if nativo.carrega() is None:
        if os.environ.get("CI"):
            pytest.fail(f"o CI tem que compilar o núcleo em C: {nativo.motivo}")
        pytest.skip(nativo.motivo)


@pytest.fixture(scope="module")
def em_c():
    return nativo.Nucleo(GENOME, 8, 10.0, True)


def test_chaves_zobrist_em_dia():
    assert (nativo.PASTA / "zobrist.h").read_text(encoding="utf-8") == nativo.gera_zobrist()


@pytest.mark.parametrize("fen", POSICOES)
def test_mesmos_lances_na_mesma_ordem(em_c, fen):
    board = Board(fen)
    em_c.posicao(board)
    mv = (ctypes.c_int * 256)()
    n = em_c.lib.motor_gera(em_c.m, mv, 0)
    assert list(mv[:n]) == list(board.legal_moves())
    n = em_c.lib.motor_gera(em_c.m, mv, 1)
    assert list(mv[:n]) == list(board.legal_captures())
    assert em_c.lib.motor_perft(em_c.m, 3) == perft(board, 3)


def test_partida_ao_acaso_tem_a_mesma_chave_e_a_mesma_nota(em_c):
    rng = random.Random(3)
    for fen in POSICOES[:4]:
        state = new_game("chess_engine", fen)
        em_c.posicao(state._board)
        feitos = 0
        for _ in range(120):
            moves = state.legal_moves()
            if not moves:
                break
            move = rng.choice(moves)
            state.push(move)
            em_c.lib.motor_joga(em_c.m, move)
            feitos += 1
            assert em_c.lib.motor_chave(em_c.m) == state.key()
            assert em_c.lib.motor_nota(em_c.m) == evaluate(state, GENOME)
        for _ in range(feitos):
            state.pop()
            em_c.lib.motor_volta(em_c.m)
            assert em_c.lib.motor_chave(em_c.m) == state.key()


@pytest.mark.parametrize(
    "flags",
    [
        {},
        {"futility": False, "rescue": False},
        {"lmr_log": True},
        {"late_prune": True},
        {"lmr_log": True, "late_prune": True},
    ],
    ids=lambda f: ",".join(f) or "oficial",
)
def test_mesmo_lance_nota_e_nos(flags):
    py, c = busca(False, flags=flags), busca(True, flags=flags)
    for fen in POSICOES:
        for s in (py, c):
            s.new_game()
        state = new_game("chess_engine", fen)
        assert py.choose_move(state) == c.choose_move(state), fen
        assert (py.last_score, py.nodes) == (c.last_score, c.nodes), fen
        assert state.fen() == new_game("chess_engine", fen).fen()


def test_mesma_busca_mais_funda_com_as_podas_novas():
    """Com mais nós, as reduções passam de 2 meios-lances (``lmr_log``)."""
    flags = {"lmr_log": True, "late_prune": True}
    py, c = (busca(n, flags=flags, node_limit=12000) for n in (False, True))
    for fen in POSICOES[:2]:
        state = new_game("chess_engine", fen)
        assert py.choose_move(state) == c.choose_move(state), fen
        assert (py.last_score, py.nodes) == (c.last_score, c.nodes), fen


def test_correcoes_por_casa_valem_no_c():
    rng = random.Random(5)
    casas = {n: [round(rng.uniform(-40, 40), 1) for _ in range(64)] for n in TABELAS}
    genome = replace(GENOME, ampla={**GENOME.ampla, **casas}, pesos_ampla=None)
    nucleo = nativo.Nucleo(genome, 8, 10.0, True)
    for fen in POSICOES:
        state = new_game("chess_engine", fen)
        nucleo.posicao(state._board)
        assert nucleo.lib.motor_nota(nucleo.m) == evaluate(state, genome), fen


def test_mesma_partida_com_tabelas_guardadas_ruido_e_repeticao():
    """Os dois jogam a mesma partida inteira: tabela e history entre lances, sorteio do
    ruído e posições repetidas (as torres vão e voltam sem captura)."""
    fen = "4r1k1/5ppp/8/8/8/8/5PPP/4R1K1 w - - 0 1"
    py, c = (busca(n, noise=8.0, node_limit=800) for n in (False, True))
    state = new_game("chess_engine", fen)
    for _ in range(24):
        if not state.legal_moves():
            break
        lance = py.choose_move(state)
        assert lance == c.choose_move(state)
        assert (py.last_score, py.nodes) == (c.last_score, c.nodes)
        state.push(lance)


def test_tempo_por_lance_e_extensao_valem_no_c():
    cfg = official_search(flags=TODAS)
    cfg.native = True
    cfg.budget = TimeBudget(move_time=0.5, extended_time=1.0)
    s = Searcher(GENOME, cfg, random.Random(0))
    state = new_game("chess_engine", POSICOES[1])
    assert s.choose_move(state) in state.legal_moves()
    assert 0 < s.last_info["seconds"] < 1.5
    s._deadline, s._extend_to, s._unstable = 0.0, 1e12, True  # prazo já passou
    s.nodes = 0
    s._busca_lance(state, state.legal_moves()[0], 9, -1e9, 1e9)
    assert s.nodes > 4096 and s._deadline == 1e12 and s._extend_to is None


def test_sem_compilador_segue_no_python(monkeypatch):
    monkeypatch.setattr(nativo, "carrega", lambda: None)
    with pytest.warns(UserWarning, match="busca em C indisponível"):
        s = busca(True)
    state = new_game("chess_engine", POSICOES[1])
    assert s.choose_move(state) == busca(False).choose_move(state)


def test_confronto_sem_compilador_e_erro(monkeypatch):
    """Num confronto a troca pelo Python não pode passar em silêncio: mudaria a força."""
    assert parse_search("oficial,native=true")["native"] is True
    monkeypatch.setattr(nativo, "carrega", lambda: None)
    with pytest.raises(RuntimeError, match="busca em C"):
        parse_search("oficial,native=true")


def test_o_que_o_c_nao_faz_fica_no_python():
    assert Searcher(GENOME, SearchConfig(native=True))._nucleo is None  # sem lance nulo, LMR...
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        assert busca(True)._nucleo is not None
        antiga = Searcher(load_version("luna-v8").genome, busca(True).config)
    assert antiga._nucleo is None  # avaliação de antes da ampla
