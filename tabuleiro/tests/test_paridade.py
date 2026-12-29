"""O tabuleiro (JS) avalia e busca como o Python: mesma nota, lance, escore e número de nós.

Pula se não houver Node.
"""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from luna.adapters import new_game
from luna.evaluation import evaluate
from luna.promotion import OFFICIAL_SEARCH_FLAGS
from luna.search import SearchConfig, Searcher
from luna.versions import load_version, official_name

HTML = Path(__file__).parents[1] / "tabuleiro.html"
#: Posições com o rei exposto, a primeira com o lance que só o resgate troca a 6 mil nós.
FENS = [
    "r1bq1r2/pp3ppk/4pn2/2b5/8/1QN2N2/PP3PPP/R1B2RK1 b - - 1 14",
    "3rkb1Q/pp2r2p/q5p1/8/2N1P3/1P6/P1P2KPP/R2R4 b - - 6 28",
    "r2k4/pp1b1pp1/1n6/3pP3/5Pn1/8/PP2QqBP/2RR3K w - - 5 24",
    "5k2/1Q6/p2P2pq/5p1p/6rR/2P1rB1K/PP6/3R4 w - - 1 43",
    "8/7k/p1R4p/1p1Q1p1p/4p1q1/8/P2B1P2/5K2 b - - 8 39",
    "8/8/8/4k3/8/8/3QK3/8 w - - 0 80",
]
NODES = 6000


def _html():
    return HTML.read_text(encoding="utf8")


def _node(corpo: str, entrada) -> list:
    partes = [
        re.search(rf'<script id="{i}">(.*?)</script>', _html(), re.S).group(1)
        for i in ("srcEngine", "srcLuna")
    ]
    fim = "\n;const X = JSON.parse(require('fs').readFileSync(0));\n" + corpo
    r = subprocess.run(
        ["node", "-e", "".join(partes) + fim],
        input=json.dumps(entrada),
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert r.returncode == 0, r.stderr[-2000:]
    return json.loads(r.stdout)


def _best() -> dict:
    data = re.search(r'<script type="application/json" id="data">(.*?)</script>', _html(), re.S)
    return json.loads(data.group(1))["best"]


def test_tabuleiro_traz_a_luna_oficial():
    best, oficial = _best(), load_version(official_name())
    genes = dict(best["genes"])
    assert best["version"] == oficial.name
    assert genes.pop("ampla", None) == oficial.genome.ampla
    assert genes == oficial.genome.genes


@pytest.mark.skipif(not shutil.which("node"), reason="precisa de node")
def test_avaliacao_igual_a_do_python():
    genome = load_version(official_name()).genome
    corpo = "console.log(JSON.stringify(X.fens.map(f => evaluate(new Board(f), X.genes))))"
    js = _node(corpo, {"fens": FENS, "genes": _best()["genes"]})
    py = [evaluate(new_game("chess_engine", f), genome) for f in FENS]
    assert js == pytest.approx(py, abs=1e-6)


@pytest.mark.skipif(not shutil.which("node"), reason="precisa de node")
def test_busca_igual_a_do_python():
    genome = load_version(official_name()).genome
    cfg = {"depth": 30, "node_limit": NODES, "null_move": True, **OFFICIAL_SEARCH_FLAGS}
    corpo = """console.log(JSON.stringify(X.fens.map(f => {
      const s = new Searcher(X.genes, X.cfg), m = s.chooseMove(new Board(f));
      return [m.uci, s.lastScore, s.nodes];
    })))"""
    js = _node(corpo, {"fens": FENS, "genes": _best()["genes"], "cfg": cfg})
    for fen, (uci, score, nodes) in zip(FENS, js):
        state = new_game("chess_engine", fen)
        s = Searcher(genome, SearchConfig(noise=0.0, **cfg))
        assert state.uci(s.choose_move(state)) == uci, fen
        assert (s.last_score, s.nodes) == (pytest.approx(score, abs=1e-6), nodes), fen
