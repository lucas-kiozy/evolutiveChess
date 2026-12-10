"""Lances aleatórios de abertura só entre lances bons (decisão G da revisão de 2026-12-10)."""

import json
import random

from luna.adapters import new_game
from luna.genome import Genome
from luna.match import MatchConfig, play_game, random_candidates
from luna.promotion import RANDOM_MARGIN_CP, PromotionConfig
from luna.search import SearchConfig
from luna.spsa import SPSAConfig, _saved_spsa


def _after(ucis):
    s = new_game("chess_engine")
    for u in ucis:
        s.push(s.parse_uci(u))
    return s


def test_without_margin_all_legal_moves_are_candidates():
    s = new_game("chess_engine")
    assert len(random_candidates(s, None)) == 20


def test_margin_excludes_hanging_a_piece():
    # 1.e4 e5 2.Nf3 Nc6 3.Bc4: Qh4?? ou Nd4 com o cavalo pendurado não podem ser sorteados
    s = _after(["e2e4", "e7e5", "g1f3", "b8c6", "f1c4"])
    cands = {s.uci(m) for m in random_candidates(s, 50)}
    assert cands and "d8g5" not in cands and "c6b4" not in cands
    assert len(cands) < len(s.legal_moves())


def test_capturing_back_is_always_a_candidate():
    # depois de 1.e4 d5 2.exd5, retomar com a dama recupera o peão
    s = _after(["e2e4", "d7d5", "e4d5"])
    assert "d8d5" in {s.uci(m) for m in random_candidates(s, 50)}


def test_filter_does_not_use_the_game_rng_so_pairs_match():
    cfg = MatchConfig(
        search=SearchConfig(depth=1, noise=0.0),
        random_opening_plies=2,
        random_margin_cp=50.0,
        max_plies=6,
    )
    a, b = Genome.reference("a"), Genome.reference("b")
    g1 = play_game(a, b, cfg, seed=7, opening=["e2e4", "c7c6"])
    g2 = play_game(b, a, cfg, seed=7, opening=["e2e4", "c7c6"])
    assert g1.moves[:4] == g2.moves[:4]
    assert random.Random(7).random() == random.Random(7).random()


def test_catraca_and_spsa_use_the_margin_and_old_spsa_records_do_not():
    assert PromotionConfig().match_config().random_margin_cp == RANDOM_MARGIN_CP == 50.0
    assert SPSAConfig().pair_configs()[0].random_margin_cp == 50.0
    old = json.loads(json.dumps({"base": "luna-v5"}))
    assert SPSAConfig(**_saved_spsa(old)).random_margin_cp is None
