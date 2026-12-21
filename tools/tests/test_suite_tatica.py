"""Suíte tática versionada (tools/suites/wac.epd) e o medidor tools/suite_tatica.py."""

import importlib.util
from pathlib import Path

import pytest

pytest.importorskip("chess")

_SCRIPT = Path(__file__).resolve().parents[1] / "suite_tatica.py"
_spec = importlib.util.spec_from_file_location("suite_tatica", _SCRIPT)
suite_tatica = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(suite_tatica)

#: Hash da WAC revisada versionada. Se mudar, as medidas antigas deixam de ser comparáveis.
WAC_SHA256 = "1ebfd06e1ae785a16323dff01ea4811c216b15f92d4cf6bc02a14d4e1e53d3eb"


def test_suite_versionada_tem_300_posicoes_e_o_hash_registrado():
    lines = [ln for ln in suite_tatica.SUITE.read_text().splitlines() if ln.strip()]
    assert len(lines) == 300
    assert suite_tatica.sha256(suite_tatica.SUITE) == WAC_SHA256


def test_parse_epd():
    p = suite_tatica.parse_epd('8/8/8/8/8/8/8/K6k w - - bm Kb1 Kb2; id "X.1";')
    assert p == {"fen": "8/8/8/8/8/8/8/K6k w - - 0 1", "bm": ["Kb1", "Kb2"], "am": [], "id": "X.1"}


def test_mcnemar_exato():
    a = [True] * 25 + [False] * 5
    b = [False] * 25 + [True] * 5
    only_a, only_b, p = suite_tatica.mcnemar(a, b)
    assert (only_a, only_b) == (25, 5)
    assert p == pytest.approx(0.000325, abs=1e-5)


def test_resolve_a_wac001(capsys):
    assert suite_tatica.main(["--nos", "8000", "--fim", "1"]) == 0
    assert "acertos: 1/1" in capsys.readouterr().out
