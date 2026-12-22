"""Mede a taxa de acerto da Luna numa suíte tática (EPD com ``bm``/``am``), com a busca
oficial e um limite fixo de nós por posição, sem relógio.

Uso, a partir da raiz do repositório:
    python tools/suite_tatica.py --nos 20000 --saida /tmp/wac-v7.jsonl
    python tools/suite_tatica.py --nos 20000 --compara /tmp/wac-v7.jsonl

A suíte padrão é ``tools/suites/wac.epd``: as 300 posições de *Win at Chess* (Reinfeld,
1958) na versão revisada ``wacnew.epd`` que circula na comunidade (cópia de
github.com/fsmosca/chess-artist, pasta EPD). O hash SHA-256 do arquivo sai no cabeçalho
e no resultado, para a medida poder ser repetida.

A suíte é uma triagem: ela pode vetar uma mudança, mas não aprova nada sozinha. O teste
que decide continua sendo a SPRT em partidas (revisão de 2026-12-21: com 300 posições, só
diferenças de ~5 pontos percentuais ou mais são detectáveis). ``--compara`` faz o teste
de McNemar exato contra outra medição das mesmas posições.

Exige o python-chess, só para ler o SAN dos lances esperados.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import platform
import sys
import time
from pathlib import Path

_RAIZ = Path(__file__).resolve().parents[1]
if str(_RAIZ) not in sys.path:
    sys.path.insert(0, str(_RAIZ))

from luna.adapters import new_game  # noqa: E402
from luna.promotion import official_search  # noqa: E402
from luna.search import Searcher  # noqa: E402
from luna.versions import load_version, official_name  # noqa: E402

SUITE = Path(__file__).with_name("suites") / "wac.epd"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def parse_epd(line: str) -> dict:
    """FEN (com relógios 0 1), lances ``bm``/``am`` em SAN e ``id`` de uma linha EPD."""
    parts = line.strip().split(" ")
    out = {"fen": " ".join(parts[:4]) + " 0 1", "bm": [], "am": [], "id": ""}
    for op in " ".join(parts[4:]).split(";"):
        key, _, val = op.strip().partition(" ")
        if key in ("bm", "am"):
            out[key] = val.split()
        elif key == "id":
            out["id"] = val.strip('"')
    return out


def solve(
    genome, line: str, nodes: int, options: dict | None = None, flags: dict | None = None
) -> dict:
    import chess

    p = parse_epd(line)
    board = chess.Board(p["fen"])
    bm = {board.parse_san(s).uci() for s in p["bm"]}
    am = {board.parse_san(s).uci() for s in p["am"]}
    cfg = official_search(time_limit=None, flags=flags)
    cfg.extra_depth = 60
    cfg.node_limit = nodes
    for key, value in (options or {}).items():
        setattr(cfg, key, value)
    searcher = Searcher(genome, cfg)
    state = new_game("chess_engine", p["fen"])
    move = state.uci(searcher.choose_move(state))
    ok = (move in bm) if bm else (move not in am)
    return {"id": p["id"], "move": move, "ok": ok, "nodes": searcher.nodes}


def mcnemar(a: list[bool], b: list[bool]) -> tuple[int, int, float]:
    """(só A acerta, só B acerta, p exato bilateral)."""
    only_a = sum(x and not y for x, y in zip(a, b))
    only_b = sum(y and not x for x, y in zip(a, b))
    n = only_a + only_b
    if n == 0:
        return 0, 0, 1.0
    k = min(only_a, only_b)
    p = 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2**n
    return only_a, only_b, min(1.0, p)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--suite", type=Path, default=SUITE)
    ap.add_argument("--nos", type=int, default=20_000, help="limite de nós por posição")
    ap.add_argument("--versao", default=None, help="padrão: a Luna oficial")
    ap.add_argument("--inicio", type=int, default=0)
    ap.add_argument("--fim", type=int, default=None)
    ap.add_argument("--passo", type=int, default=1, help="usa 1 de cada N posições")
    ap.add_argument("--saida", type=Path, help="grava uma linha JSON por posição")
    ap.add_argument("--compara", type=Path, help="McNemar contra outra medição")
    ap.add_argument(
        "--opcao",
        action="append",
        default=[],
        metavar="CAMPO=JSON",
        help="troca um campo da busca, ex.: --opcao qs_evasions=true",
    )
    args = ap.parse_args(argv)
    options = {}
    for item in args.opcao:
        key, _, value = item.partition("=")
        options[key] = json.loads(value)

    version = args.versao or official_name()
    luna = load_version(version)
    genome = luna.genome
    # A busca oficial da própria versão (``busca_oficial`` no JSON; as antigas jogam com a
    # busca de antes da v7), para que a suíte compare versões como elas jogam.
    flags = luna.official_flags()
    lines = [ln for ln in args.suite.read_text(encoding="utf-8").splitlines() if ln.strip()]
    lines = lines[args.inicio : args.fim : args.passo]
    head = {
        "suite": args.suite.name,
        "suite_sha256": sha256(args.suite),
        "versao": version,
        "nos": args.nos,
        "opcoes": options,
        "busca": flags,
        "python": f"{platform.python_implementation()} {platform.python_version()}",
    }
    print(json.dumps(head, ensure_ascii=False), flush=True)
    out = args.saida.open("w", encoding="utf-8") if args.saida else None
    if out:
        out.write(json.dumps({"cabecalho": head}, ensure_ascii=False) + "\n")
    res = []
    t0 = time.process_time()
    for line in lines:
        r = solve(genome, line, args.nos, options, flags)
        res.append(r)
        if out:
            out.write(json.dumps(r) + "\n")
            out.flush()
    seg = time.process_time() - t0
    if out:
        out.close()
    hits = sum(r["ok"] for r in res)
    print(f"acertos: {hits}/{len(res)} ({100 * hits / max(1, len(res)):.1f}%), {seg:.0f} s de CPU")
    if args.compara:
        ref = {}
        for ln in args.compara.read_text(encoding="utf-8").splitlines():
            d = json.loads(ln)
            if "id" in d:
                ref[d["id"]] = d["ok"]
        common = [r for r in res if r["id"] in ref]
        a = [ref[r["id"]] for r in common]
        b = [r["ok"] for r in common]
        only_ref, only_new, p = mcnemar(a, b)
        print(
            f"comparação em {len(common)} posições: referência {sum(a)}, agora {sum(b)}; "
            f"só a referência {only_ref}, só agora {only_new}; McNemar p = {p:.4f}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
