"""Monta os baralhos do modo "Ache a tática" do tabuleiro (S6.6 da revisão de 2026-12-21).

Grava ``DATA.taticas`` no JSON embutido em ``tabuleiro/tabuleiro.html`` com três baralhos:

- ``luna``: posições das partidas contra o Stockfish em que a Luna errou (queda de 0,2 ou
  mais na chance de vitória, na escala [−1, 1] do Lichess) e o Stockfish via outro lance.
  Precisa das partidas anotadas (``tools/anotar_partidas.py``).
- ``lichess``: 1 de cada ``--passo`` problemas da suíte de desenvolvimento do banco do
  Lichess (``tools/suites/puzzles-dev.epd``). A parte selada nunca entra.
- ``wac``: as 300 posições da Win at Chess (``tools/suites/wac.epd``).

Cada posição tem ``fen``, ``bm`` (lances da solução em UCI), ``id``, ``info`` (texto curto) e
``line`` (a solução inteira em UCI, começando por ``bm[0]``), que o tabuleiro mostra depois da
resposta. Nos problemas do Lichess, ``line`` vem do banco (``puzzles-dev-linhas.txt``) e
``temas`` guarda os temas. Nos outros dois baralhos, o Stockfish reexamina a posição com um
orçamento fixo de nós (uma thread, vários lances candidatos), maior que o da anotação:

- ``ok``: lances que perdem menos de 0,05 de chance de vitória para o melhor. O tabuleiro
  também os aceita, porque recusar um lance tão bom quanto a solução ensinaria errado;
- ``cp``: avaliação da solução para quem joga (mate em N = ±(10000 − N));
- em ``luna``, a solução passa a ser o melhor lance dessa análise quando o da anotação fica
  0,05 ou mais atrás dele, e a posição sai se o lance da Luna perder menos de 0,1.
  ``jogou`` guarda o lance dela e a avaliação que ele deixou.

Uso: python tools/taticas_tabuleiro.py [--passo 4] [--nos 1000000] [--workers 4]
       [--stockfish /usr/games/stockfish] [--html tabuleiro/tabuleiro.html]
     python tools/taticas_tabuleiro.py --banco lichess_db_puzzle.csv.zst
       (só refaz ``puzzles-dev-linhas.txt``; exige ``zstandard``)
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import math
import re
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path

import chess
import chess.engine

RAIZ = Path(__file__).resolve().parents[1]
DATA_RE = re.compile(r'(<script[^>]*id="data"[^>]*>)(.*?)(</script>)', re.S)
SUITES = RAIZ / "tools" / "suites"
LINHAS = SUITES / "puzzles-dev-linhas.txt"
MATE = 10000
QUASE_IGUAL = 0.05  # diferença de chance de vitória em que dois lances valem o mesmo
ERRO_MINIMO = 0.1  # abaixo disso, a análise maior não confirma o erro da Luna
CANDIDATOS = 6
MAX_LINHA = 7  # meios-lances mostrados quando a linha não termina em mate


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
                                "jogou": {"uci": uci, "san": san},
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


def ler_linhas(path: Path) -> dict[str, list[str]]:
    """Id do problema -> solução em UCI (o lance de abertura do adversário já foi tirado)."""
    out = {}
    for ln in path.read_text(encoding="utf-8").splitlines():
        if ln.strip():
            pid, *moves = ln.split()
            out[pid] = moves
    return out


def gravar_linhas(banco: Path) -> int:
    """Tira do banco do Lichess a solução inteira de cada problema da suíte de desenvolvimento."""
    import zstandard

    ids = re.findall(r'id "(LP\.[^"]+)"', (SUITES / "puzzles-dev.epd").read_text(encoding="utf-8"))
    falta, linhas = set(ids), {}
    with banco.open("rb") as f:
        text = io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(f), encoding="utf-8")
        for row in csv.DictReader(text):
            pid = "LP." + row["PuzzleId"]
            if pid in falta:
                linhas[pid] = row["Moves"].split()[1:]
                falta.discard(pid)
                if not falta:
                    break
    if falta:
        raise SystemExit(f"{len(falta)} problemas da suíte não estão no banco")
    LINHAS.write_text("".join(f"{i} {' '.join(linhas[i])}\n" for i in ids), encoding="utf-8")
    return len(ids)


def juntar_lichess(baralho: list[dict], linhas: dict[str, list[str]]) -> list[dict]:
    """Troca os temas em inglês do texto pela lista ``temas`` e acrescenta a solução inteira."""
    epd = (SUITES / "puzzles-dev.epd").read_text(encoding="utf-8")
    temas = dict(re.findall(r'id "(LP\.[^"]+)".*?c1 "([^"]*)"', epd))
    for p in baralho:
        p["info"] = p["info"].split(" · ")[0]
        p["temas"] = temas[p["id"]].split(",")
        p["line"] = linhas[p["id"]]
        if p["line"][0] != p["bm"][0]:
            raise SystemExit(f"{p['id']}: a linha do banco não começa pela solução da suíte")
    return baralho


def cortar_linha(board: chess.Board, pv: list[chess.Move]) -> list[str]:
    """A linha inteira se der mate; senão, até MAX_LINHA, terminando num lance de quem resolve."""
    b = board.copy()
    for m in pv:
        b.push(m)
    if not b.is_checkmate():
        pv = pv[:MAX_LINHA]
        if len(pv) % 2 == 0:
            pv = pv[:-1]
    return [m.uci() for m in pv]


def analisar(p: dict, stockfish: str, nos: int) -> dict | None:
    """Reexamina uma posição de ``luna`` ou ``wac``; None se o erro da Luna não se confirma."""
    board = chess.Board(p["fen"])

    def cp(info: dict) -> int:
        return info["score"].pov(board.turn).score(mate_score=MATE)

    with chess.engine.SimpleEngine.popen_uci(stockfish) as eng:
        eng.configure({"Threads": 1, "Hash": 64})
        infos = eng.analyse(board, chess.engine.Limit(nodes=nos), multipv=CANDIDATOS)
        por_lance = {i["pv"][0].uci(): i for i in infos}

        def do_lance(uci: str) -> dict:
            if uci not in por_lance:
                limite = chess.engine.Limit(nodes=nos // CANDIDATOS)
                raiz = [chess.Move.from_uci(uci)]
                por_lance[uci] = eng.analyse(board, limite, root_moves=raiz)
            return por_lance[uci]

        topo = max(win_chance(cp(i)) for i in infos)
        perda = {u: topo - win_chance(cp(do_lance(u))) for u in p["bm"]}
        out = dict(p)
        if "jogou" in p:
            dela = cp(do_lance(p["jogou"]["uci"]))
            if topo - win_chance(dela) < ERRO_MINIMO:
                return None
            out["jogou"] = {"san": p["jogou"]["san"], "cp": dela}
            if min(perda.values()) >= QUASE_IGUAL:
                out["bm"] = [infos[0]["pv"][0].uci()]
        # A primeira solução é a que o tabuleiro mostra: a melhor das que a posição já trazia
        out["bm"] = sorted(out["bm"], key=lambda u: -cp(do_lance(u)))
        melhor = do_lance(out["bm"][0])
        out["cp"] = cp(melhor)
        out["line"] = cortar_linha(board, melhor["pv"])
        ok = [u for u, i in por_lance.items() if topo - win_chance(cp(i)) < QUASE_IGUAL]
        ok = [u for u in ok if u not in out["bm"]]
        if ok:
            out["ok"] = ok
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--html", type=Path, default=RAIZ / "tabuleiro" / "tabuleiro.html")
    ap.add_argument("--passo", type=int, default=4, help="1 de cada N problemas do Lichess")
    ap.add_argument("--stockfish", default="/usr/games/stockfish")
    ap.add_argument("--nos", type=int, default=1_000_000, help="nós do Stockfish por posição")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--banco", type=Path, help="só refaz puzzles-dev-linhas.txt a partir do banco")
    args = ap.parse_args()
    if args.banco:
        print({"linhas": gravar_linhas(args.banco)})
        return

    html = args.html.read_text(encoding="utf-8")
    m = DATA_RE.search(html)
    data = json.loads(m.group(2))
    luna, wac = baralho_luna(data["stockfish"]), ler_epd(SUITES / "wac.epd")
    with ProcessPoolExecutor(args.workers) as ex:
        exame = partial(analisar, stockfish=args.stockfish, nos=args.nos)
        feitas = list(ex.map(exame, luna + wac))
    data["taticas"] = {
        "luna": [p for p in feitas[: len(luna)] if p],
        "lichess": juntar_lichess(
            ler_epd(SUITES / "puzzles-dev.epd", args.passo), ler_linhas(LINHAS)
        ),
        "wac": feitas[len(luna) :],
    }
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    args.html.write_text(html[: m.start(2)] + payload + html[m.end(2) :], encoding="utf-8")
    print({k: len(v) for k, v in data["taticas"].items()})


if __name__ == "__main__":
    main()
