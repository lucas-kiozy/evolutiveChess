"""Busca alfa-beta (negamax) com quiescência sobre capturas.

Mates são pontuados como ``MATE_SCORE - ply``, então entre dois mates a busca
prefere o mais curto, o que está alinhado com o critério de aptidão (mate em menos
lances).

A profundidade e o ruído vêm de ``SearchConfig``. A profundidade da quiescência, o
contempt e as extensões em xeque são genes (``luna.genome``) e evoluem junto com a
avaliação; ``SearchConfig`` só os sobrepõe quando recebe um valor explícito.

Limite de tempo (``SearchConfig.time_limit``, pedido do Lucas em 2026-11-02): a
busca passa a ser por aprofundamento iterativo, profundidade 1, 2, ... até a pedida,
com o melhor lance da camada anterior buscado primeiro. Quando o tempo acaba, ela
joga o melhor lance da última camada completa, ou o da camada interrompida se ele
já superou aquele (o primeiro lance buscado nela é justamente o anterior). As
camadas rasas custam pouco perto da última (Korf 1985, *Artificial Intelligence*
27:97-109) e melhoram a ordem dos lances da seguinte (Slate & Atkin 1977, Chess 4.5).
Sem ``time_limit`` a busca vai direto à profundidade pedida, como antes.

Limite de nós (``SearchConfig.node_limit``, recomendação da revisão do AG de
2026-11-28 aprovada pelo Lucas): o mesmo aprofundamento iterativo, mas o lance acaba
quando a busca visita ``node_limit`` nós, e não quando o relógio passa. O resultado
deixa de depender da velocidade e da carga da máquina, e a mesma semente reproduz a
mesma partida. É o que o treino usa a partir do treino-v5: com o relógio, genes que
deixam a busca mais lenta (quiescência, extensão em xeque) eram julgados também pela
CPU (Jin e Branke 2005, IEEE Trans. Evol. Comput. 9(3):303-317, sobre aptidão que
muda com o tempo). Com os dois limites, vale o que acabar primeiro.

Heurísticas de busca (``SearchConfig.heuristics``, ligadas por padrão; recomendação
aprovada pelo Lucas em 2026-11-17 de tratar a busca como alavanca de força):

- Tabela de transposição: guarda, por posição, a profundidade, o escore (exato ou
  limite) e o melhor lance, para não buscar de novo a mesma posição e para buscar o
  melhor lance primeiro na camada seguinte (Greenblatt, Eastlake & Crocker 1967;
  Marsland 1986, *ICCA Journal* 9(1):3-19). É limpa a cada lance da partida, porque o
  escore de empate depende de quem está na raiz.
- Lances killer: lances quietos que causaram corte na mesma distância da raiz vêm logo
  depois das capturas (Akl & Newborn 1977).
- Heurística history: os outros lances quietos são ordenados por quantos cortes já
  causaram, pesados por profundidade² (Schaeffer 1989, *IEEE TPAMI* 11(11):1203-1212,
  que mediu a history e a tabela de transposição como as que mais reduzem a árvore).

Nenhuma delas muda o valor minimax: só a ordem e o que deixa de ser buscado de novo.

Orçamento de tempo (``SearchConfig.budget``, pedido do Lucas em 2026-11-27): nas
partidas oficiais, em vez de um limite fixo, a busca administra o tempo de cada lance
dentro de uma regra por partida, "pelo menos 30 de 35 lances em até 20 s":

- **Teto normal** (``TimeBudget.move_time``, 20 s): nenhum lance comum passa disso.
- **Só começa uma camada que cabe**: o tempo da próxima camada é previsto pelo fator
  de ramificação efetivo das duas últimas (tempo da última x razão entre elas); se ela
  não cabe no teto, a busca para ali em vez de começar e jogar fora a camada.
- **Parada antecipada**: se o melhor lance foi o mesmo nas últimas
  ``stable_depths`` camadas, sem queda de avaliação, a próxima camada só começa se
  terminar até ``stable_fraction`` do teto. É a ideia da "estabilidade do melhor
  lance" que os motores usam para economizar tempo em lances óbvios (Hyatt 1984,
  *ICCA Journal* 7(1):4-23; Šolak e Vučković 2009, *Computer Science and Information
  Systems* 6(2):157-176, que testaram regras desse tipo em partidas).
- **Extensão**: passar do teto só é permitido quando a busca está instável, isto é,
  o melhor lance mudou entre as duas últimas camadas, a avaliação caiu
  ``drop_cp`` centipeões ou mais, ou, na camada em andamento, outro lance passou à
  frente do anterior. Aí o teto sobe até ``extended_time`` (40 s). Cada lance que
  passa de ``move_time`` gasta um crédito; com ``max_extensions`` (5) créditos usados
  na partida, o teto volta a ser fixo até o fim.
- **Lance único**: com só um lance legal, ele é jogado depois da camada 1.
- **Relógio** (``Searcher.clock``): quando há relógio de verdade, como no Lichess, os
  tetos encolhem para caber no tempo restante (restante / 25 + 3/4 do incremento, e
  no máximo 1/8 do restante na extensão).

A escala de profundidade continua sendo o mínimo de cada lance: as camadas até ela
sempre começam, e só o teto de tempo as interrompe.
"""

from __future__ import annotations

import math
import random
import time
import warnings
from dataclasses import dataclass
from typing import Optional

from chess_engine import Board
from luna.evaluation import MATE_SCORE, evaluate
from luna.game_interface import GameState, Move
from luna.genome import Genome

_ORDER_VALUE = {"P": 1, "N": 3, "B": 3, "R": 5, "Q": 9, "K": 0}
_EXACT, _LOWER, _UPPER = 0, 1, 2  # tipo do escore guardado na tabela de transposição
_TT_MAX = 500_000  # posições na tabela antes de esvaziá-la
EXTRA_START_FRACTION = 0.25  # camada além da escala só começa antes deste tanto do limite
INF = float("inf")
QS_EVASION_FLOOR = -2  # com qs_evasions, defesas de xeque até 2 meios-lances além do fim
EVAL_CACHE_SIZE = 500_000  # posições no cache de avaliação antes de esvaziá-lo
MAX_PLY = 1000  # escores acima de MATE_SCORE - MAX_PLY são mates
#: Segundos por lance em todas as partidas da Luna, treino e oficiais (decisão do
#: Lucas em 2026-11-02).
MOVE_TIME_LIMIT = 14.0
_CLOCK_EVERY = 256  # nós entre consultas ao relógio
NULL_MIN_DEPTH = 3  # profundidade mínima restante para tentar o lance nulo
ASPIRATION_WINDOW = 50.0  # meia largura da janela de aspiração, em centipeões
ASPIRATION_MIN_DEPTH = 4  # camadas mais rasas usam janela infinita
LMR_MIN_DEPTH = 3  # profundidade restante mínima para reduzir lances tardios
LMR_FULL_MOVES = 4  # os primeiros lances de cada nó são sempre buscados por inteiro
DELTA_MARGIN = 200.0  # folga da poda delta na quiescência, em centipeões
_GENE_OF = {"P": "pawn", "N": "knight", "B": "bishop", "R": "rook", "Q": "queen"}
RESCUE_DROP = 100.0  # queda, em centipeões, que aciona o resgate na raiz (``rescue``)
RESCUE_FRACTION = 0.05  # tempo ou nós do resgate, como fração do limite do lance
FUTILITY_REVERSE_DEPTH = 3  # futilidade reversa: até esta profundidade restante (``futility``)
FUTILITY_DEPTH = 2  # futilidade nos lances quietos: até esta profundidade restante
FUTILITY_MARGIN = 120.0  # folga por meio-lance das duas, em centipeões
LATE_PRUNE_DEPTH = 4  # corte dos lances tardios: até esta profundidade restante (``late_prune``)
LATE_PRUNE_BASE = 4  # lances que nunca são cortados, mais o quadrado da profundidade
NULL_WINDOW = 1.5  # janelas até esta largura são nulas (a folga cobre o ponto flutuante)
STABLE_DROP = 100.0  # queda do pico recente que impede a parada antecipada (``stable_drop``)
STABLE_WINDOW = 6  # camadas em que esse pico é procurado
NULL_REDUCTION = 2  # R: quanto a busca depois do lance nulo é mais rasa (3 com depth >= 6)


class _Timeout(Exception):
    pass


class FixedTT:
    """Tabela de transposição de tamanho fixo (S3.5 da revisão de 2026-12-21).

    ``2**bits`` índices (``key & mask``), cada um com duas vagas: a primeira prefere a
    entrada mais funda e a segunda sempre aceita a nova (esquema de dois níveis de
    Breuker, Uiterwijk e van den Herik 1994, *ICCA Journal* 17(4):183-193). Cada entrada
    guarda a chave inteira (sem colisão de índice) e a geração da busca em que foi
    gravada: na primeira vaga, uma entrada de um lance anterior cede o lugar a qualquer
    profundidade. ``clear`` invalida tudo sem realocar (sobe o piso de geração); com
    ``keep_tables``, ``new_search`` só avança a geração, e as entradas antigas continuam
    valendo até serem substituídas. Mesma interface do ``dict`` na leitura: ``get(key)``
    devolve ``(profundidade, escore, flag, lance)`` ou None."""

    __slots__ = ("mask", "keys", "data", "gens", "gen", "valid_from")

    def __init__(self, bits: int = 20):
        n = 1 << bits
        self.mask = n - 1
        self.keys = [-1] * (2 * n)  # chaves Zobrist têm 63 bits: nunca -1
        self.data: list = [None] * (2 * n)
        self.gens = [0] * (2 * n)
        self.gen = 1
        self.valid_from = 1

    def clear(self) -> None:
        self.gen += 1
        self.valid_from = self.gen

    def new_search(self) -> None:
        self.gen += 1

    def get(self, key):
        i = (key & self.mask) << 1
        keys = self.keys
        if keys[i] == key and self.gens[i] >= self.valid_from:
            return self.data[i]
        i += 1
        if keys[i] == key and self.gens[i] >= self.valid_from:
            return self.data[i]
        return None

    def store(self, key, depth: int, score: float, flag: int, move) -> None:
        i = (key & self.mask) << 1
        keys, data, gens, gen = self.keys, self.data, self.gens, self.gen
        valid = self.valid_from
        for j in (i, i + 1):
            if keys[j] == key and gens[j] >= valid:  # mesma posição: atualiza no lugar
                old = data[j]
                if old[0] > depth and gens[j] == gen:
                    return  # mantém a entrada mais funda desta busca
                if move is None:
                    move = old[3]
                data[j], gens[j] = (depth, score, flag, move), gen
                return
        old = data[i]
        if keys[i] == -1 or gens[i] != gen or gens[i] < valid or old[0] <= depth:
            if keys[i] != -1 and gens[i] >= valid and gens[i] == gen:
                # a entrada desbancada da vaga funda desce para a vaga "sempre"
                keys[i + 1], data[i + 1], gens[i + 1] = keys[i], old, gens[i]
            keys[i], data[i], gens[i] = key, (depth, score, flag, move), gen
        else:
            keys[i + 1], data[i + 1], gens[i + 1] = key, (depth, score, flag, move), gen


#: O que o núcleo em C faz sempre: a busca oficial (ver ``SearchConfig.native``).
NATIVE_FLAGS = (
    "heuristics",
    "null_move",
    "lmr",
    "pvs",
    "qs_see",
    "qs_evasions",
    "order_see",
    "tt_fixed",
)


@dataclass
class TimeBudget:
    """Gestão de tempo por partida (pedido do Lucas em 2026-11-27); ver o topo do módulo."""

    move_time: float = 20.0  # teto normal por lance, em segundos
    extended_time: float = 40.0  # teto absoluto de um lance estendido
    max_extensions: int = 5  # lances por partida que podem passar de move_time
    stable_depths: int = 3  # camadas seguidas com o mesmo melhor lance = lance estável
    stable_fraction: float = 0.4  # com lance estável, a próxima camada tem que caber nisto
    drop_cp: float = 50.0  # queda de avaliação entre camadas que conta como instabilidade
    unstable_from_depth: int = 4  # mudanças em camadas mais rasas não contam
    safety: float = 0.2  # margem antes do teto, para o lance sair antes dele

    @classmethod
    def from_dict(cls, d: dict) -> "TimeBudget":
        return cls(**{k: d[k] for k in cls.__dataclass_fields__ if k in d})


_LN = [0.0] + [math.log(i) for i in range(1, 64)]


def log_reduction(depth: int, i: int) -> int:
    """Meios-lances tirados do lance de índice ``i`` (0 = o primeiro) com ``lmr_log``."""
    r = int(0.5 + _LN[min(depth, 63)] * _LN[min(i, 63)] / 2)
    return max(1, min(r, depth - 2))


@dataclass
class SearchConfig:
    depth: int = 2
    noise: float = 0.0  # ruído uniforme (centipeões) na raiz, para variar partidas
    # None = usa o gene do genoma. Um número sobrepõe o gene (testes, experimentos).
    quiescence_depth: Optional[int] = None  # 0 desliga a quiescência
    # "Contempt": quanto um empate (repetição ou afogamento) vale de menos para quem
    # está buscando. Em autojogo os dois lados querem dar mate, então os dois evitam
    # repetir posições em vez de ficar indo e voltando até a tripla repetição.
    contempt: Optional[float] = None
    # Janela mais funda: do lance ``deep_from_move`` ao ``deep_to_move`` (contados como
    # no xadrez, um lance = brancas e pretas) a busca usa ``deep_depth`` em vez de
    # ``depth``. None desliga. No treino o padrão é 3 nos lances 8 a 12, pedido do
    # Lucas para ganhar força no meio-jogo sem pagar a profundidade 3 inteira.
    deep_depth: Optional[int] = None
    deep_from_move: int = 8
    deep_to_move: int = 12
    # Escala por lance: ((a partir do lance, profundidade), ...) em ordem crescente.
    # Se existir, manda sobre ``depth`` e a janela funda. Nas partidas oficiais é
    # ``luna.promotion.OFFICIAL_SCHEDULE``.
    schedule: Optional[tuple[tuple[int, int], ...]] = None
    # Segundos por lance. None = sem limite (a busca vai direto à profundidade).
    time_limit: Optional[float] = None
    # Tabela de transposição + killer + history. False = busca anterior (para comparar).
    heuristics: bool = True
    # Com ``time_limit``: meios-lances a mais que a busca pode ir além da escala enquanto
    # sobra tempo. Uma camada extra só começa se o lance gastou menos de
    # ``EXTRA_START_FRACTION`` do limite, porque cada camada custa várias vezes a anterior.
    extra_depth: int = 0
    # Orçamento de tempo por partida. Se existir, manda sobre ``time_limit``.
    budget: Optional[TimeBudget] = None
    # Nós por lance (aprofundamento iterativo, como ``time_limit``). None = sem limite.
    # Com ``extra_depth``, uma camada além da escala só começa se o lance gastou menos
    # de ``EXTRA_START_FRACTION`` dos nós.
    node_limit: Optional[int] = None
    # Com ``node_limit``: fração dos nós até a qual uma camada além da escala ainda pode
    # começar. None = ``EXTRA_START_FRACTION`` (0,25). Com 0,25, a busca usava só ~40% do
    # orçamento de nós (revisão de 2026-12-21, S2.6/S4.6); 1,0 = sempre começa a camada
    # seguinte e aproveita a camada interrompida, como no regime ``nos:N``.
    node_start_fraction: Optional[float] = None
    # Poda por lance nulo (só com ``heuristics``). Ligada nas partidas oficiais
    # (``luna.promotion.OFFICIAL_NULL_MOVE``).
    null_move: bool = False
    # Redução de lances tardios (só com ``heuristics``). Desligada até passar no confronto.
    lmr: bool = False
    # Janelas de aspiração na raiz (só com ``budget``). Desligadas até passar no confronto.
    aspiration: bool = False
    # Busca por variação principal (PVS; Marsland e Campbell 1982, *ACM Computing Surveys*
    # 14(4):533-551; Reinefeld 1983, NegaScout): o primeiro lance de cada nó é buscado com
    # a janela inteira e os outros com janela nula, refeitos só se passarem de alpha.
    # Não muda o valor minimax, só o que é buscado. Desligada até passar no confronto.
    pvs: bool = False
    # Mantém a tabela de transposição e a history entre os lances da mesma partida (a
    # history é dividida por 2 a cada lance), em vez de zerá-las. Desligada até passar.
    keep_tables: bool = False
    # Quiescência com troca estática (SEE) e poda delta: capturas que perdem material na
    # troca, ou que nem ganhando a peça chegam perto de alpha, não são buscadas
    # (Heinz 1999 sobre poda na quiescência, citado de memória). Desligada até passar.
    qs_see: bool = False
    # Quiescência em xeque (S2.1a da revisão de 2026-12-21): com o lado a jogar em xeque,
    # não aceita a posição parada; busca todas as defesas e devolve mate se não houver.
    # Até ``QS_EVASION_FLOOR`` meios-lances além do fim da quiescência. Desligada até
    # passar na SPRT.
    qs_evasions: bool = False
    # Lances quietos que dão xeque no primeiro meio-lance da quiescência (S2.1b). Só com
    # ``qs_evasions``, senão o xeque seria avaliado parado. Reprovada como está (2026-12-24):
    # gerar todos os lances quietos em cada folha derruba a busca de ~75 mil para 45 mil
    # nós/s (PyPy) e custa quase 1 meio-lance a 3 s por lance.
    qs_checks: bool = False
    # SEE na ordenação da busca principal (fase 3 da revisão de 2026-12-21): capturas que
    # perdem material na troca estática saem do grupo das capturas e vão para depois dos
    # killers, e com ``lmr`` podem ser reduzidas como os lances quietos tardios. Precisa de
    # um backend com ``see()``. Desligada até passar na SPRT.
    order_see: bool = False
    # Previsão da próxima camada no orçamento de tempo pela média geométrica das duas
    # últimas razões, sqrt(t_d / t_{d-2}), em vez de t_d / t_{d-1} (fase 3 da revisão de
    # 2026-12-21, achado da revisão de Física). Na v7 as camadas pares custam ~3,0x a
    # anterior e as ímpares ~2,1x (Knuth e Moore 1975: a árvore mínima tem
    # ~b^ceil(d/2) + b^floor(d/2) folhas), e a razão da última camada erra para um lado ou
    # para o outro a cada camada. Nas 20 primeiras posições da bancada (PyPy, 50 camadas),
    # o erro típico da previsão cai de 2,63x para 2,30x (a razão de mesma paridade dá
    # 2,39x). Desligada até passar na SPRT.
    time_parity: bool = False
    # Tabela de transposição de tamanho fixo (S3.5 da revisão de 2026-12-21), em vez do
    # ``dict`` que é esvaziado inteiro ao chegar a ``_TT_MAX`` entradas (com
    # ``keep_tables``, a cada 2 ou 3 lances, às vezes no meio de uma busca). Ver
    # ``FixedTT``. Desligada até passar na SPRT.
    tt_fixed: bool = False
    # Resgate na raiz (2026-12-29): quando o limite interrompe uma camada em que o lance da
    # camada anterior acabou de despencar (``RESCUE_DROP`` ou mais) e nenhum outro o superou
    # ainda, a busca sabia que o lance perde e o jogava assim mesmo. Com a opção, os outros
    # lances são buscados mais rasos, com um limite próprio e pequeno, e o melhor deles é
    # jogado se superar a nota nova do lance que caiu. Desligada até passar na SPRT.
    rescue: bool = False
    # Poda por futilidade (Heinz 1998, "Extended futility pruning", ICCA Journal 21(2):75-83)
    # e a versão reversa (prática técnica): perto do fim da busca, fora de xeque e só nas
    # janelas nulas, a nota estática com folga já decide. Se ela passa de beta, o nó volta na
    # hora; se nem com a folga chega a alpha, os lances quietos que não dão xeque são
    # pulados. Exige ``pvs`` para ter janelas nulas. Na
    # busca oficial desde a luna-v10, junto com ``stable_drop``: +106 ± 20 Elo (216 partidas).
    futility: bool = False
    # A parada antecipada por "lance estável" olhava só se o lance se repetia. Num lance que
    # perde, a nota cai, mas o lance se repete por falta de outro melhor à vista, e a busca
    # parava cedo. Com a opção, uma queda de ``STABLE_DROP`` desde o pico das últimas
    # ``STABLE_WINDOW`` camadas impede essa parada.
    stable_drop: bool = False
    # Redução logarítmica dos lances tardios (só com ``lmr``): em vez de 1 ou 2 meios-lances, a
    # redução cresce com a profundidade e com o lugar do lance na lista (``log_reduction``). É a
    # forma usada nos motores atuais (prática técnica, sem artigo revisado próprio); a ideia de
    # reduzir os lances mal ordenados é a da LMR (Heinz 2000). Na busca oficial desde a luna-v11.
    lmr_log: bool = False
    # Corte dos lances tardios: perto do fim da busca, fora de xeque e só nas janelas nulas, os
    # lances quietos que não dão xeque são pulados depois dos ``LATE_PRUNE_BASE`` + d² primeiros.
    # Prática técnica dos motores atuais ("late move pruning"), sem artigo revisado próprio.
    # Exige ``pvs``, como ``futility``. Na busca oficial desde a luna-v11.
    late_prune: bool = False
    # Busca abaixo da raiz em C (``luna/nativo``), 11 a 15x mais rápida. Mesma árvore, lance e
    # nota: só muda quanto cabe no tempo. O C só sabe a busca oficial com a avaliação ampla; nos
    # outros casos, ou sem compilador C na máquina, a busca segue no Python (``_abre_nucleo``).
    native: bool = False

    @classmethod
    def from_dict(cls, d: dict) -> "SearchConfig":
        keys = (
            "depth",
            "noise",
            "quiescence_depth",
            "contempt",
            "deep_depth",
            "deep_from_move",
            "deep_to_move",
            "schedule",
            "time_limit",
            "heuristics",
            "extra_depth",
            "budget",
            "node_limit",
            "node_start_fraction",
            "null_move",
            "lmr",
            "aspiration",
            "pvs",
            "keep_tables",
            "qs_see",
            "qs_evasions",
            "qs_checks",
            "order_see",
            "time_parity",
            "tt_fixed",
            "rescue",
            "futility",
            "stable_drop",
            "lmr_log",
            "late_prune",
            "native",
        )
        kwargs = {k: d[k] for k in keys if k in d}
        if isinstance(kwargs.get("budget"), dict):
            kwargs["budget"] = TimeBudget.from_dict(kwargs["budget"])
        if kwargs.get("schedule") is not None:
            kwargs["schedule"] = tuple((int(m), int(dp)) for m, dp in kwargs["schedule"])
        return cls(**kwargs)

    def depth_at(self, ply: int) -> int:
        """Profundidade para o meio-lance ``ply`` (0 = primeiro lance das brancas)."""
        return self.depth_for_move(ply // 2 + 1)

    def depth_for_move(self, move: int) -> int:
        """Profundidade para o lance ``move`` (contado como no xadrez, a partir de 1)."""
        if self.schedule:
            depth = self.schedule[0][1]
            for start, d in self.schedule:
                if move >= start:
                    depth = d
            return depth
        if self.deep_depth and self.deep_from_move <= move <= self.deep_to_move:
            return self.deep_depth
        return self.depth


def _move_number(state: GameState) -> int:
    """Número do lance da posição, do campo da FEN: vale também para partidas que
    começam de uma FEN, em que alguns backends contam ``ply`` a partir de 0."""
    try:
        return max(1, int(state.fen().split()[5]))
    except (IndexError, ValueError):
        return state.ply // 2 + 1


class Searcher:
    def __init__(self, genome: Genome, config: SearchConfig, rng: Optional[random.Random] = None):
        self.genome = genome
        self.config = config
        self.rng = rng or random.Random()
        self.nodes = 0
        # Escore real (sem o ruído) do lance escolhido na última busca, em centipeões e
        # do ponto de vista de quem jogou; mates valem perto de ±MATE_SCORE.
        self.last_score: Optional[float] = None
        g = genome.genes
        q = config.quiescence_depth
        self.quiescence_depth = int(g["quiescence_depth"] if q is None else q)
        self.contempt = g["contempt"] if config.contempt is None else config.contempt
        self.check_extensions = int(g["check_extension"])
        self._deadline: Optional[float] = None
        self._node_cap: Optional[int] = None  # nós absolutos em que o lance acaba
        self._tt = FixedTT() if config.tt_fixed else {}
        # Cache da avaliação estática (S3.3 da revisão de 2026-12-21): a avaliação é função
        # da posição (chave Zobrist, com vez, roques e en passant) e, por causa do
        # ``turn_bonus``, de o número do lance já ter passado de ``turn_bonus_until``. Por
        # Searcher, porque cada um tem o seu genoma. Exato: não muda a árvore.
        self._eval_cache: dict = {}
        self._tb_until = g["turn_bonus_until"] if g["turn_bonus"] else 0
        self._killers: dict[int, list] = {}
        self._history: dict = {}
        # Orçamento de tempo: créditos gastos na partida, relógio e estatísticas do lance.
        self.extensions_used = 0
        self.clock: Optional[tuple[float, float]] = None  # (restante, incremento) em s
        self.last_info: dict = {}
        self._extend_to: Optional[float] = None
        self._unstable = False
        self._prev_iter_score: Optional[float] = None
        self._tables_side: Optional[bool] = None  # lado da raiz das tabelas guardadas
        self._nucleo = self._abre_nucleo() if config.native else None
        self._em_c = False  # a busca em curso usa o núcleo em C?

    def _abre_nucleo(self):
        """O núcleo em C, ou None quando a busca fica no Python: configuração ou avaliação
        que o C não faz (as versões até a luna-v8) ou, com aviso, máquina que não o compila."""
        from luna import nativo

        c = self.config
        if c.qs_checks or not self.genome.ampla or not all(getattr(c, k) for k in NATIVE_FLAGS):
            return None
        if nativo.carrega() is None:
            warnings.warn(f"busca em C indisponível, usando a do Python: {nativo.motivo}")
            return None
        return nativo.Nucleo(
            self.genome,
            self.quiescence_depth,
            self.contempt,
            c.futility,
            c.lmr_log,
            c.late_prune,
        )

    def new_game(self) -> None:
        """Zera os créditos de extensão, o relógio e as tabelas (uma partida nova começa)."""
        self.extensions_used = 0
        self.clock = None
        self._history, self._tables_side = {}, None
        self._clear_tt()

    def _clear_tt(self) -> None:
        if self._nucleo is not None:
            self._nucleo.lib.motor_novo_lance(self._nucleo.m, 0)
        if isinstance(self._tt, FixedTT):
            self._tt.clear()
        else:
            self._tt = {}

    def choose_move(self, state: GameState) -> Optional[Move]:
        # Ordem UCI antes da ordenação por capturas: desempates e ruído ficam iguais
        # em qualquer backend, independente da ordem em que ele gera os lances.
        moves = self._ordered(state, sorted(state.legal_moves(), key=state.uci))
        if not moves:
            return None
        depth = self.config.depth_for_move(_move_number(state))
        if self.config.keep_tables and self._tables_side == state.white_to_move:
            # Mesmo lado na raiz: os escores de empate guardados continuam valendo.
            self._killers = {}
            self._history = {k: v // 2 for k, v in self._history.items() if v > 1}
            if isinstance(self._tt, FixedTT):
                self._tt.new_search()
            if self._nucleo is not None:
                self._nucleo.lib.motor_novo_lance(self._nucleo.m, 1)
        else:
            self._killers, self._history = {}, {}
            self._clear_tt()
        self._tables_side = state.white_to_move
        board = getattr(state, "_board", None)
        self._em_c = self._nucleo is not None and isinstance(board, Board)
        if self._em_c:
            self._nucleo.posicao(board)
        if self.config.budget is not None:
            return self._choose_budgeted(state, moves, depth)
        limit = self.config.time_limit
        node_limit = self.config.node_limit
        if not limit and not node_limit:
            best_move, self.last_score, _ = self._root(state, moves, depth)
            return best_move
        deadline = time.monotonic() + limit if limit else None
        node_cap = self.nodes + node_limit if node_limit else None
        best_move, best_real = moves[0], 0.0
        start = state.ply
        d, prev_real = 0, None
        try:
            for d in range(1, depth + self.config.extra_depth + 1):
                if d > depth and not self._room_for_extra(deadline, limit, node_cap):
                    break  # camada além da escala: só se ainda sobra bastante tempo/nós
                # A camada 1 sempre termina (custa milissegundos): garante um lance e
                # um escore para a regra de desistência.
                self._deadline = deadline if d > 1 else None
                self._node_cap = node_cap if d > 1 else None
                best_move, best_real, _ = self._root(state, moves, d)
                prev_real = best_real
                moves = [best_move] + [m for m in moves if m != best_move]
                if abs(best_real) >= MATE_SCORE - MAX_PLY:
                    break  # mate achado: mais fundo não muda o lance
        except _Timeout as stop:
            while state.ply > start:  # desfaz os lances que a busca deixou no meio
                state.pop()
            partial = stop.args[0] if stop.args else None
            if partial is not None:  # a camada interrompida já achou algo
                best_move, best_real = partial
                if self._must_rescue(moves, best_move, best_real, prev_real):
                    self._deadline = time.monotonic() + limit * RESCUE_FRACTION if limit else None
                    if node_limit:
                        self._node_cap = self.nodes + int(node_limit * RESCUE_FRACTION)
                    best_move, best_real = self._rescue(state, moves, best_real, d)
        finally:
            self._deadline = None
            self._node_cap = None
        self.last_score = best_real
        return best_move

    def _static(self, state: GameState) -> float:
        """Avaliação estática do ponto de vista de quem joga, com cache."""
        until = self._tb_until
        ckey = (state.key(), bool(until) and state.fullmove > until)
        value = self._eval_cache.get(ckey)
        if value is None:
            if len(self._eval_cache) >= EVAL_CACHE_SIZE:
                self._eval_cache.clear()
            value = self._eval_cache[ckey] = evaluate(state, self.genome)
        return value

    def _must_rescue(self, moves: list, best_move, best_real: float, prev) -> bool:
        """O lance da camada anterior despencou na camada interrompida e nada o superou."""
        return (
            self.config.rescue
            and prev is not None
            and len(moves) > 1
            and best_move == moves[0]
            and best_real <= prev - RESCUE_DROP
        )

    def _rescue(self, state: GameState, moves: list, floor: float, depth: int) -> tuple:
        """Busca os lances que a camada ``depth`` não chegou a comparar, mais rasos (de
        ``depth`` - 3 a ``depth`` - 1), e devolve o melhor se passar de ``floor``, a nota do
        lance que despencou; senão devolve o próprio. O limite já vem armado."""
        best, rest, start = (moves[0], floor), moves[1:], state.ply
        try:
            for d in range(max(1, depth - 3), depth):
                move, real, _ = self._root(state, rest, d, floor)
                if real <= floor:  # nenhum supera (``_root`` devolve -INF)
                    return moves[0], floor
                best = (move, real)
                rest = [move] + [m for m in rest if m != move]
        except _Timeout as stop:
            while state.ply > start:
                state.pop()
            partial = stop.args[0] if stop.args else None
            if partial is not None and partial[1] > floor:
                best = partial
        return best

    def _room_for_extra(
        self, deadline: Optional[float], limit: Optional[float], node_cap: Optional[int]
    ) -> bool:
        """Uma camada além da escala só começa se sobra mais que 1 - EXTRA_START_FRACTION
        do tempo e dos nós do lance."""
        keep = 1 - EXTRA_START_FRACTION
        if deadline is not None and time.monotonic() > deadline - limit * keep:
            return False
        node_limit = self.config.node_limit
        if node_cap is not None:
            frac = self.config.node_start_fraction
            keep_nodes = 1 - (EXTRA_START_FRACTION if frac is None else frac)
            if self.nodes > node_cap - node_limit * keep_nodes:
                return False
        return True

    def caps(self) -> tuple[float, float]:
        """(teto normal, teto estendido) do próximo lance, já com o relógio, se houver."""
        b = self.config.budget
        cap, ext = b.move_time, max(b.move_time, b.extended_time)
        if self.clock is not None:
            remaining, inc = self.clock
            cap = min(cap, max(0.3, remaining / 25 + 0.75 * inc))
            ext = min(ext, max(cap, remaining / 8))
        return cap, ext

    def _choose_budgeted(self, state: GameState, moves: list[Move], min_depth: int) -> Move:
        b = self.config.budget
        cap, ext = self.caps()
        t0 = time.monotonic()
        nodes0 = self.nodes
        can_extend = self.extensions_used < b.max_extensions and ext > cap
        max_depth = min_depth + self.config.extra_depth
        best_move, best_real = moves[0], 0.0
        done: list[tuple[int, Move, float, float]] = []  # (camada, lance, escore, segundos)
        reason = "profundidade máxima"
        start = state.ply
        self._unstable = False
        self._prev_iter_score = None
        try:
            for d in range(1, max_depth + 1):
                elapsed = time.monotonic() - t0
                if d > 1 and len(moves) == 1:
                    reason = "lance único"
                    break
                if d > min_depth and len(done) >= 2:
                    last, before = done[-1][3], done[-2][3]
                    factor = min(8.0, max(1.5, last / before)) if before > 1e-3 else 4.0
                    if self.config.time_parity and len(done) >= 3 and done[-3][3] > 1e-3:
                        factor = min(8.0, max(1.5, (last / done[-3][3]) ** 0.5))
                    finish = elapsed + last * factor
                    if self._unstable and can_extend:
                        room, why = ext, "não cabe no teto estendido"
                    elif self._stable(done):
                        room, why = cap * b.stable_fraction, "lance estável"
                    else:
                        room, why = cap, "próxima camada não cabe no teto"
                    if finish > room - b.safety:
                        reason = why
                        break
                # A camada 1 sempre termina (custa milissegundos): garante um lance e
                # um escore para a regra de desistência.
                if d > 1:
                    self._deadline = t0 + cap - b.safety
                    self._extend_to = t0 + ext - b.safety if can_extend else None
                else:
                    self._deadline = self._extend_to = None
                t_iter = time.monotonic()
                prev = done[-1][2] if done else None
                best_move, best_real, _ = self._root_aspirated(state, moves, d, prev)
                done.append((d, best_move, best_real, time.monotonic() - t_iter))
                self._prev_iter_score = best_real
                self._unstable = self._is_unstable(done)
                moves = [best_move] + [m for m in moves if m != best_move]
                if abs(best_real) >= MATE_SCORE - MAX_PLY:
                    reason = "mate"
                    break
        except _Timeout as stop:
            while state.ply > start:  # desfaz os lances que a busca deixou no meio
                state.pop()
            partial = stop.args[0] if stop.args else None
            if partial is not None:  # a camada interrompida já achou algo
                best_move, best_real = partial
                if self._must_rescue(moves, best_move, best_real, self._prev_iter_score):
                    # Tempo já reservado por ``_root`` quando o lance despencou.
                    self._extend_to = None
                    self._deadline = time.monotonic() + cap * RESCUE_FRACTION
                    best_move, best_real = self._rescue(state, moves, best_real, d)
            reason = "tempo"
        finally:
            self._deadline = self._extend_to = None
        seconds = time.monotonic() - t0
        extended = seconds > cap
        if extended:
            self.extensions_used += 1
        self.last_score = best_real
        self.last_info = {
            "seconds": seconds,
            "depth": done[-1][0] if done else 0,
            "nodes": self.nodes - nodes0,
            "cap": cap,
            "extended": extended,
            "extensions_used": self.extensions_used,
            "stop": reason,
        }
        return best_move

    def _stable(self, done: list) -> bool:
        n = self.config.budget.stable_depths
        if len(done) < n:
            return False
        if self.config.stable_drop:
            pico = max(score for _, _, score, _ in done[-STABLE_WINDOW:])
            if done[-1][2] <= pico - STABLE_DROP:
                return False
        last = done[-n:]
        return len({m for _, m, _, _ in last}) == 1 and not self._unstable

    def _is_unstable(self, done: list) -> bool:
        b = self.config.budget
        if len(done) < 2 or done[-1][0] < b.unstable_from_depth:
            return False
        (_, m1, s1, _), (_, m0, s0, _) = done[-2], done[-1]
        return m0 != m1 or s0 <= s1 - b.drop_cp

    def _root_aspirated(
        self, state: GameState, moves: list[Move], depth: int, prev: Optional[float]
    ) -> tuple[Move, float, float]:
        """Camada da raiz com janela de aspiração (Gillogly 1972, "The Technology Chess
        Program", *Artificial Intelligence* 3:145-163; Marsland 1986): em vez de buscar
        com janela infinita, a camada começa com ``prev ± ASPIRATION_WINDOW`` em torno
        do escore da camada anterior, o que corta mais. Se o resultado cai fora da
        janela, a camada é refeita com janela infinita."""
        if (
            not self.config.aspiration
            or prev is None
            or self.config.noise
            or depth < ASPIRATION_MIN_DEPTH
            or abs(prev) >= MATE_SCORE - MAX_PLY
        ):
            return self._root(state, moves, depth)
        lo, hi = prev - ASPIRATION_WINDOW, prev + ASPIRATION_WINDOW
        best_move, best_real, best_score = self._root(state, moves, depth, lo, hi)
        if best_score == -INF or best_real >= hi:  # caiu fora da janela
            return self._root(state, moves, depth)
        return best_move, best_real, best_score

    def _root(
        self, state: GameState, moves: list[Move], depth: int, lo: float = -INF, hi: float = INF
    ) -> tuple[Move, float, float]:
        """Busca na raiz até ``depth``; devolve (lance, escore real, escore com ruído).

        ``lo`` e ``hi`` são a janela (aspiração); com janela finita, nenhum lance acima
        de ``lo`` devolve escore ``-INF``. Com tempo esgotado levanta ``_Timeout`` com
        o melhor (lance, escore real) entre os lances já buscados por completo nesta
        camada, ou None."""
        noise = self.config.noise
        best_move, best_score, best_real = moves[0], -INF, -INF
        for i, move in enumerate(moves):
            # Um lance só pode superar o melhor (já com ruído) se o valor real passar de
            # best_score - noise. Abaixo desse piso o alfa-beta devolve só um limite
            # superior, e nem o maior ruído possível o faria vencer. O ruído entra
            # apenas na comparação, nunca em alpha, e não se aplica a mates.
            alpha = max(best_score - noise, lo)
            try:
                score = self._busca_lance(state, move, depth, alpha, hi)
            except _Timeout:
                found = (best_move, best_real) if best_score > -INF else None
                raise _Timeout(found) from None
            if i == 0 and self.config.rescue and self.config.budget is not None:
                self._reserve_rescue(score)
            if self._extend_to is not None and depth >= self._unstable_depth():
                if i == 0:
                    prev = self._prev_iter_score
                    if prev is not None and score <= prev - self.config.budget.drop_cp:
                        self._unstable = True  # o lance da camada anterior piorou muito
                elif score > alpha and best_score > -INF:
                    self._unstable = True  # outro lance passou à frente
            if score <= alpha:
                continue
            real = score
            if noise and abs(score) < MATE_SCORE - MAX_PLY:
                score += self.rng.uniform(-noise, noise)
            if score > best_score:
                best_move, best_score, best_real = move, score, real
        return best_move, best_real, best_score

    def _busca_lance(
        self, state: GameState, move: Move, depth: int, alpha: float, beta: float
    ) -> float:
        """Nota de um lance da raiz, no núcleo em C ou no Python. Levanta ``_Timeout``."""
        if not self._em_c:
            state.push(move)
            score = -self._negamax(state, depth - 1, -beta, -alpha, 1, self.check_extensions)
            state.pop()
            return score
        lib, m, now = self._nucleo.lib, self._nucleo.m, time.monotonic()
        lib.motor_conta_nos(m, self.nodes)
        lib.motor_limites(
            m,
            INF if self._deadline is None else self._deadline - now,
            INF if self._extend_to is None else self._extend_to - now,
            self._unstable,
            INF if self._node_cap is None else self._node_cap,
        )
        score = lib.motor_busca(m, move, depth, alpha, beta, self.check_extensions)
        self.nodes = int(lib.motor_nos(m))
        if lib.motor_estendeu(m):
            self._deadline, self._extend_to = self._extend_to, None
        if lib.motor_parou(m):
            raise _Timeout
        return score

    def _reserve_rescue(self, score: float) -> None:
        """O lance da camada anterior despencou: adianta os tetos para o resgate caber neles."""
        prev = self._prev_iter_score
        if prev is None or score > prev - RESCUE_DROP or self._deadline is None:
            return
        reserve = self.caps()[0] * RESCUE_FRACTION
        self._deadline -= reserve
        if self._extend_to is not None:
            self._extend_to -= reserve

    def _unstable_depth(self) -> int:
        b = self.config.budget
        return b.unstable_from_depth if b is not None else MAX_PLY

    def _tick(self) -> None:
        self.nodes += 1
        if self._node_cap is not None and self.nodes > self._node_cap:
            raise _Timeout
        if (
            self._deadline is not None
            and self.nodes % _CLOCK_EVERY == 0
            and time.monotonic() > self._deadline
        ):
            if self._extend_to is not None and self._unstable:
                self._deadline, self._extend_to = self._extend_to, None  # usa a extensão
                return
            raise _Timeout

    def _negamax(
        self,
        state: GameState,
        depth: int,
        alpha: float,
        beta: float,
        ply: int,
        extensions: int,
        null_ok: bool = True,
    ) -> float:
        self._tick()
        if state.is_repetition():
            return self._draw_score(ply)
        # Extensão em xeque: o lado em xeque tem poucas respostas, então olhar um
        # meio-lance a mais custa pouco e evita julgar a posição no meio de um ataque.
        # ``extensions`` limita quantas vezes isso acontece numa mesma linha.
        in_check = state.is_check()
        if extensions and in_check:
            depth += 1
            extensions -= 1
        # Mate e afogamento vêm antes de tudo. No horizonte e antes da tabela, basta saber
        # se existe algum lance legal, sem gerar a lista (S3.1 da revisão de 2026-12-21):
        # a árvore é a mesma de quando a lista era gerada aqui.
        has_move = getattr(state, "has_legal_move", None)
        if depth <= 0:
            if not (has_move() if has_move else state.legal_moves()):
                return -(MATE_SCORE - ply) if in_check else self._draw_score(ply)
            return self._quiescence(state, alpha, beta, ply, self.quiescence_depth)
        if not self.config.heuristics:
            moves = state.legal_moves()
            if not moves:
                return -(MATE_SCORE - ply) if in_check else self._draw_score(ply)
            for move in self._ordered(state, moves):
                state.push(move)
                score = -self._negamax(state, depth - 1, -beta, -alpha, ply + 1, extensions)
                state.pop()
                if score >= beta:
                    return score
                if score > alpha:
                    alpha = score
            return alpha

        key = state.key()
        entry = self._tt.get(key)
        tt_move = None
        if entry is not None:
            e_depth, e_score, e_flag, tt_move = entry
            if e_depth >= depth:
                score = _from_tt(e_score, ply)
                if (
                    e_flag == _EXACT
                    or (e_flag == _LOWER and score >= beta)
                    or (e_flag == _UPPER and score <= alpha)
                ) and (has_move() if has_move else state.legal_moves()):
                    return score
        moves = state.legal_moves()
        if not moves:
            return -(MATE_SCORE - ply) if in_check else self._draw_score(ply)
        # Futilidade (ver ``SearchConfig.futility``): só em janela nula e longe de mate.
        futile = False
        if (
            self.config.futility
            and depth <= FUTILITY_REVERSE_DEPTH
            and not in_check
            and beta - alpha <= NULL_WINDOW
            and abs(beta) < MATE_SCORE - MAX_PLY
        ):
            static = self._static(state)
            if null_ok and static - FUTILITY_MARGIN * depth >= beta:
                return static
            if depth <= FUTILITY_DEPTH and static + FUTILITY_MARGIN * depth <= alpha:
                futile = True
        # Poda por lance nulo (Beal 1990, "A generalised quiescence search algorithm",
        # *Artificial Intelligence* 43:85-98; Donninger 1993, *ICCA Journal* 16(3):137-143):
        # se mesmo passando a vez a posição ainda bate beta numa busca R meios-lances mais
        # rasa, um lance de verdade quase certamente também bate, e o nó é cortado. Fica
        # de fora em xeque, logo depois de outro lance nulo, perto de mate e sem peças
        # além de peões (zugzwang, onde passar a vez seria melhor que qualquer lance).
        if (
            self.config.null_move
            and null_ok
            and depth >= NULL_MIN_DEPTH
            and not in_check
            and abs(beta) < MATE_SCORE - MAX_PLY
            and state.has_non_pawn_material(state.white_to_move)
        ):
            r = NULL_REDUCTION + (1 if depth >= 6 else 0)
            state.push_null()
            score = -self._negamax(
                state, depth - 1 - r, -beta, -beta + 1, ply + 1, extensions, null_ok=False
            )
            state.pop()
            if score >= beta:
                return beta if score >= MATE_SCORE - MAX_PLY else score
        alpha0, best_move = alpha, None
        # Redução de lances tardios (LMR; Heinz 2000, *Scalable Search in Computer
        # Chess*, cap. 5; Levy, Broughton e Taylor 1989 para a ideia de reduzir lances
        # mal ordenados): com boa ordenação, os lances quietos do fim da lista quase
        # nunca são o melhor. Eles são buscados um meio-lance mais raso (dois, bem no
        # fim e com profundidade sobrando) com janela nula; só se um deles passa de
        # alpha é buscado de novo na profundidade cheia. Nunca em xeque, nem no lance
        # que dá xeque, captura ou promove, nem nos killers e no lance da tabela.
        lmr = self.config.lmr and depth >= LMR_MIN_DEPTH and not in_check
        pvs = self.config.pvs
        killers_here = self._killers.get(ply, ()) if lmr else ()
        bad_captures: set = set()
        ordered = self._ordered_heuristic(state, moves, ply, tt_move, bad_captures)
        # Índice a partir do qual os lances quietos são cortados (``SearchConfig.late_prune``).
        late = INF
        if (
            self.config.late_prune
            and depth <= LATE_PRUNE_DEPTH
            and not in_check
            and beta - alpha <= NULL_WINDOW
            and abs(alpha) < MATE_SCORE - MAX_PLY
        ):
            late = LATE_PRUNE_BASE + depth * depth
        for i, move in enumerate(ordered):
            quiet = not (state.is_capture(move) or state.is_promotion(move))
            state.push(move)
            if quiet and ((futile and i > 0) or i >= late) and not state.is_check():
                state.pop()
                continue
            reduce = 0
            if (
                lmr
                and (quiet or move in bad_captures)
                and i >= LMR_FULL_MOVES
                and move != tt_move
                and move not in killers_here
                and not state.is_check()
            ):
                if self.config.lmr_log:
                    reduce = log_reduction(depth, i)
                else:
                    reduce = 2 if (i >= 2 * LMR_FULL_MOVES and depth >= 6) else 1
            if pvs and i > 0:
                # Janela nula (com a redução, se houver); refaz com a janela inteira e a
                # profundidade cheia só se o lance passou de alpha.
                score = -self._negamax(
                    state, depth - 1 - reduce, -alpha - 1, -alpha, ply + 1, extensions
                )
                if score > alpha and (reduce or score < beta):
                    score = -self._negamax(state, depth - 1, -beta, -alpha, ply + 1, extensions)
            elif reduce:
                score = -self._negamax(
                    state, depth - 1 - reduce, -alpha - 1, -alpha, ply + 1, extensions
                )
                if score > alpha:
                    score = -self._negamax(state, depth - 1, -beta, -alpha, ply + 1, extensions)
            else:
                score = -self._negamax(state, depth - 1, -beta, -alpha, ply + 1, extensions)
            state.pop()
            if score >= beta:
                if quiet:
                    killers = self._killers.setdefault(ply, [])
                    if move not in killers:
                        killers.insert(0, move)
                        del killers[2:]
                    hkey = (state.white_to_move, move)
                    self._history[hkey] = self._history.get(hkey, 0) + depth * depth
                self._store(key, depth, score, _LOWER, move, ply)
                return score
            if score > alpha:
                alpha, best_move = score, move
        self._store(key, depth, alpha, _EXACT if alpha > alpha0 else _UPPER, best_move, ply)
        return alpha

    def _store(self, key, depth: int, score: float, flag: int, move, ply: int) -> None:
        if type(self._tt) is FixedTT:
            self._tt.store(key, depth, _to_tt(score, ply), flag, move)
            return
        if len(self._tt) >= _TT_MAX:
            self._tt.clear()
        old = self._tt.get(key)
        if old is not None and old[0] > depth:
            return  # mantém a entrada mais funda
        if move is None and old is not None:
            move = old[3]
        self._tt[key] = (depth, _to_tt(score, ply), flag, move)

    def _ordered_heuristic(
        self, state: GameState, moves: list[Move], ply: int, tt_move, bad_captures=None
    ) -> list:
        """Lance da tabela primeiro, depois capturas e promoções (MVV-LVA), killers e
        os lances quietos pela history. Com ``order_see``, as capturas que perdem na troca
        estática vão para depois dos killers e entram em ``bad_captures``."""
        killers = self._killers.get(ply, ())
        history = self._history
        white = state.white_to_move
        see = None
        if self.config.order_see:
            see = getattr(state, "see", None)
            if see is None:
                raise RuntimeError(
                    "order_see=True, mas o backend não tem see() (use o backend chess_engine)"
                )

        def key(move: Move) -> float:
            if move == tt_move:
                return -1e12
            victim = state.captured_piece(move)
            promotion = state.is_promotion(move)
            if victim or promotion:
                if see is not None and victim and not promotion and see(move) < 0:
                    if bad_captures is not None:
                        bad_captures.add(move)
                    attacker = _ORDER_VALUE[state.moving_piece(move)]
                    return -1e7 - 10 * _ORDER_VALUE[victim] + attacker
                score = 1e9 + 90 * promotion
                if victim:
                    attacker = _ORDER_VALUE[state.moving_piece(move)]
                    score += 10 * _ORDER_VALUE[victim] - attacker + 100
                return -score
            if move in killers:
                return -1e8 + killers.index(move)
            return -history.get((white, move), 0)

        return sorted(moves, key=key)

    def _draw_score(self, ply: int) -> float:
        """Empate visto do lado a jogar no nó: ruim para a raiz, bom para o adversário."""
        return -self.contempt if ply % 2 == 0 else self.contempt

    def _quiescence(
        self, state: GameState, alpha: float, beta: float, ply: int, qdepth: int
    ) -> float:
        if self.config.qs_evasions and qdepth > QS_EVASION_FLOOR and state.is_check():
            return self._qs_evasions(state, alpha, beta, ply, qdepth)
        stand_pat = self._static(state)
        if qdepth <= 0 or stand_pat >= beta:
            return stand_pat
        if stand_pat > alpha:
            alpha = stand_pat
        gen = getattr(state, "legal_captures", None)  # gerador só de capturas, se houver
        if gen is not None:
            captures = gen()
        else:
            captures = [
                m for m in state.legal_moves() if state.is_capture(m) or state.is_promotion(m)
            ]
        see = getattr(state, "see", None) if self.config.qs_see else None
        if self.config.qs_see and see is None:
            raise RuntimeError(
                "qs_see=True, mas o backend não tem see(): a quiescência mudaria em silêncio "
                "(use o backend chess_engine ou qs_see=False)"
            )
        genes = self.genome.genes
        ordered = self._ordered(state, captures)
        quiet: tuple | set = ()
        if self.config.qs_checks and self.config.qs_evasions and qdepth == self.quiescence_depth:
            caps = set(captures)
            quiet = {m for m in state.legal_moves() if m not in caps and state.gives_check(m)}
            ordered += sorted(quiet, key=state.uci)
        for move in ordered:
            if see is not None and not state.is_promotion(move) and move not in quiet:
                victim = state.captured_piece(move)
                if stand_pat + genes[_GENE_OF[victim]] + DELTA_MARGIN < alpha:
                    continue  # poda delta: nem ganhando a peça chega a alpha
                if see(move) < 0:
                    continue  # a troca na casa perde material
            self._tick()
            state.push(move)
            score = -self._quiescence(state, -beta, -alpha, ply + 1, qdepth - 1)
            state.pop()
            if score >= beta:
                return score
            if score > alpha:
                alpha = score
        return alpha

    def _qs_evasions(
        self, state: GameState, alpha: float, beta: float, ply: int, qdepth: int
    ) -> float:
        """Quiescência com o lado a jogar em xeque: todas as defesas, sem posição parada."""
        moves = state.legal_moves()
        if not moves:
            return -(MATE_SCORE - ply)
        best = -float("inf")
        for move in self._ordered(state, moves):
            self._tick()
            state.push(move)
            score = -self._quiescence(state, -beta, -alpha, ply + 1, qdepth - 1)
            state.pop()
            if score > best:
                best = score
            if score >= beta:
                return score
            if score > alpha:
                alpha = score
        return best

    @staticmethod
    def _ordered(state: GameState, moves: list[Move]) -> list[Move]:
        """Capturas primeiro, por MVV-LVA (vítima mais valiosa, agressor menos valioso)."""

        def key(move: Move) -> int:
            victim = state.captured_piece(move)
            score = 0
            if victim:
                score = 10 * _ORDER_VALUE[victim] - _ORDER_VALUE[state.moving_piece(move)] + 100
            if state.is_promotion(move):
                score += 90
            return -score

        return sorted(moves, key=key)


def _to_tt(score: float, ply: int) -> float:
    """Mate guardado como distância a partir do nó, não da raiz."""
    if score >= MATE_SCORE - MAX_PLY:
        return score + ply
    if score <= -(MATE_SCORE - MAX_PLY):
        return score - ply
    return score


def _from_tt(score: float, ply: int) -> float:
    if score >= MATE_SCORE - MAX_PLY:
        return score - ply
    if score <= -(MATE_SCORE - MAX_PLY):
        return score + ply
    return score
