"""O tabuleiro (JS) avalia e busca como o Python: mesma nota, lance, escore e número de nós.

Pula se não houver Node.
"""

import json
import re
import shutil
import subprocess
from dataclasses import replace
from pathlib import Path

import pytest

from luna.adapters import new_game
from luna.avaliacao_ampla import TABELAS
from luna.evaluation import evaluate
from luna.promotion import OFFICIAL_SEARCH_FLAGS
from luna.search import SearchConfig, Searcher
from luna.versions import load_version, official_name
from tools.embutir_nativo import resumo_da_fonte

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


#: Sem e com a poda por futilidade; em JS e no núcleo em C (WebAssembly), que são a mesma busca.
CONFIGS = [
    {"futility": f, "stable_drop": f, "native": n} for f in (False, True) for n in (False, True)
] + [{"lmr_log": True, "late_prune": True, "native": n} for n in (False, True)]
#: Correções por casa como as da avaliação ampla aceita (``luna.avaliacao_ampla.TABELAS``).
CASAS = {n: [(7 * s + 13 * i) % 41 - 20.5 for s in range(64)] for i, n in enumerate(TABELAS)}


def _html():
    return HTML.read_text(encoding="utf8")


def _node(corpo: str, entrada) -> list:
    partes = [
        re.search(rf'<script id="{i}">(.*?)</script>', _html(), re.S).group(1)
        for i in ("srcEngine", "srcLuna")
    ]
    wasm = re.search(r'id="lunaWasm"[^>]*>([^<]*)<', _html()).group(1)
    partes.insert(0, f'globalThis.LUNA_WASM = "{wasm}";\n')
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
def test_correcoes_por_casa_iguais_as_do_python():
    oficial = load_version(official_name()).genome
    genome = replace(oficial, ampla={**oficial.ampla, **CASAS}, pesos_ampla=None)
    genes = {**genome.genes, "ampla": genome.ampla}
    corpo = "console.log(JSON.stringify(X.fens.map(f => evaluate(new Board(f), X.genes))))"
    js = _node(corpo, {"fens": FENS, "genes": genes})
    py = [evaluate(new_game("chess_engine", f), genome) for f in FENS]
    assert js == pytest.approx(py, abs=1e-6)


def test_webassembly_em_dia():
    fonte = re.search(r'id="lunaWasm" data-fonte="(\w+)"', _html()).group(1)
    assert fonte == resumo_da_fonte(), "rode python tools/embutir_nativo.py"


@pytest.mark.skipif(not shutil.which("node"), reason="precisa de node")
@pytest.mark.parametrize(
    "flags", CONFIGS, ids=lambda f: ",".join(k for k, v in f.items() if v) or "nada"
)
def test_busca_igual_a_do_python(flags):
    genome = load_version(official_name()).genome
    cfg = {"depth": 30, "node_limit": NODES, "null_move": True, **OFFICIAL_SEARCH_FLAGS, **flags}
    corpo = """console.log(JSON.stringify(X.fens.map(f => {
      const s = new Searcher(X.genes, X.cfg), b = new Board(f), m = s.chooseMove(b);
      return [m.uci, s.lastScore, s.nodes, s.pv(b, m, 8).map(x => x.uci), !!s.nucleo];
    })))"""
    js = _node(corpo, {"fens": FENS, "genes": _best()["genes"], "cfg": cfg})
    for fen, (uci, score, nodes, linha, em_c) in zip(FENS, js):
        assert em_c == flags["native"] and linha[0] == uci
        state = new_game("chess_engine", fen)
        s = Searcher(genome, SearchConfig(noise=0.0, **{**cfg, "native": False}))
        assert state.uci(s.choose_move(state)) == uci, fen
        assert (s.last_score, s.nodes) == (pytest.approx(score, abs=1e-6), nodes), fen


@pytest.mark.skipif(not shutil.which("node"), reason="precisa de node")
def test_partida_no_webassembly_igual_a_do_js():
    """Vários lances com o mesmo Searcher: tabela e history mantidas e posições repetidas."""
    cfg = {
        "depth": 30,
        "node_limit": 2500,
        "null_move": True,
        **OFFICIAL_SEARCH_FLAGS,
        **CONFIGS[-1],
    }
    corpo = """const js = new Searcher(X.genes, { ...X.cfg, native: false });
    const c = new Searcher(X.genes, X.cfg);
    const b = new Board(X.fen), r = [];
    for (let i = 0; i < 16 && b.legalMoves().length; i++) {
      const m = js.chooseMove(b), n = c.chooseMove(b);
      const linhas = [js.pv(b, m, 6), c.pv(b, n, 6)].map(l => l.map(x => x.uci).join());
      r.push([m.uci, js.lastScore, js.nodes, n.uci, c.lastScore, c.nodes, linhas[0] === linhas[1]]);
      b.push(m);
    }
    console.log(JSON.stringify(r))"""
    genes = _best()["genes"]
    fen = "4r1k1/5ppp/8/8/8/8/5PPP/4R1K1 w - - 0 1"
    for a, x, n, b, y, k, linha in _node(corpo, {"fen": fen, "genes": genes, "cfg": cfg}):
        assert (a, x, n) == (b, y, k) and linha
