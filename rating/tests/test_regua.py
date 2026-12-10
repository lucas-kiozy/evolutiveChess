"""Régua de rating contra a Leela de 4 e 16 nós: estimativa conjunta e pareamento."""

import math

import pytest

from rating.regua import fit, observations, pair_scores


def test_fit_recovers_a_player_against_fixed_opponents():
    # 75% contra um adversário fixo de 2000 equivale a +191 Elo.
    obs = [("x", None, 2000.0, 1.0)] * 300 + [("x", None, 2000.0, 0.0)] * 100
    elo, err = fit(obs)["x"]
    assert elo == pytest.approx(2000 + 400 * math.log10(3), abs=3)
    assert 10 < err < 40


def test_anchor_uncertainty_enters_the_luna_error():
    cal = [("leela:4", None, 2200.0, s) for s in (1.0, 0.0) * 20]
    luna = [("luna", "leela:4", 0.0, s) for s in (1.0, 0.0, 0.5) * 20]
    few = fit(cal + luna)
    many = fit(cal * 10 + luna)
    assert few["luna"][0] == pytest.approx(2200, abs=5)
    assert few["luna"][1] > many["luna"][1]  # calibração maior, erro menor


def test_observations_and_pairs():
    rows = [
        {"a": "leela:16", "b": "sf:2300", "sf_elo": 2300, "score_a": 0.5},
        {"a": "luna", "b": "leela:16", "pair": 0, "score_a": 1.0},
        {"a": "luna", "b": "leela:16", "pair": 0, "score_a": 0.0},
        {"a": "luna", "b": "leela:4", "pair": 0, "score_a": 0.5},
    ]
    assert observations(rows)[0] == ("leela:16", None, 2300.0, 0.5)
    assert observations(rows)[1] == ("luna", "leela:16", 0.0, 1.0)
    assert pair_scores(rows) == {"leela:16": [0.5]}  # o par de 4 nós está incompleto


# ------------------------------------------------- erro agrupado e livro (2026-12-02)


def test_clustered_error_grows_when_games_are_copies():
    from rating.regua import fit_clustered

    cal = [("leela:4", None, 2200.0, s) for s in (1.0, 0.0) * 50]
    base = [("luna", "leela:4", 0.0, s) for s in (1.0, 0.0, 1.0, 0.5)]
    # 10 aberturas, cada uma repetida 8 vezes com o mesmo resultado (jogador determinístico).
    luna = [o for o in base * 10 for _ in range(8)]
    obs = cal + luna
    distinct = list(range(len(cal))) + list(range(1000, 1000 + len(luna)))
    copies = list(range(len(cal))) + [1000 + i // 8 for i in range(len(luna))]
    model = fit_clustered(obs, distinct)["luna"][1]
    grouped = fit_clustered(obs, copies)["luna"][1]
    assert grouped > 1.4 * model


def test_measure_uses_each_line_once_and_refuses_mixing_books(tmp_path, monkeypatch):
    import json

    import rating.regua as regua

    jobs = []

    def fake_run(next_job, path, workers, stop=lambda rows: False):
        while (job := next_job([], {j["key"] for j in jobs})) is not None:
            jobs.append(job)

    monkeypatch.setattr(regua, "_run", fake_run)
    regua.measure(tmp_path, "x", "f:f", pairs=40, workers=1, target=None, levels=(4,))
    assert sorted({j["opening"] for j in jobs}) == list(range(40))
    assert {j["livro"] for j in jobs} == {"caro-kann"}

    (tmp_path / "luna-y.jsonl").write_text(json.dumps({"key": "4-0-0", "livro": "misto"}) + "\n")
    with pytest.raises(ValueError):
        regua.measure(tmp_path, "y", "f:f", pairs=1, workers=1, target=None, levels=(4,))


def test_load_drops_a_truncated_last_line(tmp_path):
    """A medição retoma mesmo se o processo morreu no meio da escrita de uma partida."""
    from rating.regua import load

    p = tmp_path / "luna-x.jsonl"
    p.write_text('{"a": 1}\n{"a": 2}\n{"a": ', encoding="utf-8")
    assert load(p) == [{"a": 1}, {"a": 2}]
    assert p.read_text(encoding="utf-8") == '{"a": 1}\n{"a": 2}\n'
