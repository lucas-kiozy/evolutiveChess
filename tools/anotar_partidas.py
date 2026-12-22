"""Anota com o Stockfish as partidas embutidas no tabuleiro (S6.2 da revisão de 2026-12-21).

Para cada posição das partidas contra o Stockfish guardadas em ``tabuleiro/tabuleiro.html``
(``DATA.stockfish.games`` e ``games3190``), grava a avaliação do Stockfish do ponto de vista
das brancas (``sf_cp``, em centipeões; mate em N = ±(10000 − N)) e o melhor lance dele
(``sf_best``, UCI; vazio quando a partida já terminou). O tabuleiro usa isso para a barra de
vantagem e o gráfico de avaliação no replay, a seta do lance do Stockfish e as marcas
``?!``, ``?`` e ``??`` na lista de lances.

Orçamento fixo de nós por posição, com uma thread e hash zerado a cada partida, para que a
anotação seja reprodutível (mesma versão do Stockfish = mesmos números).

Uso: python tools/anotar_partidas.py [--nos 100000] [--stockfish /usr/games/stockfish]
       [--workers 2] [--html tabuleiro/tabuleiro.html]
"""

from __future__ import annotations

import argparse
import json
import re
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import chess
import chess.engine

RAIZ = Path(__file__).resolve().parents[1]
DATA_RE = re.compile(r'(<script[^>]*id="data"[^>]*>)(.*?)(</script>)', re.S)
MATE = 10000


def anotar_partida(args: tuple[list[str], str, int]) -> dict:
    uci, stockfish, nos = args
    board = chess.Board()
    cps: list[int] = []
    best: list[str] = []
    with chess.engine.SimpleEngine.popen_uci(stockfish) as eng:
        eng.configure({"Threads": 1, "Hash": 64})
        for i in range(len(uci) + 1):
            if board.is_game_over(claim_draw=False):
                outcome = board.outcome()
                w = outcome.winner if outcome else None
                cps.append(0 if w is None else (MATE if w else -MATE))
                best.append("")
            else:
                info = eng.analyse(board, chess.engine.Limit(nodes=nos), game=i == 0 or None)
                cps.append(info["score"].white().score(mate_score=MATE))
                pv = info.get("pv") or []
                best.append(pv[0].uci() if pv else "")
            if i < len(uci):
                board.push_uci(uci[i])
        name = eng.id.get("name", "Stockfish")
    return {"sf_cp": cps, "sf_best": best, "motor": name}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--html", type=Path, default=RAIZ / "tabuleiro" / "tabuleiro.html")
    ap.add_argument("--stockfish", default="/usr/games/stockfish")
    ap.add_argument("--nos", type=int, default=100_000)
    ap.add_argument("--workers", type=int, default=2)
    args = ap.parse_args()

    html = args.html.read_text(encoding="utf-8")
    m = DATA_RE.search(html)
    data = json.loads(m.group(2))
    sf = data["stockfish"]
    games = [g for k in ("games", "games3190") for g in sf.get(k, [])]
    jobs = [(g["uci"], args.stockfish, args.nos) for g in games]
    with ProcessPoolExecutor(args.workers) as pool:
        for i, (g, r) in enumerate(zip(games, pool.map(anotar_partida, jobs)), 1):
            g["sf_cp"], g["sf_best"] = r["sf_cp"], r["sf_best"]
            sf["anotacao"] = {"motor": r["motor"], "nos": args.nos}
            print(f"{i}/{len(games)}", flush=True)
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    html = html[: m.start(2)] + payload + html[m.end(2) :]
    args.html.write_text(html, encoding="utf-8")
    print(f"anotadas {len(games)} partidas com {sf['anotacao']['motor']} a {args.nos} nós")


if __name__ == "__main__":
    main()
