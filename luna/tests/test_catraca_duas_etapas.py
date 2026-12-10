"""Catraca em duas etapas, busca por jogador e adjudicação (protocolo de 2026-12-02)."""

import json
import random
from dataclasses import asdict

import pytest

from luna import promotion
from luna.genome import Genome
from luna.match import _adjudicate
from luna.promotion import (
    PROTOCOL,
    STAGE1,
    STAGE2,
    PromotionConfig,
    parse_search,
    ratchet_configs,
    run_promotion_match,
    run_ratchet,
)


class _State:
    def __init__(self, pieces, non_pawn=(True, True)):
        self._pieces = pieces
        self._np = {True: non_pawn[0], False: non_pawn[1]}

    def pieces(self):
        return [(i, p, w) for i, (p, w) in enumerate(self._pieces)]

    def has_non_pawn_material(self, white):
        return self._np[white]


def test_adjudication_by_material_at_the_ply_limit():
    kings = [("K", True), ("K", False)]
    up_a_knight = _State(kings + [("N", True), ("P", False)])  # +2: empate
    up_a_rook = _State(kings + [("R", True)])  # +5 com peça: brancas
    black_rook = _State(kings + [("R", False), ("P", True)])  # -4: pretas
    only_pawns = _State(kings + [("P", True)] * 4, non_pawn=(False, False))
    assert _adjudicate(up_a_rook, None) == (None, "max_plies")
    assert _adjudicate(up_a_knight, 3) == (None, "max_plies")
    assert _adjudicate(up_a_rook, 3) == ("white", "adjudication_material")
    assert _adjudicate(black_rook, 3) == ("black", "adjudication_material")
    assert _adjudicate(only_pawns, 3) == (None, "max_plies")


def test_parse_search_presets_and_overrides():
    from luna.evolution import TRAINING_SEARCH_V5

    assert parse_search("treino") == asdict(TRAINING_SEARCH_V5)
    assert parse_search("treino")["null_move"] is True
    assert parse_search("oficial,null_move=false")["null_move"] is False
    fast = parse_search("tempo:3")
    assert fast["time_limit"] == 3.0 and fast["budget"]["extended_time"] == 6.0
    with pytest.raises(ValueError):
        parse_search("oficial,nao_existe=1")


def test_each_player_keeps_its_own_search_in_both_colors():
    cfg = PromotionConfig(
        search=parse_search("oficial,null_move=false"),
        candidate_search=parse_search("oficial"),
    )
    cand_white, off_white = cfg.pair_configs()
    assert cand_white.search.null_move and not cand_white.black_search.null_move
    assert not off_white.search.null_move and off_white.black_search.null_move
    same = PromotionConfig().pair_configs()
    assert same[0] is same[1] and same[0].black_search is None
    assert same[0].adjudicate_material == promotion.ADJUDICATE_MATERIAL


def test_result_records_protocol_book_and_searches(monkeypatch, tmp_path):
    def fake(args):
        _, _, configs, opening, seed = args
        assert opening[:2] == ("e2e4", "c7c6")  # livro Caro-Kann por padrão
        assert isinstance(configs, tuple)
        return 1.0, 0.5, {"seed": seed}, {"seed": seed}

    monkeypatch.setattr(promotion, "_pair_task", fake)
    a = Genome(dict(Genome.reference().genes), id="cand")
    b = Genome(dict(Genome.reference().genes), id="ofic")
    cfg = PromotionConfig(max_games=64, sequential=False, out_dir=str(tmp_path))
    r = run_promotion_match(a, b, cfg, workers=1, log=lambda _: None)
    assert r.config["protocol"] == PROTOCOL == "2026-12-10"
    assert r.config["book"] == "caro-kann" and len(r.config["livro_hash"]) == 12
    assert r.config["busca_oficial"]["null_move"] is True
    rows = [json.loads(x) for x in (tmp_path / "pares.jsonl").read_text().splitlines()]
    assert all("t" in row for row in rows)


def test_ratchet_configs_follow_the_protocol(tmp_path):
    s1, s2 = ratchet_configs(parse_search("treino"), seed="x", out_dir=str(tmp_path))
    assert (s1.elo0, s1.elo1, s1.max_games, s1.confirm) == tuple(STAGE1.values())
    assert (s2.elo0, s2.elo1, s2.max_games, s2.confirm) == tuple(STAGE2.values())
    assert s1.search["node_limit"] and s2.search is None  # etapa 2 na busca oficial
    assert s1.seed != s2.seed and s2.offset > 0


@pytest.mark.parametrize("edge, promoted", [(0.75, True), (0.25, False)])
def test_run_ratchet_promotes_only_after_both_stages(monkeypatch, tmp_path, edge, promoted):
    def fake(args):
        _, _, _, _, seed = args
        rng = random.Random(seed)
        return (
            float(rng.random() < edge),
            float(rng.random() < edge),
            {"seed": seed},
            {"seed": seed},
        )

    monkeypatch.setattr(promotion, "_pair_task", fake)
    a = Genome(dict(Genome.reference().genes), id="cand")
    b = Genome(dict(Genome.reference().genes), id="ofic")
    out = run_ratchet(
        a, b, parse_search("treino"), workers=1, log=lambda _: None, out_dir=str(tmp_path)
    )
    assert out["promoted"] is promoted
    assert (out["etapa2"] is not None) is promoted
    saved = json.loads((tmp_path / "resultado-catraca.json").read_text())
    assert saved["protocol"] == PROTOCOL and saved["promoted"] is promoted


def test_pairs_are_saved_one_by_one_and_resume_mid_batch(monkeypatch, tmp_path):
    """Um processo morto no meio de um lote não perde os pares que já terminaram."""
    calls = []

    def dies_on_third(args):
        calls.append(args)
        if len(calls) == 3:
            raise KeyboardInterrupt  # o processo morre no meio do lote
        return 1.0, 0.5, {}, {}

    monkeypatch.setattr(promotion, "_pair_task", dies_on_third)
    a = Genome(dict(Genome.reference().genes), id="cand")
    b = Genome(dict(Genome.reference().genes), id="ofic")
    cfg = PromotionConfig(max_games=40, sequential=False, out_dir=str(tmp_path))
    with pytest.raises(KeyboardInterrupt):
        run_promotion_match(a, b, cfg, workers=1, log=lambda _: None)
    rows = [json.loads(x) for x in (tmp_path / "pares.jsonl").read_text().splitlines()]
    assert [r["i"] for r in rows] == [0, 1]

    seen = []

    def ok(args):
        seen.append(args[4])
        return 1.0, 0.5, {}, {}

    monkeypatch.setattr(promotion, "_pair_task", ok)
    r = run_promotion_match(a, b, cfg, workers=1, log=lambda _: None)
    rows = [json.loads(x) for x in (tmp_path / "pares.jsonl").read_text().splitlines()]
    assert [r["i"] for r in rows] == list(range(20))
    assert len(seen) == 18 and r.games == 40


def test_resume_drops_a_truncated_last_pair(monkeypatch, tmp_path):
    """Um processo morto no meio da escrita deixa a última linha cortada: a retomada a
    descarta e joga aquele par de novo (revisão de 2026-12-10)."""
    calls = []

    def ok(args):
        calls.append(args)
        return 1.0, 0.5, {}, {}

    monkeypatch.setattr(promotion, "_pair_task", ok)
    a = Genome(dict(Genome.reference().genes), id="cand")
    b = Genome(dict(Genome.reference().genes), id="ofic")
    path = tmp_path / "pares.jsonl"
    path.write_text(
        '{"i": 0, "s1": 1.0, "s2": 0.5, "g1": {}, "g2": {}}\n{"i": 1, "s1": 1.0, "s2"',
        encoding="utf-8",
    )
    cfg = PromotionConfig(max_games=40, sequential=False, out_dir=str(tmp_path))
    r = run_promotion_match(a, b, cfg, workers=1, log=lambda _: None)
    rows = [json.loads(x) for x in path.read_text().splitlines()]
    assert [x["i"] for x in rows] == list(range(20))
    assert len(calls) == 19 and r.games == 40
