"""Gene fixo ``turn_bonus`` (bônus de vez de jogar) e a luna-v6.1 (revisão da abertura de
2026-12-14)."""

import random

from luna.adapters import new_game
from luna.evaluation import evaluate
from luna.genome import FIXED_GENE_NAMES, GENE_NAMES, Genome, crossover, mutate
from luna.search import SearchConfig, Searcher
from luna.spsa import from_u, to_u
from luna.versions import load_version


def _state(sans: str):
    state = new_game("chess_engine", None)
    for san in sans.split():
        state._board.push_san(san)
    return state


def test_old_versions_get_zero_turn_bonus():
    v6 = load_version("luna-v6").genome
    assert "turn_bonus" not in GENE_NAMES and "turn_bonus" in FIXED_GENE_NAMES
    assert v6.genes["turn_bonus"] == 0.0
    assert load_version("luna-v6.1").genome.genes["turn_bonus"] == 15.0


def test_v61_differs_from_v6_only_in_turn_bonus():
    v6, v61 = load_version("luna-v6").genome.genes, load_version("luna-v6.1").genome.genes
    assert {k for k in v6 if v6[k] != v61[k]} == {"turn_bonus"}


def test_turn_bonus_is_added_for_the_side_to_move():
    base = load_version("luna-v6").genome
    bonus = Genome({**base.genes, "turn_bonus": 15.0})
    for sans in ("", "e4", "e4 c6 d4", "e4 c6 d4 d5 Nc3 dxe4 Nxe4"):
        state = _state(sans)
        assert evaluate(state, bonus) == evaluate(state, base) + 15.0


def test_turn_bonus_is_fixed_under_crossover_mutation_and_spsa():
    a = Genome({**Genome.reference().genes, "turn_bonus": 15.0}, id="a")
    b = Genome.reference("b")
    rng = random.Random(1)
    assert crossover(a, b, rng).genes["turn_bonus"] == 15.0
    assert mutate(a, rng, rate=1.0, scale=0.5).genes["turn_bonus"] == 15.0
    assert from_u(to_u(a.genes), a.genes)["turn_bonus"] == 15.0
    # O sorteio do cruzamento não muda com o gene fixo (treinos antigos se reproduzem).
    r1, r2 = random.Random(7), random.Random(7)
    crossover(a, b, r1)
    crossover(Genome.reference("a"), b, r2)
    assert r1.random() == r2.random()


def test_v61_no_longer_plays_early_queen_check():
    """1.d4 c6 2.c4: na profundidade 4 a luna-v6 joga 2...Qa5+ e a v6.1 joga 2...d5."""

    def best(name):
        searcher = Searcher(load_version(name).genome, SearchConfig(depth=4, null_move=True))
        state = _state("d4 c6 c4")
        return state.san(searcher.choose_move(state))

    assert best("luna-v6") == "Qa5+"
    assert best("luna-v6.1") == "d5"


def test_turn_bonus_until_limits_the_bonus_to_the_opening():
    base = load_version("luna-v6").genome
    v62 = load_version("luna-v6.2").genome
    assert v62.genes["turn_bonus"] == 15.0 and v62.genes["turn_bonus_until"] == 10.0
    assert load_version("luna-v6.1").genome.genes["turn_bonus_until"] == 0.0  # sempre
    opening = _state("e4 c6 d4")
    assert evaluate(opening, v62) == evaluate(opening, base) + 15.0
    late = new_game(
        "chess_engine", "r1bq1rk1/pp2bppp/2n1pn2/3p4/3P4/2NBPN2/PP3PPP/R2Q1RK1 w - - 0 11"
    )
    assert evaluate(late, v62) == evaluate(late, base)
    at_limit = new_game(
        "chess_engine", "r1bq1rk1/pp2bppp/2n1pn2/3p4/3P4/2NBPN2/PP3PPP/R2Q1RK1 w - - 0 10"
    )
    assert evaluate(at_limit, v62) == evaluate(at_limit, base) + 15.0


def test_v62_no_longer_plays_early_queen_check():
    searcher = Searcher(load_version("luna-v6.2").genome, SearchConfig(depth=4, null_move=True))
    state = _state("d4 c6 c4")
    assert state.san(searcher.choose_move(state)) == "d5"
