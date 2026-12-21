"""Regime ``nos:N`` (S2.6/S4.6 da revisão de 2026-12-21): busca oficial sem relógio, com
N nós por lance, sem teto de profundidade e usando o orçamento inteiro."""

from luna.adapters import new_game
from luna.promotion import OFFICIAL_EXTRA_DEPTH, OFFICIAL_SEARCH_FLAGS, parse_search
from luna.search import SearchConfig, Searcher
from luna.versions import load_version

FEN = "r1bq1rk1/pp2bppp/2n1pn2/3p4/2PP4/2N1PN2/PP1B1PPP/R2QKB1R w KQ - 0 9"


def test_parse_nos():
    cfg = SearchConfig.from_dict(parse_search("nos:5000"))
    assert cfg.node_limit == 5000 and cfg.time_limit is None and cfg.budget is None
    assert cfg.extra_depth == OFFICIAL_EXTRA_DEPTH
    assert cfg.node_start_fraction == 1.0
    assert all(getattr(cfg, k) == v for k, v in OFFICIAL_SEARCH_FLAGS.items())


def test_fracao_1_usa_mais_do_orcamento_e_respeita_o_limite():
    genome = load_version("luna-v7").genome
    used = {}
    for frac in (None, 1.0):
        cfg = SearchConfig.from_dict(parse_search("nos:6000"))
        cfg.node_start_fraction = frac
        searcher = Searcher(genome, cfg)
        state = new_game("chess_engine", FEN)
        assert searcher.choose_move(state) in state.legal_moves()
        assert state.fen() == FEN
        used[frac] = searcher.nodes
    assert used[1.0] > used[None]
    assert used[1.0] <= 6000 + 1
