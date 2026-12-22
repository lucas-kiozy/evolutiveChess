"""Monta os baralhos do modo "Ache a tática" do tabuleiro (S6.6 da revisão de 2026-12-21).

Grava ``DATA.taticas`` no JSON embutido em ``tabuleiro/tabuleiro.html`` com três baralhos:

- ``luna``: posições das partidas contra o Stockfish em que a Luna errou (queda de 0,2 ou
  mais na chance de vitória, na escala [−1, 1] do Lichess) e o Stockfish via outro lance.
  A solução é o lance do Stockfish. Precisa das partidas anotadas
  (``tools/anotar_partidas.py``).
- ``lichess``: 1 de cada ``--passo`` problemas da suíte de desenvolvimento do banco do
  Lichess (``tools/suites/puzzles-dev.epd``; só o primeiro lance, como na suíte). A parte
  selada nunca entra.
- ``wac``: as 300 posições da Win at Chess (``tools/suites/wac.epd``).

Cada posição: ``fen``, ``bm`` (lances certos em UCI), ``id`` e ``info`` (texto curto).

Uso: python tools/taticas_tabuleiro.py [--passo 4] [--html tabuleiro/tabuleiro.html]
"""

from __future__ import annotations

import argparse
import json
import math
import re
from pathlib import Path

import chess

RAIZ = Path(__file__).resolve().parents[1]
DATA_RE = re.compile(r'(<script[^>]*id="data"[^>]*>)(.*?)(</script>)', re.S)
SUITES = RAIZ / "tools" / "suites"


def win_chance(cp: int) -> float:
    """Chance de vitória em [−1, 1] pela curva do Lichess, com o escore limitado a ±1000."""
    return 2 / (1 + math.exp(-0.00368208 * max(-1000, min(1000, cp)))) - 1


def baralho_luna(stockfish: dict) -> list[dict]:
    out = []
    for key, label in (("games", "medição de rating"), ("games3190", "nível máximo")):
        for g in stockfish.get(key, []):
            cps, best = g.get("sf_cp"), g.get("sf_best")
            if not cps:
                continue
            luna_white = g["luna_color"] == "white"
            board = chess.Board()
            for i, uci in enumerate(g["uci"]):
                white = i % 2 == 0
                if white == luna_white and best[i] and best[i] != uci:
                    sign = 1 if white else -1
                    drop = sign * (win_chance(cps[i]) - win_chance(cps[i + 1]))
                    if drop >= 0.2:
                        san = board.san(chess.Move.from_uci(uci))
                        lance = f"{board.fullmove_number}.{'' if white else '..'} {san}"
                        out.append(
                            {
                                "fen": board.fen(),
                                "bm": [best[i]],
                                "id": f"{key}-{g['n']}-{i}",
                                "info": f"Partida {g['n']} ({label}, Stockfish {g['opp_elo']}): "
                                f"a Luna jogou {lance}, {'erro grave' if drop >= 0.3 else 'erro'}",
                            }
                        )
                board.push_uci(uci)
    return out


def ler_epd(path: Path, passo: int = 1) -> list[dict]:
    out = []
    linhas = [ln for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    for ln in linhas[::passo]:
        parts = ln.split()
        board = chess.Board(" ".join(parts[:4]) + " 0 1")
        ops = dict(re.findall(r'(\w+) ("[^"]*"|[^;]*);', " ".join(parts[4:])))
        bm = [board.parse_san(s).uci() for s in ops.get("bm", "").split()]
        if not bm:
            continue
        info = []
        if "c0" in ops:
            info.append(ops["c0"].strip('"'))
        if "c1" in ops:
            temas = [t for t in ops["c1"].strip('"').split(",") if t not in ("short", "long")]
            info.append(", ".join(temas[:4]))
        out.append(
            {
                "fen": board.fen(),
                "bm": bm,
                "id": ops.get("id", "").strip('"'),
                "info": " · ".join(info),
            }
        )
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--html", type=Path, default=RAIZ / "tabuleiro" / "tabuleiro.html")
    ap.add_argument("--passo", type=int, default=4, help="1 de cada N problemas do Lichess")
    args = ap.parse_args()

    html = args.html.read_text(encoding="utf-8")
    m = DATA_RE.search(html)
    data = json.loads(m.group(2))
    data["taticas"] = {
        "luna": baralho_luna(data["stockfish"]),
        "lichess": ler_epd(SUITES / "puzzles-dev.epd", args.passo),
        "wac": ler_epd(SUITES / "wac.epd"),
    }
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    args.html.write_text(html[: m.start(2)] + payload + html[m.end(2) :], encoding="utf-8")
    print({k: len(v) for k, v in data["taticas"].items()})


if __name__ == "__main__":
    main()
