"""Genoma da Luna: os pesos da função de avaliação e os parâmetros da busca.

Segue a abordagem de David, Koppel e Netanyahu (2014), em que o algoritmo
genético evolui os parâmetros da função de avaliação de um programa de xadrez.
Cada gene é um número com limites; cruzamento uniforme e mutação gaussiana operam
gene a gene.

Os 14 pesos originais vivem num platô: no torneio de 2.760 partidas da análise de
2026-10-08, Lunas com pesos bem diferentes ficaram a no máximo ~30 Elo umas das
outras. A seleção só enxerga diferenças maiores que o ruído das 18 partidas, então
o genoma ganhou genes de efeito grande, como a análise recomendou e o Lucas
aprovou: parâmetros de busca (quiescência, contempt, extensão em xeque) e termos de
final e de segurança do rei. Fogel et al. (2004, Proc. IEEE 92(12):1947-1954) e
David et al. (2014) também evoluíram mais que os valores das peças.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Optional

# nome -> (mínimo, máximo, valor inicial de referência)
# Valores de referência das peças vêm da escala clássica 1/3/3/5/9 em
# centipeões; os demais começam em valores modestos e ficam por conta da
# evolução.
GENE_SPECS: dict[str, tuple[float, float, float]] = {
    "pawn": (70.0, 130.0, 100.0),
    "knight": (200.0, 450.0, 300.0),
    "bishop": (200.0, 450.0, 320.0),
    "rook": (350.0, 700.0, 500.0),
    "queen": (700.0, 1200.0, 900.0),
    "pst_weight": (0.0, 2.0, 1.0),  # peso das tabelas peça-casa
    "mobility": (0.0, 15.0, 4.0),  # por casa atacada
    "bishop_pair": (0.0, 80.0, 30.0),
    "doubled_pawn": (0.0, 50.0, 15.0),  # penalidade
    "isolated_pawn": (0.0, 50.0, 15.0),  # penalidade
    "passed_pawn": (0.0, 100.0, 20.0),  # bônus base, cresce com o avanço
    "rook_open_file": (0.0, 60.0, 20.0),
    "king_shield": (0.0, 40.0, 10.0),  # por peão na frente do rei
    "check_bonus": (-60.0, 60.0, 0.0),  # quanto vale dar xeque
    # Final e segurança do rei
    "passed_pawn_rank": (0.0, 30.0, 5.0),  # bônus extra do peão passado, cresce com o avanço²
    "king_edge": (0.0, 30.0, 10.0),  # com vantagem no final: empurrar o rei inimigo à borda
    "king_proximity": (0.0, 20.0, 4.0),  # com vantagem no final: aproximar o próprio rei
    "king_open_file": (0.0, 60.0, 15.0),  # meio-jogo: coluna sem peão próprio junto ao rei
    # Busca
    # Faixas de quiescence_depth e check_extension ampliadas de 0-8 e 0-2 na revisão de
    # 2026-11-28 (aprovada pelo Lucas): no treino-v4, 60% e 90% das Lunas estavam no teto,
    # e são os dois genes em que a seleção mostrou efeito (+29 Elo de 2 contra 1 extensão).
    "quiescence_depth": (0.0, 12.0, 4.0),  # meios-lances de capturas depois da busca
    "contempt": (0.0, 150.0, 50.0),  # quanto um empate vale de menos para quem busca
    "check_extension": (0.0, 4.0, 1.0),  # extensões por xeque em cada linha da busca
}

GENE_NAMES: tuple[str, ...] = tuple(GENE_SPECS)

#: Genes fixos: fazem parte do genoma (viajam com a versão, a catraca e o tabuleiro), mas
#: ficam fora da evolução e do SPSA: o cruzamento copia do primeiro pai e a mutação não
#: mexe neles. Ficam fora de ``GENE_SPECS`` para os treinos e SPSAs antigos sorteiem
#: exatamente os mesmos números. Faltando no arquivo, valem o padrão (o jogo antigo).
#:
#: ``turn_bonus``: bônus de vez de jogar ("tempo"), em centipeões, somado à avaliação do
#: lado que tem a vez. Sem ele o escore oscila de 20 a 30 cp entre profundidades pares e
#: ímpares, e a extensão de xeque fazia a luna-v6 preferir 2...Qa5+ contra 1.e4 c6 2.d4
#: (revisão da abertura de 2026-12-14, decisão do Lucas: luna-v6.1).
#:
#: ``turn_bonus_until``: o bônus só vale nas posições até esse lance (número da FEN); 0 =
#: em todos os lances. Com o bônus no jogo inteiro (luna-v6.1) a Luna fez -24 Elo na etapa
#: oficial (IC 95% de -69 a +19); a candidata seguinte o aplica só na abertura (decisão do
#: Lucas em 2026-12-15).
FIXED_GENE_SPECS: dict[str, tuple[float, float, float]] = {
    "turn_bonus": (0.0, 50.0, 0.0),
    "turn_bonus_until": (0.0, 200.0, 0.0),
}
FIXED_GENE_NAMES: tuple[str, ...] = tuple(FIXED_GENE_SPECS)

#: Genes inteiros: arredondados e, na mutação, mudam pelo menos uma unidade.
INTEGER_GENES = frozenset({"quiescence_depth", "check_extension"})

#: Valor dos genes novos para genomas salvos antes deles (versões, treinos antigos):
#: reproduz exatamente como esses genomas jogavam.
LEGACY_DEFAULTS: dict[str, float] = {
    "passed_pawn_rank": 0.0,
    "king_edge": 0.0,
    "king_proximity": 0.0,
    "king_open_file": 0.0,
    "quiescence_depth": 4.0,
    "contempt": 50.0,
    "check_extension": 0.0,
}


@dataclass
class Genome:
    genes: dict[str, float]
    id: str = ""
    parents: tuple[str, ...] = field(default_factory=tuple)
    #: Pesos da avaliação ampla (``luna.avaliacao_ampla``), em centipeões. None = a avaliação
    #: de ``luna.evaluation``, com os genes. Ficam fora da evolução, como os genes fixos. As
    #: correções por casa (``TABELAS``) são listas de 64 valores.
    ampla: Optional[dict] = None
    pesos_ampla: Optional[object] = field(default=None, repr=False, compare=False)

    def __post_init__(self) -> None:
        missing = set(GENE_NAMES) - set(self.genes)
        if missing:
            raise ValueError(f"Genes faltando: {sorted(missing)}")
        genes = {name: clip(name, float(self.genes[name])) for name in GENE_NAMES}
        for name, (_, _, default) in FIXED_GENE_SPECS.items():
            genes[name] = clip(name, float(self.genes.get(name, default)))
        self.genes = genes

    @classmethod
    def reference(cls, id: str = "ref") -> "Genome":
        return cls({n: spec[2] for n, spec in GENE_SPECS.items()}, id=id)

    @classmethod
    def random(cls, rng: random.Random, id: str = "", spread: float = 0.25) -> "Genome":
        """Genoma perto do de referência, espalhado por ``spread`` da faixa."""
        genes = {}
        for name, (lo, hi, ref) in GENE_SPECS.items():
            genes[name] = ref + rng.gauss(0.0, spread * (hi - lo))
        return cls(genes, id=id)

    def to_dict(self) -> dict:
        d = {"id": self.id, "parents": list(self.parents), "genes": dict(self.genes)}
        if self.ampla is not None:
            d["ampla"] = dict(self.ampla)
        return d

    @classmethod
    def from_dict(cls, data: dict) -> "Genome":
        genes = {**LEGACY_DEFAULTS, **data["genes"]}
        return cls(
            genes,
            id=data.get("id", ""),
            parents=tuple(data.get("parents", ())),
            ampla=dict(data["ampla"]) if data.get("ampla") is not None else None,
        )


def clip(name: str, value: float) -> float:
    lo, hi, _ = GENE_SPECS[name] if name in GENE_SPECS else FIXED_GENE_SPECS[name]
    value = min(hi, max(lo, value))
    return float(round(value)) if name in INTEGER_GENES else value


def exige_so_genes(genome: Genome, ferramenta: str) -> None:
    """Recusa uma Luna com a avaliação ampla numa ferramenta que só ajusta os genes: a maior
    parte deles não conta nessa avaliação, e o resultado perderia os pesos dela."""
    if genome.ampla is not None:
        raise SystemExit(
            f"{ferramenta}: {genome.id or 'esta Luna'} usa a avaliação ampla, cujos pesos não são "
            "genes; escolha uma versão até a luna-v8"
        )


def crossover(a: Genome, b: Genome, rng: random.Random, id: str = "") -> Genome:
    """Cruzamento uniforme: cada gene vem de um dos pais com chance 1/2."""
    genes = {n: (a.genes[n] if rng.random() < 0.5 else b.genes[n]) for n in GENE_NAMES}
    genes.update({n: a.genes[n] for n in FIXED_GENE_NAMES})  # sem sorteio: fixos
    return Genome(genes, id=id, parents=(a.id, b.id), ampla=a.ampla)


BOUNDARIES = ("clip", "reflect")


def reflect(name: str, value: float) -> float:
    """Reflete nos limites: passar do teto em x volta x para dentro. Com o recorte,
    toda mutação para fora parava exatamente no limite e as Lunas se acumulavam nele."""
    lo, hi, _ = GENE_SPECS[name]
    width = hi - lo
    if width <= 0:
        return lo
    period = 2 * width
    offset = (value - lo) % period
    return lo + (offset if offset <= width else period - offset)


def mutate(
    g: Genome,
    rng: random.Random,
    rate: float,
    scale: float,
    id: Optional[str] = None,
    integer_rate: Optional[float] = None,
    boundary: str = "clip",
) -> Genome:
    """Mutação gaussiana: cada gene muda com probabilidade ``rate`` e desvio
    ``scale`` vezes a largura da faixa do gene. Um gene inteiro que muta anda pelo
    menos uma unidade, senão o arredondamento desfaria quase toda mutação em faixas
    curtas; ``integer_rate`` (None = ``rate``) dá a eles uma taxa própria, porque um
    passo de 1 é muito maior que o dos genes contínuos. ``boundary`` diz o que fazer
    com valores fora da faixa: ``clip`` recorta (treinos antigos), ``reflect`` reflete."""
    if boundary not in BOUNDARIES:
        raise ValueError(f"boundary deve ser um de {BOUNDARIES}")
    genes = dict(g.genes)
    for name, (lo, hi, _) in GENE_SPECS.items():
        integer = name in INTEGER_GENES
        p = rate if not integer or integer_rate is None else integer_rate
        if rng.random() < p:
            step = rng.gauss(0.0, scale * (hi - lo))
            if integer:
                step = round(step) or rng.choice((-1, 1))
            value = genes[name] + step
            genes[name] = reflect(name, value) if boundary == "reflect" else value
    return Genome(genes, id=g.id if id is None else id, parents=g.parents, ampla=g.ampla)
