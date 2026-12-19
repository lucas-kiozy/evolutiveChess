"""Régua de rating da Luna contra a Leela de 4 e 16 nós (decisão do Lucas em 2026-11-27).

Por que esta régua: a força da Leela limitada por nós não depende do relógio nem da
máquina, e os níveis de 4 e 16 nós ficam perto da força da Luna. Cada partida informa
mais quando o placar esperado está perto de 50% (informação de Fisher ``p(1-p)``), e as
de 1, 128 e 800 nós davam placares extremos. A Leela de 128 nós fica só como marco
ocasional, e o Stockfish (``python -m rating``) continua como teste separado.

Duas fases, as duas retomáveis (cada partida vai para um JSONL assim que termina):

1. **Calibração** (uma vez por rede): cada nível joga contra o Stockfish com
   ``UCI_Elo`` (60+0,6, a escala do resto do projeto), com o Elo do Stockfish
   acompanhando a estimativa do nível e as cores alternadas.
2. **Medição**: a Luna joga pares contra cada nível. As duas partidas do par saem da
   mesma abertura do livro (``luna.openings``) com as cores trocadas, para a sorte da
   abertura se cancelar no par (Glasserman e Yao 1992, *Management Science* 38(6)).
   O par ``k`` usa a linha ``k`` do livro, uma vez cada. O livro padrão é o
   ``caro-kann`` (só 1.e4 c6, decisão do Lucas em 2026-12-02); a calibração e as
   medições antigas usaram o ``misto``. Até 2026-12-02 a medição usava só 8 das 40
   aberturas, e com jogadores quase determinísticos ~60% das partidas eram cópias.

A estimativa é um Bradley–Terry conjunto (Bradley e Terry 1952, *Biometrika*
39:324-345, na escala de Elo): o Stockfish fica fixo no ``UCI_Elo`` de cada partida e
os níveis da Leela e a Luna são livres. Assim a incerteza da calibração entra no erro
da Luna. Uma priori normal fraca (média 2000, desvio 700) só garante que o ótimo exista
com placares extremos. O erro-padrão do modelo vem da inversa da matriz de informação
no ótimo; o relatório traz também o erro agrupado por abertura (sanduíche robusto), que
é o que a parada usa.

Uso::

    python -m rating.regua calibrar --dir rating/regua --partidas 100
    python -m rating.regua medir --dir rating/regua --nome luna-v5-caro-kann \\
        --player luna.player:official_factory --pares 40 --erro 50 --livro caro-kann
    python -m rating.regua estimar --dir rating/regua --nome luna-v5
"""

from __future__ import annotations

import argparse
import json
import math
import time
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from pathlib import Path
from typing import Iterable, Optional

LEVELS = (4, 16)
PRIOR_MEAN, PRIOR_SD = 2000.0, 700.0
START_ELO = {4: 2150, 16: 2300, 128: 2800, 800: 2950}
_K = math.log(10) / 400.0


# ------------------------------------------------------------------ estimativa
def _fit_core(obs: list[tuple[str, Optional[str], float, float]]):
    """Ótimo do Bradley–Terry com priori: (jogadores, índice, Elos, informação)."""
    players = sorted({o[0] for o in obs} | {o[1] for o in obs if o[1]})
    idx = {p: i for i, p in enumerate(players)}
    n = len(players)
    x = [PRIOR_MEAN] * n
    info: list[list[float]] = []
    for _ in range(500):
        grad = [-(xi - PRIOR_MEAN) / PRIOR_SD**2 for xi in x]
        info = [[(1 / PRIOR_SD**2 if i == j else 0.0) for j in range(n)] for i in range(n)]
        for a, b, fixed, s in obs:
            i = idx[a]
            j = idx[b] if b else None
            p = 1 / (1 + math.exp(-_K * (x[i] - (x[j] if j is not None else fixed))))
            w = _K * _K * p * (1 - p)
            grad[i] += _K * (s - p)
            info[i][i] += w
            if j is not None:
                grad[j] -= _K * (s - p)
                info[j][j] += w
                info[i][j] -= w
                info[j][i] -= w
        step = _solve(info, grad)
        step = [max(-200.0, min(200.0, v)) for v in step]  # Newton puro diverge longe do ótimo
        x = [xi + si for xi, si in zip(x, step)]
        if max(abs(v) for v in step) < 1e-6:
            break
    return players, idx, x, info


def fit(obs: Iterable[tuple[str, Optional[str], float, float]]) -> dict[str, tuple[float, float]]:
    """Bradley–Terry conjunto. ``obs`` = (jogador A, jogador B ou None, Elo fixo de B,
    placar de A). Devolve {jogador: (Elo, erro-padrão)}."""
    obs = list(obs)
    players, idx, x, info = _fit_core(obs) if obs else ([], {}, [], [])
    if not players:
        return {}
    cov = _inverse(info)
    return {p: (x[i], math.sqrt(cov[i][i])) for p, i in idx.items()}


def fit_clustered(
    obs: Iterable[tuple[str, Optional[str], float, float]], clusters: Iterable[object]
) -> dict[str, tuple[float, float]]:
    """Como ``fit``, mas com o erro-padrão robusto agrupado (sanduíche de Huber-White,
    com os escores somados dentro de cada grupo; Liang e Zeger 1986, *Biometrika*
    73(1):13-22). Com jogadores quase determinísticos, partidas da mesma abertura não são
    independentes; agrupando por abertura, o erro deixa de ser subestimado."""
    obs, clusters = list(obs), list(clusters)
    if not obs:
        return {}
    players, idx, x, info = _fit_core(obs)
    n = len(players)
    sums: dict[object, list[float]] = {}
    for (a, b, fixed, s), c in zip(obs, clusters):
        i = idx[a]
        j = idx[b] if b else None
        p = 1 / (1 + math.exp(-_K * (x[i] - (x[j] if j is not None else fixed))))
        g = sums.setdefault(c, [0.0] * n)
        g[i] += _K * (s - p)
        if j is not None:
            g[j] -= _K * (s - p)
    meat = [[sum(g[r] * g[c] for g in sums.values()) for c in range(n)] for r in range(n)]
    inv = _inverse(info)
    cov = [
        [
            sum(inv[r][a] * meat[a][b] * inv[b][c] for a in range(n) for b in range(n))
            for c in range(n)
        ]
        for r in range(n)
    ]
    # O sanduíche ignora a priori no "recheio"; nunca fica abaixo do erro do modelo.
    return {p: (x[i], math.sqrt(max(cov[i][i], inv[i][i]))) for p, i in idx.items()}


def clusters_of(rows: Iterable[dict]) -> list[tuple]:
    """Grupo de cada partida para o erro agrupado: a abertura (e o livro), separando a
    calibração (Leela x Stockfish) da medição (Luna x Leela)."""
    out = []
    for r in rows:
        side = "cal" if r["b"].startswith("sf:") else "luna"
        out.append((side, r.get("livro", "misto"), r["opening"]))
    return out


def _solve(a: list[list[float]], b: list[float]) -> list[float]:
    n = len(b)
    m = [row[:] + [b[i]] for i, row in enumerate(a)]
    for c in range(n):
        piv = max(range(c, n), key=lambda r: abs(m[r][c]))
        m[c], m[piv] = m[piv], m[c]
        for r in range(n):
            if r != c:
                f = m[r][c] / m[c][c]
                m[r] = [vr - f * vc for vr, vc in zip(m[r], m[c])]
    return [m[i][n] / m[i][i] for i in range(n)]


def _inverse(a: list[list[float]]) -> list[list[float]]:
    n = len(a)
    cols = [_solve(a, [1.0 if i == j else 0.0 for i in range(n)]) for j in range(n)]
    return [[cols[j][i] for j in range(n)] for i in range(n)]


def observations(rows: Iterable[dict]) -> list[tuple[str, Optional[str], float, float]]:
    out = []
    for r in rows:
        if r["b"].startswith("sf:"):
            out.append((r["a"], None, float(r["sf_elo"]), r["score_a"]))
        else:
            out.append((r["a"], r["b"], 0.0, r["score_a"]))
    return out


def load(path: Path) -> list[dict]:
    """Linhas do log; uma última linha cortada (processo morto ao gravar) é descartada."""
    from luna.storage import read_jsonl

    return read_jsonl(path)


def pair_scores(rows: Iterable[dict]) -> dict[str, list[float]]:
    """Placar médio de cada par completo da Luna, por nível (para conferir o pareamento)."""
    pairs: dict[tuple[str, int], list[float]] = {}
    for r in rows:
        if r["a"] == "luna":
            pairs.setdefault((r["b"], r["pair"]), []).append(r["score_a"])
    out: dict[str, list[float]] = {}
    for (level, _), scores in sorted(pairs.items()):
        if len(scores) == 2:
            out.setdefault(level, []).append(sum(scores) / 2)
    return out


# ------------------------------------------------------------------ partidas
def _play(job: dict) -> dict:
    import chess

    from luna.openings import BOOKS
    from rating.leela_opponent import LeelaOpponent
    from rating.match import play_game
    from rating.player import load_factory
    from rating.stockfish_opponent import StockfishOpponent, TimeControl

    def make(spec: str):
        kind, _, arg = spec.partition(":")
        if kind == "leela":
            return LeelaOpponent(int(arg))
        if kind == "sf":
            return StockfishOpponent(int(arg), time_control=TimeControl.parse("60+0.6"))
        return load_factory(job["factory"])()

    a, b = make(job["a"]), make(job["b"])
    board = chess.Board()
    for uci in BOOKS[job.get("livro", "misto")][job["opening"]]:
        board.push_uci(uci)
    white, black = (a, b) if job["a_white"] else (b, a)
    t0 = time.monotonic()
    try:
        r = play_game(white, black, start_fen=board.fen())
    finally:
        for p in (a, b):
            close = getattr(p, "close", None)
            if callable(close):
                close()
    s_white = {"1-0": 1.0, "0-1": 0.0}.get(r.result, 0.5)
    score_a = s_white if job["a_white"] else 1.0 - s_white
    return {
        **{k: v for k, v in job.items() if k != "factory"},
        "result": r.result,
        "score_a": score_a,
        "termination": r.termination,
        "plies": r.plies,
        "seconds": round(time.monotonic() - t0, 1),
        "pgn": r.pgn,
    }


def _run(jobs_fn, path: Path, workers: int, stop=lambda rows: False) -> None:
    rows = load(path)
    running: dict = {}
    with ProcessPoolExecutor(max_workers=workers) as ex:
        while True:
            if not stop(rows):
                while len(running) < workers:
                    job = jobs_fn(rows, {j["key"] for j in running.values()})
                    if job is None:
                        break
                    running[ex.submit(_play, job)] = job
            if not running:
                return
            done, _ = wait(running, return_when=FIRST_COMPLETED)
            for fut in done:
                job = running.pop(fut)
                try:
                    rec = fut.result()
                except Exception as exc:  # noqa: BLE001
                    print("ERRO", job["key"], repr(exc), flush=True)
                    continue
                with open(path, "a", encoding="utf-8") as fh:
                    fh.write(json.dumps(rec) + "\n")
                rows.append(rec)
                print(
                    time.strftime("%H:%M:%S"),
                    rec["key"],
                    rec["result"],
                    rec["termination"],
                    rec["seconds"],
                    flush=True,
                )


def _sf_elo(level: int, rows: list[dict]) -> int:
    obs = [o for o in observations(rows) if o[0] == f"leela:{level}"]
    if not obs:
        return START_ELO.get(level, 2200)
    est = fit(obs)[f"leela:{level}"][0]
    return int(max(1350, min(3150, round(est / 50) * 50)))


def calibrate(directory: Path, games: int, workers: int, levels=LEVELS) -> None:
    path = directory / "calibracao.jsonl"

    def next_job(rows, running):
        done = {r["key"] for r in rows} | running
        for k in range(games):
            for level in levels:
                key = f"cal-{level}-{k}"
                if key not in done:
                    return {
                        "key": key,
                        "a": f"leela:{level}",
                        "b": f"sf:{_sf_elo(level, rows)}",
                        "sf_elo": _sf_elo(level, rows),
                        "a_white": k % 2 == 0,
                        "opening": (k // 2 * 7 + level) % 40,
                        "livro": "misto",
                    }
        return None

    _run(next_job, path, workers)


def measure(
    directory: Path,
    name: str,
    factory: str,
    pairs: int,
    workers: int,
    target: Optional[float],
    min_pairs: int = 16,
    levels=LEVELS,
    book: str = "caro-kann",
    shuffle_seed: Optional[int] = None,
) -> None:
    """Pares da Luna contra cada nível. O par ``k`` sai da abertura ``k`` do livro (uma
    vez cada; com mais pares que linhas, as aberturas se repetem e, com jogadores quase
    determinísticos, as partidas também). Para quando o erro agrupado por abertura chega
    a ``target``."""
    from luna.openings import BOOKS

    n_lines = len(BOOKS[book])
    path = directory / f"luna-{name}.jsonl"
    cal = load(directory / "calibracao.jsonl")
    old = load(path)
    if old and any(r.get("livro", "misto") != book for r in old):
        raise ValueError(
            f"{path} já tem partidas com outro livro; use outro --nome para o livro {book!r}"
        )

    order = [(k, level) for k in range(pairs) for level in levels]
    if shuffle_seed is not None:
        # níveis intercalados em ordem aleatória (fixa pela semente), para a ordem e a
        # hora das partidas não se confundirem com o nível; cada par fica junto
        import random

        random.Random(shuffle_seed).shuffle(order)

    def next_job(rows, running):
        done = {r["key"] for r in rows} | running
        for k, level in order:
            if True:
                for g in (0, 1):
                    key = f"{level}-{k}-{g}"
                    if key not in done:
                        return {
                            "key": key,
                            "a": "luna",
                            "b": f"leela:{level}",
                            "pair": k,
                            "a_white": g == 0,
                            "opening": k % n_lines,
                            "livro": book,
                            "factory": factory,
                        }
        return None

    def stop(rows):
        if target is None:
            return False
        full = min((len(v) for v in pair_scores(rows).values()), default=0)
        if full < min_pairs:
            return False
        both = cal + rows
        return fit_clustered(observations(both), clusters_of(both))["luna"][1] <= target

    _run(next_job, path, workers, stop)


def report(directory: Path, name: str) -> dict:
    cal = load(directory / "calibracao.jsonl")
    luna = load(directory / f"luna-{name}.jsonl")
    both = cal + luna
    est = fit(observations(both))
    robust = fit_clustered(observations(both), clusters_of(both)) if both else {}
    books = sorted({r.get("livro", "misto") for r in luna})
    out = {
        "nome": name,
        "livro": books[0] if len(books) == 1 else books,
        "jogadores": {
            p: {"elo": round(e), "erro": round(s), "erro_agrupado": round(robust[p][1])}
            for p, (e, s) in est.items()
        },
    }
    placar = {}
    for r in luna:
        d = placar.setdefault(r["b"], {"V": 0, "E": 0, "D": 0})
        d["V" if r["score_a"] == 1 else "E" if r["score_a"] == 0.5 else "D"] += 1
    out["placar_luna"] = placar
    out["pares_completos"] = {k: len(v) for k, v in pair_scores(luna).items()}
    out["calibracao_partidas"] = {
        lv: sum(r["a"] == lv for r in cal) for lv in sorted({r["a"] for r in cal})
    }
    return out


def _levels(text: str) -> tuple[int, ...]:
    return tuple(int(x) for x in text.split(",") if x.strip())


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m rating.regua", description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("calibrar", help="níveis da Leela contra o Stockfish")
    c.add_argument("--dir", type=Path, default=Path("rating/regua"))
    c.add_argument("--partidas", type=int, default=100, help="partidas por nível")
    c.add_argument("--paralelo", type=int, default=4)
    c.add_argument("--niveis", default="4,16", help="nós da Leela, separados por vírgula")
    m = sub.add_parser("medir", help="a Luna contra cada nível, em pares")
    m.add_argument("--dir", type=Path, default=Path("rating/regua"))
    m.add_argument("--nome", required=True)
    m.add_argument("--player", default="luna.player:official_factory")
    m.add_argument("--pares", type=int, default=40, help="máximo de pares por nível")
    m.add_argument(
        "--erro", type=float, default=50.0, help="para com este erro-padrão agrupado por abertura"
    )
    m.add_argument("--livro", default="caro-kann", help="livro de aberturas (luna.openings.BOOKS)")
    m.add_argument("--paralelo", type=int, default=4)
    m.add_argument("--niveis", default="4,16", help="nós da Leela, separados por vírgula")
    m.add_argument("--embaralhar", type=int, default=None, help="semente da ordem dos pares")
    m.add_argument("--min-pares", type=int, default=16)
    e = sub.add_parser("estimar", help="imprime a estimativa")
    e.add_argument("--dir", type=Path, default=Path("rating/regua"))
    e.add_argument("--nome", required=True)
    args = ap.parse_args(argv)
    args.dir.mkdir(parents=True, exist_ok=True)
    if args.cmd == "calibrar":
        calibrate(args.dir, args.partidas, args.paralelo, levels=_levels(args.niveis))
    elif args.cmd == "medir":
        measure(
            args.dir,
            args.nome,
            args.player,
            args.pares,
            args.paralelo,
            args.erro if args.erro > 0 else None,
            min_pairs=args.min_pares,
            levels=_levels(args.niveis),
            book=args.livro,
            shuffle_seed=args.embaralhar,
        )
    print(
        json.dumps(report(args.dir, getattr(args, "nome", "")), ensure_ascii=False, indent=2)
        if args.cmd != "calibrar"
        else json.dumps(
            {
                p: {"elo": round(v[0]), "erro": round(v[1])}
                for p, v in fit(observations(load(args.dir / "calibracao.jsonl"))).items()
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
