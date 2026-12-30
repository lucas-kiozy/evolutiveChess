"""Poda por futilidade e parada antecipada que olha a queda da nota (2026-12-30)."""

import random

import pytest

from luna.adapters import new_game
from luna.promotion import official_search
from luna.search import MATE_SCORE, STABLE_DROP, SearchConfig, Searcher, TimeBudget
from luna.versions import load_version

GENOME = load_version("luna-v9").genome
#: Partida do Lucas com o rei exposto: 36...e4 perde para 37.Td1+.
E4 = "r4b1r/p1q5/2p5/1p1kp3/8/2P5/PP4Q1/1K3R2 b - - 14 36"


def busca(fen, depth, **flags):
    cfg = official_search(depth=depth, time_limit=None, flags=flags)
    s = Searcher(GENOME, cfg, random.Random(0))
    state = new_game("chess_engine", fen)
    return state.uci(s.choose_move(state)), s


def test_opcoes_vao_e_voltam_na_configuracao():
    cfg = SearchConfig.from_dict({"futility": True, "stable_drop": True})
    assert cfg.futility and cfg.stable_drop
    assert not SearchConfig().futility and not SearchConfig().stable_drop


def test_futilidade_examina_menos_posicoes():
    _, sem = busca(E4, 6, futility=False)
    _, com = busca(E4, 6, futility=True)
    assert com.nodes < 0.8 * sem.nodes


@pytest.mark.parametrize(
    "fen, lance",
    [
        ("6k1/5ppp/8/8/8/8/8/R5K1 w - - 0 1", "a1a8"),  # mate do corredor
        ("7k/8/5K2/8/8/8/8/6Q1 w - - 0 1", "g1g7"),  # mate em 1 com lance quieto
    ],
)
def test_futilidade_nao_esconde_o_mate(fen, lance):
    uci, s = busca(fen, 4, futility=True)
    assert uci == lance and s.last_score > MATE_SCORE - 1000


def test_futilidade_ve_o_afogamento():
    """Dama a mais, mas Dg6 afoga: a nota do lance não pode ser a da dama."""
    uci, s = busca("7k/8/8/6Q1/8/8/8/K7 w - - 0 1", 3, futility=True)
    assert uci != "g5g6" and s.last_score > 500


def feito(notas, lance="e4"):
    return [(d + 1, lance, float(n), 0.1) for d, n in enumerate(notas)]


def test_nota_que_despencou_nao_e_lance_estavel():
    notas = [700, 698, 468, 468, 415, 415]
    for liga, estavel in ((False, True), (True, False)):
        s = Searcher(GENOME, SearchConfig(budget=TimeBudget(), stable_drop=liga))
        s._unstable = False
        assert s._stable(feito(notas)) is estavel
        assert s._stable(feito([700, 698, 690, 688, 700 - STABLE_DROP + 1]))
