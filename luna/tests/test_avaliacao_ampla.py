"""Avaliação ampla (ataque ao rei, ameaças, pesos por fase) e resgate na raiz."""

import json
import random
from dataclasses import replace
from pathlib import Path

import pytest

from luna.adapters import new_game
from luna.avaliacao_ampla import PESOS, TABELAS, Pesos, avalia
from luna.evaluation import evaluate
from luna.evolution import EvolutionConfig, next_population
from luna.genome import Genome, crossover, exige_so_genes, mutate
from luna.promotion import official_search
from luna.search import MATE_SCORE, Searcher
from luna.versions import load_version

FENS = json.loads(
    (Path(__file__).parents[2] / "tools" / "bench_busca_posicoes.json").read_text(encoding="utf-8")
)["fens"]
REI_EXPOSTO = "r1b2b1r/p1q5/2p1pkB1/1p4p1/8/2P1Q3/PP6/2KR2R1 b - - 0 22"


def pesos_sorteados(seed=3):
    rng = random.Random(seed)
    return {n: round(rng.uniform(-60, 60), 1) for n in PESOS}


def genoma(ampla):
    return replace(load_version("luna-v8").genome, ampla=ampla)


def espelha(fen):
    pecas, vez, roque, ep, *resto = fen.split()
    pecas = "/".join(reversed(pecas.split("/"))).swapcase()
    roque = "".join(sorted(roque.swapcase())) if roque != "-" else "-"
    ep = ep if ep == "-" else ep[0] + {"3": "6", "6": "3"}[ep[1]]
    return " ".join([pecas, "b" if vez == "w" else "w", roque, ep, *resto])


@pytest.mark.parametrize("fen", [*FENS, REI_EXPOSTO])
def test_simetria_de_cores_e_backends(fen):
    g = genoma(pesos_sorteados())
    nota = evaluate(new_game("chess_engine", fen), g)
    assert evaluate(new_game("chess_engine", espelha(fen)), g) == pytest.approx(nota)
    pytest.importorskip("chess")
    assert evaluate(new_game("python-chess", fen), g) == pytest.approx(nota)


def test_correcoes_por_casa():
    """Somam à tabela da peça na casa certa, com o sinal certo, e sem elas nada muda."""
    rng = random.Random(4)
    sem = pesos_sorteados()
    zero = {n: [0.0] * 64 for n in TABELAS}
    casas = {n: [round(rng.uniform(-60, 60), 1) for _ in range(64)] for n in TABELAS}
    for fen in FENS[:10]:
        st = new_game("chess_engine", fen)
        assert evaluate(st, genoma({**sem, **zero})) == evaluate(st, genoma(sem))
        espelho = evaluate(new_game("chess_engine", espelha(fen)), genoma({**sem, **casas}))
        assert espelho == pytest.approx(evaluate(st, genoma({**sem, **casas})))
    st = new_game("chess_engine", "4k3/8/8/8/3n4/8/8/RN2K3 w - - 0 1")
    so = {n: [0.0] * 64 for n in TABELAS}
    so["casas_cavalo_mj"][1] = so["casas_cavalo_f"][1] = 30.0  # b1, do cavalo branco
    so["casas_cavalo_mj"][35] = so["casas_cavalo_f"][35] = 7.0  # d5 = d4 visto pelas pretas
    dif = evaluate(st, genoma({**sem, **so})) - evaluate(st, genoma(sem))
    assert dif == pytest.approx(23.0)
    with pytest.raises(ValueError, match="64 valores"):
        Pesos({"casas_rei_f": [1.0]})


def test_nota_e_linear_nos_pesos():
    a, b = pesos_sorteados(1), pesos_sorteados(2)
    soma = {n: a[n] + 2 * b[n] for n in PESOS}
    for fen in FENS[:10]:
        st = new_game("chess_engine", fen)
        x, y, z = (avalia(st.board_squares(), st.white_to_move, Pesos(w)) for w in (a, b, soma))
        assert z == pytest.approx(x + 2 * y)


def _so(termo, fen):
    st = new_game("chess_engine", fen)
    return avalia(st.board_squares(), st.white_to_move, Pesos({termo: 1.0}))


@pytest.mark.parametrize(
    "termo, fen, esperado",
    [
        ("xeque_dama", "6k1/5pp1/8/8/Q7/8/8/1K6 w - - 0 1", 1),  # Da8+ ou De8+
        ("xeque_dama", "6k1/5pp1/8/7Q/8/8/8/K7 w - - 0 1", 0),  # h7 e h8: o rei captura
        ("xeque_dama", "6k1/5pp1/8/7Q/8/3B4/8/K7 w - - 0 1", 1),  # Dh7+ com apoio do bispo
        # Sem dama, nem xeque nem ataque contam
        ("xeque_torre", "6k1/5pp1/8/8/R7/8/8/1K6 w - - 0 1", 0),
        ("xeque_torre", "6k1/5pp1/8/8/R7/8/3Q4/K7 w - - 0 1", 1),
        ("xeque_cavalo", "6k1/5pp1/8/3N4/8/8/Q7/K7 w - - 0 1", 1),  # Ce7+
        ("xeque_cavalo", "6k1/3n1pp1/8/3N4/3q4/8/8/K7 w - - 0 1", 0),  # sem dama branca
        ("rei_escudo", "6k1/5ppp/8/8/8/8/Q7/K7 w - - 0 1", 3),
        ("rei_coluna", "6k1/5p2/8/8/8/8/Q7/K7 w - - 0 1", 2),  # g e h sem peão preto
        ("menor_por_peao_vez", "4k3/8/8/3p4/4N3/8/8/4K3 w - - 0 1", 1),
        ("menor_por_peao_espera", "4k3/8/8/3p4/4N3/8/8/4K3 b - - 0 1", 1),
        ("peao_pendurado_vez", "4k3/8/8/3p4/8/8/8/3RK3 b - - 0 1", -1),
        ("isolado_f", "4k3/8/8/8/8/8/P1P5/4K3 w - - 0 1", 2),
        ("atrasado_f", "4k3/8/8/8/2P5/1P6/8/4K3 w - - 0 1", 1),
        ("dobrado_f", "4k3/8/8/8/2P5/2P5/8/4K3 w - - 0 1", 2),
        ("passado4_f", "4k3/8/8/2P5/8/8/8/4K3 w - - 0 1", 1),
        ("passado4_f", "4k3/3p4/8/2P5/8/8/8/4K3 w - - 0 1", 0),
        ("passado_livre_f", "4k3/8/8/2P5/8/8/8/4K3 w - - 0 1", 3),
        ("vez_f", "4k3/8/8/8/8/8/8/4K3 b - - 0 1", -1),
    ],
)
def test_termos(termo, fen, esperado):
    assert _so(termo, fen) == pytest.approx(esperado)


def test_peso_desconhecido_da_erro():
    with pytest.raises(ValueError, match="desconhecidos"):
        Pesos({"rei_ataqe": 1.0})


def test_genoma_leva_a_avaliacao_ampla():
    g = genoma(pesos_sorteados())
    assert Genome.from_dict(json.loads(json.dumps(g.to_dict()))).ampla == g.ampla
    rng = random.Random(0)
    assert crossover(g, load_version("luna-v8").genome, rng).ampla == g.ampla
    assert mutate(g, rng, 0.5, 0.1).ampla == g.ampla
    assert "ampla" not in load_version("luna-v8").genome.to_dict()


def test_comando_promote_leva_a_avaliacao_ampla(tmp_path, monkeypatch):
    """O comando montava os genomas só com os genes: a candidata jogava como a oficial."""
    from luna import __main__ as cli
    from luna import promotion

    v = load_version("luna-v8").to_dict()
    v["name"], v["genome"]["ampla"] = "cand", pesos_sorteados()
    arq = tmp_path / "cand.json"
    arq.write_text(json.dumps(v), encoding="utf-8")
    vistos = []

    class Parou(Exception):
        pass

    def falso(cand, off, *a, **k):
        vistos.append((cand, off))
        raise Parou

    monkeypatch.setattr(promotion, "run_promotion_match", falso)
    monkeypatch.setattr(promotion, "run_ratchet", falso)
    base = ["--candidate", str(arq), "--official", "luna-v8", "--out", str(tmp_path / "s")]
    for argv in (["promote", *base], ["catraca", *base, "--etapa1", "treino"]):
        with pytest.raises(Parou):
            cli.main(argv)
    assert len(vistos) == 2
    for cand, off in vistos:
        assert cand.ampla == v["genome"]["ampla"] and off.ampla is None


def test_resgate_troca_o_lance_que_despencou():
    """Partida do Lucas (2026-12-29), lance 22: 22...Rxg6 leva mate, a busca via isso na
    última camada e jogava assim mesmo, porque o limite acabava antes de comparar os outros."""
    v = load_version("luna-v8")
    lances = {}
    for resgate in (False, True):
        cfg = official_search(time_limit=None, flags=v.official_flags())
        cfg.extra_depth, cfg.node_limit, cfg.node_start_fraction = 60, 100_000, 1.0
        cfg.rescue = resgate
        s = Searcher(v.genome, cfg, random.Random(0))
        st = new_game("chess_engine", REI_EXPOSTO)
        antes = st.fen()
        lances[resgate] = (st.uci(s.choose_move(st)), s.last_score)
        assert st.fen() == antes
    assert lances[False][0] == "f6g6" and lances[False][1] < -MATE_SCORE + 100
    assert lances[True][0] != "f6g6" and lances[True][1] > 0


def test_geracao_do_treino_leva_a_avaliacao_ampla():
    base = genoma(pesos_sorteados())
    ranked = [replace(base, id=f"g{i}") for i in range(4)]
    nova = next_population(ranked, EvolutionConfig(population=4, elite=2), 1)
    assert [g.ampla for g in nova] == [base.ampla] * 4


def test_ferramenta_que_so_ajusta_genes_recusa_a_avaliacao_ampla():
    exige_so_genes(load_version("luna-v8").genome, "texel")
    with pytest.raises(SystemExit, match="texel"):
        exige_so_genes(genoma(pesos_sorteados()), "texel")
