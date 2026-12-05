"""SPSA nos 19 pesos (luna/spsa.py): matemática, determinismo, retomada e controle."""

import json
import math

import pytest

from luna import spsa
from luna.genome import GENE_SPECS, INTEGER_GENES
from luna.spsa import SPSA_GENES, SPSAConfig, from_u, run_spsa, to_u, update
from luna.versions import load_version

#: Direção de melhora conhecida para o objetivo falso dos testes.
W = [1.0 if i % 2 == 0 else -1.0 for i in range(len(SPSA_GENES))]


def fake_pair(args):
    """Placar de theta+ por uma função linear dos genes normalizados, sem xadrez."""
    gp, gm, _, _, _ = args
    f = sum(w * x for w, x in zip(W, to_u(gp["genes"]))) - sum(
        w * x for w, x in zip(W, to_u(gm["genes"]))
    )
    s = 0.5 + 0.5 * math.tanh(3.0 * f)
    return s, s, {}, {}


def small(**kw):
    base = dict(updates=20, batch=2, check_at=10, check_pairs=5)
    return SPSAConfig(**{**base, **kw})


def _never(*_):
    raise AssertionError("o controle não devia rodar")


def test_preregistered_defaults():
    cfg = SPSAConfig()
    assert len(SPSA_GENES) == 19 and not set(SPSA_GENES) & INTEGER_GENES
    assert (cfg.c, cfg.a, cfg.A, cfg.updates, cfg.batch) == (0.05, 0.013, 100.0, 1000, 8)
    assert (cfg.check_at, cfg.check_pairs, cfg.check_min_elo) == (500, 500, 7.5)
    assert cfg.search["null_move"] is True and cfg.book == "caro-kann"
    assert cfg.c_k(1) == pytest.approx(0.05)
    assert cfg.c_k(1000) == pytest.approx(0.05 / 1000**0.101)
    assert cfg.a_k(1) == pytest.approx(0.013 / 101**0.602)


def test_time_limited_search_is_refused():
    from luna.promotion import parse_search

    with pytest.raises(ValueError):
        SPSAConfig(search=parse_search("tempo:3"))


def test_normalization_round_trip_keeps_integer_genes():
    genes = dict(load_version("luna-v5").genome.genes)
    back = from_u(to_u(genes), genes)
    for n in GENE_SPECS:
        assert back[n] == pytest.approx(genes[n])
    assert {n: back[n] for n in INTEGER_GENES} == {n: genes[n] for n in INTEGER_GENES}


def test_delta_is_deterministic_rademacher():
    d = spsa.delta("s", 3, 1)
    assert d == spsa.delta("s", 3, 1) and len(d) == 19 and set(d) <= {-1, 1}
    assert d != spsa.delta("s", 3, 2) or d != spsa.delta("s", 4, 1)


def test_update_moves_up_the_gradient_and_stays_projected():
    cfg = small(updates=300, batch=2)
    theta = [0.5] * 19
    for k in range(1, 301):
        args = [
            spsa.pair_args(cfg, theta, {"quiescence_depth": 8, "check_extension": 2}, k, j, None)
            for j in range(cfg.batch)
        ]
        theta = update(cfg, theta, k, [fake_pair(a)[0] for a in args])
        lo = cfg.c_k(k + 1)
        assert all(lo <= x <= 1 - lo for x in theta)
    moved = [x - 0.5 for x in theta]
    assert sum(w * m for w, m in zip(W, moved)) > 0
    assert all(m * w > 0 for w, m in zip(W, moved))


def test_run_writes_candidate_and_respects_control(tmp_path):
    st = run_spsa(
        tmp_path,
        small(),
        workers=1,
        log=lambda _: None,
        pair_task=fake_pair,
        control=lambda *a: {"elo": 20.0, "erro": 5.0},
    )
    assert st["status"] == "concluido" and st["atualizacoes"] == 20
    assert json.loads((tmp_path / "controle.json").read_text())["continuar"] is True
    cand = load_version(tmp_path / "candidata.json")
    assert {n: cand.genome.genes[n] for n in INTEGER_GENES} == {
        n: load_version("luna-v5").genome.genes[n] for n in INTEGER_GENES
    }
    rows = (tmp_path / "pares.jsonl").read_text().splitlines()
    assert len(rows) == 40


def test_control_below_threshold_stops(tmp_path):
    st = run_spsa(
        tmp_path,
        small(),
        workers=1,
        log=lambda _: None,
        pair_task=fake_pair,
        control=lambda *a: {"elo": 3.0, "erro": 5.0},
    )
    assert st["status"] == "parado_no_controle" and st["atualizacoes"] == 10
    assert not (tmp_path / "candidata.json").exists()
    # Retomar não roda o controle de novo nem continua.
    st = run_spsa(tmp_path, workers=1, log=lambda _: None, pair_task=fake_pair, control=_never)
    assert st["status"] == "parado_no_controle"


def test_resume_mid_batch_gives_the_same_theta(tmp_path):
    full = run_spsa(
        tmp_path / "a",
        small(),
        workers=1,
        log=lambda _: None,
        pair_task=fake_pair,
        control=lambda *a: {"elo": 20.0},
    )

    calls = []

    def dies(args):
        calls.append(1)
        if len(calls) == 7:  # morre no meio da 4ª atualização
            raise KeyboardInterrupt
        return fake_pair(args)

    with pytest.raises(KeyboardInterrupt):
        run_spsa(tmp_path / "b", small(), workers=1, log=lambda _: None, pair_task=dies)
    # Uma linha truncada no fim (morte no meio da escrita) é descartada.
    with open(tmp_path / "b" / "pares.jsonl", "a") as f:
        f.write('{"k": 4, "j"')
    again = run_spsa(
        tmp_path / "b",
        workers=1,
        log=lambda _: None,
        pair_task=fake_pair,
        control=lambda *a: {"elo": 20.0},
    )
    assert again["theta"] == full["theta"]
    assert len((tmp_path / "b" / "pares.jsonl").read_text().splitlines()) == 40


def test_hours_pauses_between_updates(tmp_path):
    st = run_spsa(tmp_path, small(), workers=1, hours=0.0, log=lambda _: None, pair_task=fake_pair)
    assert st["status"] == "pausado"


def test_resume_refuses_other_parameters_and_conflicting_pairs(tmp_path):
    run_spsa(tmp_path, small(updates=2), workers=1, log=lambda _: None, pair_task=fake_pair)
    with pytest.raises(RuntimeError):
        run_spsa(
            tmp_path, small(updates=2, c=0.04), workers=1, log=lambda _: None, pair_task=fake_pair
        )
    rows = (tmp_path / "pares.jsonl").read_text().splitlines()
    r = json.loads(rows[0])
    r["s1"] = 1.0 - r["s1"]
    with open(tmp_path / "pares.jsonl", "a") as f:
        f.write(json.dumps(r) + "\n")
    with pytest.raises(RuntimeError):
        run_spsa(tmp_path, workers=1, log=lambda _: None, pair_task=fake_pair)


def test_one_and_two_processes_agree(tmp_path):
    a = run_spsa(
        tmp_path / "a",
        small(updates=4, check_pairs=0),
        workers=1,
        log=lambda _: None,
        pair_task=fake_pair,
    )
    b = run_spsa(
        tmp_path / "b",
        small(updates=4, check_pairs=0),
        workers=2,
        log=lambda _: None,
        pair_task=fake_pair,
    )
    assert a["theta"] == b["theta"]


def test_pair_args_use_the_book_and_flip_the_perturbation():
    cfg = SPSAConfig()
    base = dict(load_version("luna-v5").genome.genes)
    theta = to_u(base)
    gp, gm, _, opening, _ = spsa.pair_args(cfg, theta, base, 1, 0, None)
    assert opening[:2] == ("e2e4", "c7c6")
    d = spsa.delta(cfg.seed, 1, 0)
    up, um = to_u(gp["genes"]), to_u(gm["genes"])
    for i in range(19):
        assert up[i] - theta[i] == pytest.approx(cfg.c_k(1) * d[i])
        assert um[i] - theta[i] == pytest.approx(-cfg.c_k(1) * d[i])
