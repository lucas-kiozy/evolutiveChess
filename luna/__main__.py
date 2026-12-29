"""Linha de comando da Luna.

Exemplos::

    python -m luna train --run-dir luna/runs/default --generations 10 --population 16
    python -m luna train --run-dir luna/runs/default --generations 10   # retoma
    python -m luna show --run-dir luna/runs/default
    python -m luna export --run-dir luna/runs/default --name luna-v1   # salva a melhor como versão
    python -m luna versions                                            # lista as versões salvas
    python -m luna promote --run-dir luna/runs/default --name luna-v3  # um teste da catraca
    python -m luna catraca --candidate cand.json --name luna-v6 --etapa1 treino \\
        --out desafios/luna-v6                                         # catraca em duas etapas
"""

from __future__ import annotations

import argparse
import json
from dataclasses import replace

from luna.evolution import TRAINING_NODE_LIMIT, EvolutionConfig, evolve
from luna.genome import Genome
from luna.match import MatchConfig
from luna.promotion import OFFICIAL_MOVE_TIME
from luna.search import MOVE_TIME_LIMIT, SearchConfig
from luna.storage import RunStorage


def _parse_schedule(text: str) -> tuple[tuple[int, int], ...] | None:
    """'1:2,11:3,21:4' -> ((1, 2), (11, 3), (21, 4)); vazio -> None."""
    if not text.strip():
        return None
    pairs = [part.split(":") for part in text.split(",")]
    return tuple(sorted((int(m), int(d)) for m, d in pairs))


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="luna", description="Luna: IA de xadrez evolutiva")
    sub = parser.add_subparsers(dest="command", required=True)

    t = sub.add_parser(
        "train",
        help="treina (ou retoma) uma população pelo algoritmo genético "
        "(arquivado em 2026-12-10; os pesos agora usam o SPSA)",
    )
    t.add_argument("--run-dir", default="luna/runs/default")
    t.add_argument("--generations", type=int, default=10)
    t.add_argument("--population", type=int, default=16)
    t.add_argument("--elite", type=int, default=2)
    t.add_argument("--games-per-luna", type=int, default=18)
    t.add_argument("--hall-of-fame", type=int, default=2, help="campeãs passadas por Luna")
    t.add_argument("--mutation-rate", type=float, default=0.2)
    t.add_argument("--mutation-scale", type=float, default=0.05)
    t.add_argument("--depth", type=int, default=2)
    t.add_argument(
        "--schedule",
        default="1:2,11:3,30:4,46:5",
        help="profundidade por lance, 'lance:profundidade,...'; vazio usa --depth e a janela",
    )
    t.add_argument(
        "--time-limit",
        type=float,
        default=0.0,
        help=f"segundos por lance; 0 desliga (treinos até o v4 usavam {MOVE_TIME_LIMIT:g})",
    )
    t.add_argument(
        "--node-limit",
        type=int,
        default=TRAINING_NODE_LIMIT,
        help="nós por lance (reproduzível em qualquer máquina); 0 desliga",
    )
    t.add_argument("--run-tag", default="", help="prefixo dos ids; padrão: o nome do --run-dir")
    t.add_argument("--deep-depth", type=int, default=0, help="profundidade na janela; 0 desliga")
    t.add_argument("--deep-from", type=int, default=8, help="primeiro lance da janela funda")
    t.add_argument("--deep-to", type=int, default=12, help="último lance da janela funda")
    t.add_argument("--ranking", choices=["bradley_terry", "regua"], default="bradley_terry")
    t.add_argument("--boundary-games", type=int, default=8, help="extras na fronteira da elite")
    t.add_argument("--quiescence-depth", type=int, help="fixa a quiescência (padrão: gene)")
    t.add_argument("--noise", type=float, default=5.0)
    t.add_argument("--contempt", type=float, help="fixa o contempt (padrão: gene)")
    t.add_argument("--max-plies", type=int, default=200)
    t.add_argument("--opening-plies", type=int, default=2)
    t.add_argument("--backend", choices=["chess_engine", "python-chess"], default="chess_engine")
    t.add_argument("--workers", type=int, default=0, help="0 = número de CPUs")
    t.add_argument("--seed", type=int, default=42)
    t.add_argument(
        "--resign-win-points",
        type=float,
        default=5.0,
        help="régua da vitória por desistência (5 = sem bônus; treinos até o v4 usavam 6)",
    )
    t.add_argument(
        "--resign-moves", type=int, default=3, help="lances perdidos seguidos; 0 desliga"
    )
    t.add_argument("--resign-score", type=float, default=-1000.0, help="centipeões")

    s = sub.add_parser("show", help="mostra o histórico e o melhor genoma")
    s.add_argument("--run-dir", default="luna/runs/default")

    e = sub.add_parser("export", help="salva a melhor Luna de uma geração como versão nomeada")
    e.add_argument("--run-dir", default="luna/runs/default")
    e.add_argument("--name", help="padrão: luna-gNNNN")
    e.add_argument("--generation", type=int, help="padrão: a última avaliada")
    e.add_argument("--notes", default="")
    e.add_argument("--overwrite", action="store_true")

    sub.add_parser("versions", help="lista as versões salvas em luna/versions/")

    p = sub.add_parser(
        "promote", help="match da candidata contra a Luna oficial; ela só vira oficial se vencer"
    )
    p.add_argument("--candidate", help="versão candidata (nome ou caminho)")
    p.add_argument("--run-dir", help="ou: a melhor Luna de uma geração deste treino")
    p.add_argument("--generation", type=int, help="padrão: a última avaliada")
    p.add_argument("--name", help="nome da versão salva em luna/versions se for promovida")
    p.add_argument("--notes", default="")
    p.add_argument("--official", help="padrão: a de luna/versions/oficial.txt")
    p.add_argument(
        "--depth", type=int, help="profundidade fixa (padrão: 2/4/5 por lance, OFFICIAL_SCHEDULE)"
    )
    p.add_argument(
        "--time-limit",
        type=float,
        default=OFFICIAL_MOVE_TIME,
        help="teto normal por lance, com o orçamento de tempo; 0 desliga",
    )
    p.add_argument("--elo1", type=float, default=30.0, help="H1 do teste sequencial, em Elo")
    p.add_argument("--max-games", type=int, default=2000)
    p.add_argument("--random-plies", type=int, default=2, help="lances aleatórios após o livro")
    p.add_argument("--workers", type=int, default=0, help="0 = número de CPUs")
    p.add_argument(
        "--seed", help="semente fixa; padrão: a do desafio (nomes da candidata e da oficial)"
    )
    p.add_argument("--out", help="pasta para gravar os pares e retomar o desafio de lá")
    p.add_argument("--offset", type=int, default=0, help="primeiro índice de par")
    p.add_argument("--sem-confirmacao", action="store_true", help="H1 promove sem o segundo teste")
    p.add_argument(
        "--fixo",
        action="store_true",
        help="joga exatamente --max-games, sem parar pelo teste e sem promover (pré-seleção)",
    )
    p.add_argument("--report", help="JSON com o resultado e as partidas do match")
    p.add_argument("--elo0", type=float, default=0.0, help="H0 do teste sequencial, em Elo")
    _common_test_args(p)
    p.add_argument(
        "--busca",
        help="busca dos dois lados: treino, oficial, tempo:S, nos:N ou config.json (padrão: oficial)",
    )
    p.add_argument(
        "--busca-candidata",
        help="busca só da candidata (para comparar buscas com o mesmo genoma)",
    )

    c = sub.add_parser(
        "catraca",
        help="catraca em duas etapas (protocolo de 2026-12-02): rápida e depois oficial",
    )
    c.add_argument("--candidate", help="versão candidata (nome ou caminho)")
    c.add_argument("--run-dir", help="ou: a melhor Luna de uma geração deste treino")
    c.add_argument("--generation", type=int, help="padrão: a última avaliada")
    c.add_argument("--name", help="nome da versão salva em luna/versions se for promovida")
    c.add_argument("--notes", default="")
    c.add_argument("--official", help="padrão: a de luna/versions/oficial.txt")
    c.add_argument(
        "--etapa1",
        required=True,
        help="busca da etapa rápida: treino (pesos da avaliação), tempo:3 (genes de busca) "
        "ou um config.json de treino",
    )
    c.add_argument("--workers", type=int, default=0, help="0 = número de CPUs")
    c.add_argument("--seed", help="semente fixa; padrão: a do desafio")
    c.add_argument("--out", required=True, help="pasta dos pares e do resultado (retomável)")
    _common_test_args(c)

    sp = sub.add_parser(
        "spsa",
        help="SPSA nos 19 pesos contínuos (parâmetros pré-registrados em docs/SPSA.md)",
    )
    sp.add_argument("--out", required=True, help="pasta do SPSA (retomável)")
    sp.add_argument(
        "--base", default=None, help="versão de partida (só no início; padrão: a oficial)"
    )
    sp.add_argument("--seed", default="spsa1-2026-12-05", help="semente (só no início)")
    sp.add_argument("--workers", type=int, default=0, help="0 = número de CPUs")
    sp.add_argument("--horas", type=float, help="encerra o bloco depois de tantas horas")
    sp.add_argument("--status", action="store_true", help="mostra o estado sem jogar")

    args = parser.parse_args(argv)
    if args.command == "spsa":
        _spsa(args)
        return
    if args.command == "export":
        from luna.versions import export_version

        path = export_version(
            args.run_dir, args.name, args.generation, args.notes, overwrite=args.overwrite
        )
        print(f"Versão salva em {path}")
        return
    if args.command == "promote":
        _promote(args)
        return
    if args.command == "catraca":
        _ratchet(args)
        return
    if args.command == "versions":
        from luna.versions import list_versions

        for v in list_versions():
            src = v.source
            print(
                f"{v.name}: geração {src.get('generation')} de {src.get('run_dir')} ({v.created})"
            )
        return
    if args.command == "train":
        print(
            "Aviso: o algoritmo genético está arquivado desde 2026-12-10 (docs/STATUS.md); "
            "os pesos agora são ajustados por SPSA (python -m luna spsa)."
        )
        config = EvolutionConfig(
            population=args.population,
            elite=args.elite,
            games_per_luna=args.games_per_luna,
            hall_of_fame=args.hall_of_fame,
            mutation_rate=args.mutation_rate,
            mutation_scale=args.mutation_scale,
            ranking=args.ranking,
            boundary_games=args.boundary_games,
            workers=args.workers,
            seed=args.seed,
            resign_win_points=args.resign_win_points,
            run_tag=args.run_tag,
            match=MatchConfig(
                search=SearchConfig(
                    depth=args.depth,
                    quiescence_depth=args.quiescence_depth,
                    noise=args.noise,
                    contempt=args.contempt,
                    deep_depth=args.deep_depth or None,
                    schedule=_parse_schedule(args.schedule),
                    time_limit=args.time_limit or None,
                    node_limit=args.node_limit or None,
                    deep_from_move=args.deep_from,
                    deep_to_move=args.deep_to,
                ),
                max_plies=args.max_plies,
                random_opening_plies=args.opening_plies,
                backend=args.backend,
                resign_score=args.resign_score,
                resign_moves=args.resign_moves,
            ),
        )
        evolve(args.run_dir, args.generations, config, workers=args.workers)
    else:
        storage = RunStorage(args.run_dir)
        for row in storage.history():
            print(json.dumps(row, ensure_ascii=False))
        best = storage.load_best()
        if best:
            print("Melhor genoma:", json.dumps(best.to_dict(), ensure_ascii=False, indent=2))


def _common_test_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("--livro", default="caro-kann", help="livro de aberturas (luna.openings)")
    p.add_argument(
        "--sem-adjudicacao",
        action="store_true",
        help="empate no limite de meios-lances, sem adjudicar pelo material",
    )


def _same_genome(a, b) -> bool:
    return a.genes == b.genes and a.ampla == b.ampla


def _load_challenge(args: argparse.Namespace):
    """(versão candidata, versão oficial, já salva em luna/versions)."""
    from luna import versions as v

    official = v.load_version(args.official or v.official_name())
    if bool(args.candidate) == bool(args.run_dir):
        raise SystemExit("Use --candidate ou --run-dir (um dos dois).")
    if args.candidate:
        candidate = v.load_version(args.candidate)
        candidate.name = args.name or candidate.name
    else:
        if not args.name:
            raise SystemExit("Com --run-dir, dê o nome da versão nova em --name.")
        candidate = v.version_from_run(args.run_dir, args.name, args.generation, args.notes)
    # A candidata precisa estar em luna/versions para virar oficial. Se ela vem de um
    # treino ou de um arquivo de fora, é salva lá depois da promoção; o nome é
    # conferido antes do match para não perder horas de partidas num conflito.
    stored = v.version_path(candidate.name)
    genome = candidate.genome
    already_stored = stored.exists() and _same_genome(v.load_version(stored).genome, genome)
    if stored.exists() and not already_stored:
        raise SystemExit(f"Já existe outra versão chamada {candidate.name}; use --name.")
    return candidate, official, already_stored


def _adjudicate(args: argparse.Namespace):
    from luna.promotion import ADJUDICATE_MATERIAL

    return None if args.sem_adjudicacao else ADJUDICATE_MATERIAL


def _promote(args: argparse.Namespace) -> None:
    from luna import versions as v
    from luna.promotion import PromotionConfig, parse_search, run_promotion_match

    candidate, official, already_stored = _load_challenge(args)
    config = PromotionConfig(
        elo0=args.elo0,
        elo1=args.elo1,
        max_games=args.max_games,
        depth=args.depth,
        time_limit=args.time_limit or None,
        random_plies=args.random_plies,
        seed=args.seed,
        confirm=not args.sem_confirmacao,
        sequential=not args.fixo,
        offset=args.offset,
        out_dir=args.out,
        book=args.livro,
        search=parse_search(args.busca) if args.busca else None,
        candidate_search=parse_search(args.busca_candidata) if args.busca_candidata else None,
        adjudicate_material=_adjudicate(args),
    )
    depth = args.depth if args.depth is not None else "2/4/5 por lance"
    limit = f", até {args.time_limit:g} s por lance" if args.time_limit else ""
    print(
        f"Candidata {candidate.name} contra a oficial {official.name}, profundidade {depth}{limit}"
    )
    cand_genome = replace(candidate.genome, id=candidate.name)
    off_genome = replace(official.genome, id=official.name)
    result = run_promotion_match(cand_genome, off_genome, config, workers=args.workers)
    summary = result.to_dict()
    if args.report:
        with open(args.report, "w", encoding="utf-8") as fh:
            json.dump(result.to_dict(with_games=True), fh, ensure_ascii=False, indent=1)
    if args.fixo:
        print(
            f"Pré-seleção: {result.score:.1%} em {result.games} partidas, "
            f"Elo {result.elo:+.0f} ± {result.elo_error:.0f} (sem promoção)."
        )
        return
    if not result.promoted:
        print(
            f"Não promovida ({result.decision}): {result.score:.1%} em {result.games} partidas, "
            f"Elo {result.elo:+.0f} ± {result.elo_error:.0f}. A oficial continua {official.name}."
        )
        return
    if not already_stored:
        candidate.source["promotion"] = summary
        v.save_version(candidate)
    v.set_official(candidate.name)
    print(
        f"Promovida: {candidate.name} fez {result.score:.1%} em {result.games} partidas "
        f"(Elo {result.elo:+.0f} ± {result.elo_error:.0f}) e agora é a Luna oficial."
    )


def _spsa(args: argparse.Namespace) -> None:
    from pathlib import Path

    from luna import versions as v
    from luna.spsa import SPSAConfig, run_spsa, status

    if args.status:
        print(json.dumps(status(args.out), indent=2, ensure_ascii=False))
        return
    started = (Path(args.out) / "config.json").exists()
    cfg = None if started else SPSAConfig(base=args.base or v.official_name(), seed=args.seed)
    state = run_spsa(args.out, cfg, workers=args.workers, hours=args.horas)
    print(f"SPSA {state['status']}: {state['atualizacoes']} atualizações, {state['pares']} pares")


def _ratchet(args: argparse.Namespace) -> None:
    from luna import versions as v
    from luna.promotion import parse_search, run_ratchet

    candidate, official, already_stored = _load_challenge(args)
    print(f"Catraca em duas etapas: {candidate.name} contra a oficial {official.name}")
    summary = run_ratchet(
        replace(candidate.genome, id=candidate.name),
        replace(official.genome, id=official.name),
        parse_search(args.etapa1),
        workers=args.workers,
        seed=args.seed,
        out_dir=args.out,
        book=args.livro,
        adjudicate_material=_adjudicate(args),
    )
    e1, e2 = summary["etapa1"], summary["etapa2"]
    print(f"Etapa rápida: {e1['decision']}, Elo {e1['elo']:+.0f} ± {e1['elo_error']:.0f}")
    if e2 is not None:
        print(f"Etapa oficial: {e2['decision']}, Elo {e2['elo']:+.0f} ± {e2['elo_error']:.0f}")
    if not summary["promoted"]:
        print(f"Não promovida. A oficial continua {official.name}.")
        return
    if not already_stored:
        candidate.source["promotion"] = summary
        v.save_version(candidate)
    v.set_official(candidate.name)
    print(f"Promovida: {candidate.name} agora é a Luna oficial.")


if __name__ == "__main__":
    main()
