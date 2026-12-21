"""Monta suítes táticas (EPD) a partir do banco de problemas do Lichess (CC0).

Uso:
    python tools/suite_puzzles.py BANCO.csv.zst --saida PASTA [--por-estrato 25] [--semente 2026]

Gera ``PASTA/puzzles-dev.epd`` (desenvolvimento) e ``PASTA/puzzles-selada.epd`` (conferência,
para não ajustar a Luna à própria suíte), mais ``PASTA/puzzles-manifesto.json`` com a semente,
os filtros, o hash do banco e as contagens. Fase 4 da revisão de 2026-12-21.

- A FEN do banco é a posição antes do lance do adversário: o primeiro lance de ``Moves`` é
  aplicado, e o segundo vira o lance esperado (``bm``).
- Só problemas bem avaliados: popularidade >= 80, pelo menos 500 tentativas e desvio do
  rating <= 90. Os de mate em 1 ficam de fora (o Lichess aceita qualquer mate, e a suíte só
  conhece um lance).
- Estratos: tema tático x faixa de rating (1000-1500, 1500-2000, 2000-2500, 2500+). Em cada
  estrato, ``--por-estrato`` problemas para cada suíte, sorteados por amostragem de
  reservatório com semente fixa. Um problema vai para a suíte selada ou para a de
  desenvolvimento pelo hash do seu id, então as duas nunca se misturam.

Exige ``zstandard`` (``pip install zstandard``) e o python-chess.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import random
from pathlib import Path

TEMAS = (
    "fork",
    "pin",
    "skewer",
    "discoveredAttack",
    "doubleCheck",
    "hangingPiece",
    "trappedPiece",
    "sacrifice",
    "deflection",
    "attraction",
    "intermezzo",
    "quietMove",
    "backRankMate",
    "mateIn2",
    "mateIn3",
    "defensiveMove",
)
FAIXAS = ((1000, 1500), (1500, 2000), (2000, 2500), (2500, 9999))


def faixa(rating: int) -> int | None:
    for i, (lo, hi) in enumerate(FAIXAS):
        if lo <= rating < hi:
            return i
    return None


def selada(puzzle_id: str) -> bool:
    """Metade dos ids vai para a suíte selada, pelo hash (estável entre execuções)."""
    return hashlib.sha256(puzzle_id.encode()).digest()[0] < 128


def linha_epd(row: dict) -> str | None:
    import chess

    moves = row["Moves"].split()
    if len(moves) < 2:
        return None
    board = chess.Board(row["FEN"])
    board.push(chess.Move.from_uci(moves[0]))
    best = chess.Move.from_uci(moves[1])
    if best not in board.legal_moves:
        return None
    temas = row["Themes"].replace(" ", ",")
    return (
        f'{board.epd()} bm {board.san(best)}; id "LP.{row["PuzzleId"]}"; '
        f'c0 "rating {row["Rating"]}"; c1 "{temas}";'
    )


def main(argv: list[str] | None = None) -> int:
    import zstandard

    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("banco", type=Path)
    ap.add_argument("--saida", type=Path, required=True)
    ap.add_argument("--por-estrato", type=int, default=25)
    ap.add_argument("--semente", type=int, default=2026)
    args = ap.parse_args(argv)

    rng = random.Random(args.semente)
    k = args.por_estrato
    # (suíte, tema, faixa) -> reservatório de linhas; n = quantas já passaram por ele
    res: dict[tuple, list] = {}
    seen: dict[tuple, int] = {}
    total = aceitos = 0
    with args.banco.open("rb") as f:
        text = io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(f), encoding="utf-8")
        for row in csv.DictReader(text):
            total += 1
            themes = row["Themes"].split()
            if "mateIn1" in themes:
                continue
            if (
                int(row["Popularity"]) < 80
                or int(row["NbPlays"]) < 500
                or int(row["RatingDeviation"]) > 90
            ):
                continue
            fx = faixa(int(row["Rating"]))
            if fx is None:
                continue
            temas = [t for t in TEMAS if t in themes]
            if not temas:
                continue
            aceitos += 1
            # Cada problema entra num estrato só: o primeiro tema de TEMAS que ele tem.
            tema = temas[0]
            key = ("selada" if selada(row["PuzzleId"]) else "dev", tema, fx)
            n = seen.get(key, 0) + 1
            seen[key] = n
            bucket = res.setdefault(key, [])
            if len(bucket) < k:
                bucket.append(row)
            else:
                j = rng.randrange(n)
                if j < k:
                    bucket[j] = row
    args.saida.mkdir(parents=True, exist_ok=True)
    contagens: dict[str, dict] = {"dev": {}, "selada": {}}
    for suite in ("dev", "selada"):
        linhas = []
        for tema in TEMAS:
            for fx in range(len(FAIXAS)):
                rows = sorted(res.get((suite, tema, fx), []), key=lambda r: r["PuzzleId"])
                for row in rows:
                    epd = linha_epd(row)
                    if epd:
                        linhas.append(epd)
                contagens[suite][f"{tema}/{FAIXAS[fx][0]}"] = len(rows)
        path = args.saida / f"puzzles-{suite}.epd"
        path.write_text("\n".join(linhas) + "\n", encoding="utf-8")
        contagens[suite]["total"] = len(linhas)
        contagens[suite]["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    manifesto = {
        "banco": args.banco.name,
        "banco_bytes": args.banco.stat().st_size,
        "semente": args.semente,
        "por_estrato": k,
        "filtros": "popularidade >= 80, tentativas >= 500, desvio <= 90, sem mateIn1",
        "temas": TEMAS,
        "faixas": FAIXAS,
        "problemas_lidos": total,
        "problemas_aceitos": aceitos,
        "contagens": contagens,
    }
    (args.saida / "puzzles-manifesto.json").write_text(
        json.dumps(manifesto, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    print(json.dumps({s: contagens[s]["total"] for s in contagens}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
