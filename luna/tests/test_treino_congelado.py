"""Recomendações da revisão do AG de 2026-11-28, aprovadas pelo Lucas: treino-v5 com
condições congeladas e o que muda na seleção e na variação."""

from luna.evolution import EvolutionConfig, evolve
from luna.match import MatchConfig
from luna.search import SearchConfig
from luna.storage import RunStorage


def _tiny(**kw) -> EvolutionConfig:
    base = dict(
        population=4,
        elite=1,
        games_per_luna=4,
        hall_of_fame=1,
        seed=3,
        boundary_games=0,
        match=MatchConfig(search=SearchConfig(depth=1, quiescence_depth=0), max_plies=20),
    )
    base.update(kw)
    return EvolutionConfig(**base)


# ---------------------------------------------------------- treino congelado


def test_frozen_config_round_trips_without_migrations():
    cfg = EvolutionConfig()
    d = cfg.to_dict()
    assert d["frozen"] is True
    back = EvolutionConfig.from_dict(d)
    assert back == cfg
    # Sem migrações: a escala desligada e a falta de limite de tempo ficam como estão.
    d["match"]["search"].update(schedule=None, time_limit=None, quiescence_depth=4)
    search = EvolutionConfig.from_dict(d).match.search
    assert search.schedule is None and search.time_limit is None
    assert search.quiescence_depth == 4


def test_new_run_saves_code_tag_and_config_in_every_generation(tmp_path):
    run = tmp_path / "treino-x"
    evolve(str(run), 1, _tiny(), workers=1, log=lambda _: None)
    storage = RunStorage(run)
    saved = storage.load_config()
    assert saved["frozen"] is True and saved["run_tag"] == "treino-x" and "code" in saved
    gen1 = storage.load_generation(1)
    assert gen1["config"]["run_tag"] == "treino-x" and "code" in gen1
    assert all(p["id"].startswith("treino-x-g0001-") for p in gen1["population"])
    # Retomar não muda a configuração congelada.
    evolve(str(run), 1, workers=1, log=lambda _: None)
    gen2 = storage.load_generation(2)
    assert gen2["config"] == gen1["config"]
    assert all(p["id"].startswith("treino-x-g0002-") for p in gen2["population"])


# ------------------------------------------------------------- pareamento


def test_training_games_are_paired_with_the_same_opening_and_colors_swapped(tmp_path):
    from luna.evolution import initial_population, play_generation

    cfg = _tiny(hall_of_fame=0)
    records = play_generation(initial_population(cfg), cfg, 1)
    assert cfg.paired and len(records) % 2 == 0
    for first, second in zip(records[0::2], records[1::2]):
        assert (first.white_id, first.black_id) == (second.black_id, second.white_id)
        # Mesma abertura do livro e mesmos lances aleatórios no começo.
        assert first.moves[:3] == second.moves[:3]


def test_old_configs_keep_unpaired_games():
    d = EvolutionConfig().to_dict()
    del d["frozen"], d["paired"]
    assert EvolutionConfig.from_dict(d).paired is False


# ---------------------------------------------------------------- variação


def test_search_gene_ranges_are_wider():
    from luna.genome import GENE_SPECS

    assert GENE_SPECS["quiescence_depth"][:2] == (0.0, 12.0)
    assert GENE_SPECS["check_extension"][:2] == (0.0, 4.0)


def test_reflection_keeps_values_inside_and_off_the_limit():
    from luna.genome import reflect

    assert reflect("check_extension", 5.0) == 3.0  # 1 acima do teto 4 volta 1
    assert reflect("check_extension", -1.0) == 1.0
    assert reflect("pst_weight", 2.5) == 1.5
    assert reflect("pst_weight", 0.7) == 0.7


def test_reflect_mutation_does_not_pile_up_at_the_ceiling():
    import random

    from luna.genome import Genome, mutate

    rng = random.Random(1)
    top = Genome({**Genome.reference().genes, "pst_weight": 2.0})
    clipped = [mutate(top, rng, 1.0, 0.05).genes["pst_weight"] for _ in range(400)]
    reflected = [
        mutate(top, rng, 1.0, 0.05, boundary="reflect").genes["pst_weight"] for _ in range(400)
    ]
    assert sum(v == 2.0 for v in clipped) > 150  # metade das mutações para no teto
    assert sum(v == 2.0 for v in reflected) == 0
    assert all(0.0 <= v <= 2.0 for v in reflected)


def test_integer_genes_have_their_own_rate():
    import random

    from luna.genome import Genome, mutate

    rng = random.Random(2)
    ref = Genome.reference()
    n = 2000
    changed = sum(
        mutate(ref, rng, 0.2, 0.05, integer_rate=0.05).genes["check_extension"] != 1.0
        for _ in range(n)
    )
    assert 0.03 * n < changed < 0.07 * n
    cfg = EvolutionConfig()
    assert cfg.integer_mutation_rate == 0.05 and cfg.mutation_boundary == "reflect"
    d = cfg.to_dict()
    for key in ("frozen", "paired", "integer_mutation_rate", "mutation_boundary"):
        del d[key]
    old = EvolutionConfig.from_dict(d)
    assert old.integer_mutation_rate is None and old.mutation_boundary == "clip"


# ------------------------------------------------------------- desistência


def test_new_trainings_give_no_resign_bonus_old_ones_keep_it():
    from luna.fitness import RESULT_POINTS, resign_bonus_games

    cfg = EvolutionConfig()
    assert cfg.resign_win_points == RESULT_POINTS["win"]
    assert resign_bonus_games(cfg.scale) == 0.0
    d = cfg.to_dict()
    for key in ("frozen", "resign_win_points"):
        del d[key]
    assert EvolutionConfig.from_dict(d).resign_win_points == 6.0


# ------------------------------------------------------------------ elite


def test_fresh_elite_drops_the_audition_games_and_keeps_later_ones(tmp_path):
    run = tmp_path / "run"
    evolve(str(run), 3, _tiny(hall_of_fame=0), workers=1, log=lambda _: None)
    storage = RunStorage(run)
    gen2, gen3 = storage.load_generation(2), storage.load_generation(3)
    # Geração 2: a cópia da elite acabou de entrar e só tem as 4 partidas novas.
    (copy2,) = [p for p in gen2["population"] if len(p["parents"]) == 1]
    assert copy2["stats"]["games"] == 4
    # Geração 3: se a mesma Luna continuou na elite, soma as da geração 2 (8); se outra
    # entrou, também começa só com as 4 novas.
    (copy3,) = [p for p in gen3["population"] if len(p["parents"]) == 1]
    stayed = copy3["parents"][0] == copy2["id"]
    assert copy3["stats"]["games"] == (8 if stayed else 4)


def test_old_configs_keep_the_full_elite_carry():
    d = EvolutionConfig().to_dict()
    del d["frozen"], d["elite_fresh"]
    assert EvolutionConfig.from_dict(d).elite_fresh is False


# --------------------------------------------- hash de árvore do código (2026-12-02)


def test_resume_refuses_a_frozen_run_when_the_code_tree_changed(tmp_path, monkeypatch):
    import pytest

    import luna.evolution as evolution

    trees = {"formato": 2, "luna": "a" * 64, "chess_engine": "b" * 64, "modificado": False}
    monkeypatch.setattr(evolution, "code_trees", lambda: dict(trees))
    run = tmp_path / "treino-y"
    evolve(str(run), 1, _tiny(), workers=1, log=lambda _: None)
    assert RunStorage(run).load_config()["code_trees"]["luna"] == "a" * 64
    # Um commit só de documentação muda o SHA, mas não as árvores: retoma normalmente.
    monkeypatch.setattr(evolution, "code_version", lambda: "outro-sha")
    evolve(str(run), 1, workers=1, log=lambda _: None)
    # Código do jogo diferente: erro.
    trees["chess_engine"] = "c" * 64
    with pytest.raises(RuntimeError):
        evolve(str(run), 1, workers=1, log=lambda _: None)


# ------------------------------------- hash do código sem versões e testes (2026-12-10)


def test_code_trees_ignore_saved_versions_and_tests():
    """Promover uma versão (um JSON em luna/versions) ou mudar um teste não muda o hash
    do código, só os arquivos que definem o jogo."""
    from luna.evolution import CODE_EXCLUDED, code_trees

    t = code_trees()
    if t is None:  # fora de um repositório git
        return
    assert t["formato"] == 2 and len(t["luna"]) == 64
    assert "luna/versions/" in CODE_EXCLUDED and "luna/tests/" in CODE_EXCLUDED


def test_resume_refuses_a_frozen_run_without_code_hash(tmp_path, monkeypatch):
    import pytest

    import luna.evolution as evolution
    from luna.evolution import check_code_trees

    with pytest.raises(RuntimeError, match="não tem o hash"):
        check_code_trees(None, "teste")
    monkeypatch.setattr(evolution, "code_trees", lambda: None)
    with pytest.raises(RuntimeError, match="não foi possível"):
        check_code_trees({"formato": 2, "luna": "a", "chess_engine": "b"}, "teste")


def test_old_records_are_checked_against_the_whole_tree(monkeypatch):
    """Registros de antes de 2026-12-10 (sem ``formato``) guardam o hash da árvore inteira."""
    import pytest

    import luna.evolution as evolution
    from luna.evolution import check_code_trees

    monkeypatch.setattr(
        evolution,
        "code_trees",
        lambda: {"formato": 2, "luna": "x", "chess_engine": "y", "modificado": False},
    )
    monkeypatch.setattr(
        evolution, "_legacy_trees", lambda root: {"luna": "a" * 40, "chess_engine": "b" * 40}
    )
    assert check_code_trees({"luna": "a" * 40, "chess_engine": "b" * 40}, "teste")["luna"] == "x"
    with pytest.raises(RuntimeError):
        check_code_trees({"luna": "c" * 40, "chess_engine": "b" * 40}, "teste")
