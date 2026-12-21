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


def test_problema_do_lichess_vira_linha_epd():
    spec = importlib.util.spec_from_file_location(
        "suite_puzzles", Path(__file__).resolve().parents[1] / "suite_puzzles.py"
    )
    sp = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sp)
    row = {
        "PuzzleId": "00008",
        "FEN": "r6k/pp2r2p/4Rp1Q/3p4/8/1N1P2R1/PqP2bPP/7K b - - 0 24",
        "Moves": "f2g3 e6e7 b2b1 b3c1 b1c1 h6c1",
        "Rating": "1866",
        "Themes": "crushing hangingPiece long middlegame",
    }
    line = sp.linha_epd(row)
    assert line.startswith("r6k/pp2r2p/4Rp1Q/3p4/8/1N1P2b1/PqP3PP/7K w - - bm Rxe7;")
    p = suite_tatica.parse_epd(line)
    assert p["bm"] == ["Rxe7"] and p["id"] == "LP.00008"
    assert sp.faixa(1866) == 1 and sp.faixa(900) is None


def test_suite_de_puzzles_versionada():
    path = suite_tatica.SUITE.with_name("puzzles-dev.epd")
    lines = [ln for ln in path.read_text().splitlines() if ln.strip()]
    assert len(lines) == 1556
    assert all('id "LP.' in ln and " bm " in ln for ln in lines)
