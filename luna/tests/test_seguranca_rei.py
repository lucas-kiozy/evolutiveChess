"""Genes fixos ``castle_rights`` e ``king_center`` e as candidatas luna-v6.3* (investigação da
dama e do rei, 2026-12-16)."""

import random

from luna.adapters import new_game
from luna.evaluation import evaluate
from luna.genome import FIXED_GENE_NAMES, GENE_NAMES, Genome, crossover, mutate
from luna.search import INF, SearchConfig, Searcher
from luna.versions import load_version


def _state(sans: str, backend: str = "chess_engine"):
    state = new_game(backend, None)
    for san in sans.split():
        move = next(m for m in state.legal_moves() if state.san(m) == san)
        state.push(move)
    return state


def test_new_genes_are_fixed_and_zero_in_old_versions():
    for name in ("castle_rights", "king_center"):
        assert name in FIXED_GENE_NAMES and name not in GENE_NAMES
        assert load_version("luna-v6.2").genome.genes[name] == 0.0
    a = Genome({**Genome.reference().genes, "castle_rights": 10.0, "king_center": 40.0}, id="a")
    rng = random.Random(3)
    assert crossover(a, Genome.reference("b"), rng).genes["king_center"] == 40.0
    assert mutate(a, rng, rate=1.0, scale=0.5).genes["castle_rights"] == 10.0


def test_candidates_differ_from_v62_only_where_intended():
    v62 = load_version("luna-v6.2").genome.genes

    def diff(name):
        g = load_version(name).genome.genes
        return {k for k in g if g[k] != v62[k]}

    assert diff("luna-v6.3-dama") == {"queen"}
    assert diff("luna-v6.3-rei") == {"castle_rights", "king_center"}
    assert diff("luna-v6.3") == {"queen", "castle_rights", "king_center"}


def test_castling_rights_in_both_backends():
    for backend in ("chess_engine", "python-chess"):
        s = _state("e4 e5 Nf3 Nc6 Bc4 Bc5 Ke2", backend)
        assert s.castling_rights(True) == 0 and s.castling_rights(False) == 2
        s = _state("e4 e5 Nf3 Nc6 Bc4 Bc5 Rg1", backend)
        assert s.castling_rights(True) == 1


def test_king_walk_costs_more_than_castling():
    rei = load_version("luna-v6.3-rei").genome
    v62 = load_version("luna-v6.2").genome
    base = "e4 e5 Nf3 Nc6 Bc4 Bc5 "

    def after(genome, move):  # do ponto de vista de quem acabou de jogar
        return -evaluate(_state(base + move), genome)

    gap_old = after(v62, "O-O") - after(v62, "Ke2")
    gap_new = after(rei, "O-O") - after(rei, "Ke2")
    assert gap_new >= gap_old + 35  # o rei no centro perde king_center (40)
    for backend in ("chess_engine", "python-chess"):  # caminho rápido = caminho genérico
        s = _state(base + "Ke2", backend)
        assert abs(evaluate(s, rei) - evaluate(_state(base + "Ke2"), rei)) < 1e-6


def test_rei_candidate_ranks_castling_higher_in_italian():
    """1.e4 e5 2.Nf3 Nc6 3.Bc4 Bc5 4.d3 Nf6: na profundidade 3 o roque é o 7º lance da v6.2 e
    o 2º da luna-v6.3-rei."""

    def rank(name):
        s = Searcher(load_version(name).genome, SearchConfig(depth=3, null_move=True))
        state = _state("e4 e5 Nf3 Nc6 Bc4 Bc5 d3 Nf6")
        scores = []
        for m in state.legal_moves():
            san = state.san(m)
            state.push(m)
            scores.append((-s._negamax(state, 2, -INF, INF, 1, s.check_extensions), san))
            state.pop()
        scores.sort(reverse=True)
        return [san for _, san in scores].index("O-O") + 1

    assert rank("luna-v6.3-rei") <= 2 < rank("luna-v6.2")
