"""Mede a velocidade da busca da Luna e confere que o resultado não muda.

Uso, a partir da raiz do repositório (com CPython ou PyPy):
    python tools/bench_busca.py --rodadas 3 --saida /tmp/bench.json
    pypy3 tools/bench_busca.py --rodadas 3 --compara /tmp/bench.json

Joga a busca do treino (``TRAINING_SEARCH_V5``, sem ruído, limitada por nós) com a Luna
oficial nas 40 posições de ``tools/bench_busca_posicoes.json`` e imprime os nós por
segundo de CPU de cada rodada. A primeira rodada no PyPy inclui o aquecimento do JIT.
Com ``--compara``, confere que lance, escore e nós de cada posição são idênticos aos de
outra medição (por exemplo, antes de uma otimização ou em outro interpretador)."""

from __future__ import annotations

import argparse
import json
import platform
import random
import sys
import time
from dataclasses import replace
from pathlib import Path

_RAIZ = Path(__file__).resolve().parents[1]
if str(_RAIZ) not in sys.path:
    sys.path.insert(0, str(_RAIZ))

from luna.adapters import new_game  # noqa: E402
from luna.evolution import TRAINING_SEARCH_V5  # noqa: E402
from luna.search import Searcher  # noqa: E402
from luna.versions import load_version, official_name  # noqa: E402

POSICOES = Path(__file__).with_name("bench_busca_posicoes.json")


def rodada(genome, fens: list[str]) -> tuple[float, list[dict]]:
    cfg = replace(TRAINING_SEARCH_V5, noise=0.0)
    res = []
    t0 = time.process_time()
    for fen in fens:
        st = new_game("chess_engine", fen)
        s = Searcher(genome, cfg, random.Random(0))
        m = s.choose_move(st)
        res.append({"fen": fen, "move": st.uci(m), "score": s.last_score, "nodes": s.nodes})
    return time.process_time() - t0, res


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--versao", default=None, help="padrão: a Luna oficial")
    ap.add_argument("--rodadas", type=int, default=3)
    ap.add_argument("--saida", type=Path, help="grava o resultado da última rodada")
    ap.add_argument("--compara", type=Path, help="confere contra outra medição")
    args = ap.parse_args(argv)
    genome = load_version(args.versao or official_name()).genome
    fens = json.loads(POSICOES.read_text(encoding="utf-8"))["fens"]
    print(f"{platform.python_implementation()} {platform.python_version()}, {len(fens)} posições")
    for i in range(args.rodadas):
        seg, res = rodada(genome, fens)
        nos = sum(r["nodes"] for r in res)
        print(f"rodada {i + 1}: {seg:.1f} s de CPU, {nos} nós, {nos / seg:,.0f} nós/s", flush=True)
    if args.saida:
        args.saida.write_text(json.dumps({"nps": nos / seg, "res": res}, indent=1))
    if args.compara:
        ref = json.loads(args.compara.read_text())["res"]
        diff = [
            a["fen"]
            for a, b in zip(ref, res)
            if (a["move"], a["score"], a["nodes"]) != (b["move"], b["score"], b["nodes"])
        ]
        print("resultado idêntico" if not diff else f"DIFERENTE em {len(diff)} posições")
        return 1 if diff else 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
