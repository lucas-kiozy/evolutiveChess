"""Avaliação ampla (2026-12-29): ataque ao rei, ameaças e pesos por fase da partida.

Por que existe: numa partida do Lucas com o rei exposto, a luna-v8 dava +8,2 onde o Stockfish
16 dá +1,8 e sugeria os dois erros decisivos. A avaliação de ``luna.evaluation`` só conhece o
rei pelo escudo de peões e pelas colunas abertas, com ~7 cp cada. Esta soma a ela o que faltava:

- **Ataque ao rei**: peças que batem na zona do rei (a casa dele e as vizinhas), com peso por
  tipo e por quantas atacam juntas (esquema clássico de "attacking king zone", Chess
  Programming Wiki, prática de motores), e **xeques seguros**, que o adversário poderia dar de
  uma casa que ninguém defende. Só contam com a dama do atacante no tabuleiro.
- **Ameaças**: peça atacada por peão, peça maior atacada por menor, dama por torre e peça
  indefesa atacada, com pesos diferentes para quem tem a vez e para quem espera.
- **Pesos por fase**: cada termo tem um valor de meio-jogo e um de final, interpolados pelo
  material restante, no lugar da troca brusca de ``evaluation``.
- Mobilidade por tipo de peça, peão atrasado e passado livre, protegido e disputado pelos reis.

Os pesos (``PESOS``) ficam em ``Genome.ampla``. Eles foram ajustados para imitar a nota do
Stockfish 16, por regressão logística: é a evolução assistida por mentor de David, van den
Herik, Koppel e Netanyahu (2014, IEEE Trans. Evol. Comput. 18(5):779-789), com um otimizador
determinístico no lugar do algoritmo genético, porque a nota é linear nos pesos. Um genoma sem
``ampla`` usa ``luna.evaluation`` e joga como sempre.
"""

from __future__ import annotations

from chess_engine.tables import KING_ATTACKS, KNIGHT_ATTACKS, PAWN_ATTACKS, RAYS
from luna.evaluation import PST_WHITE

_FASE = (
    ["peao", "cavalo", "bispo", "torre", "dama", "tabela", "tabela_rei"]
    + ["mob_cavalo", "mob_bispo", "mob_torre", "mob_dama"]
    + ["par_bispos", "torre_aberta", "torre_semiaberta"]
    + ["dobrado", "isolado", "atrasado"]
    + [f"passado{r}" for r in range(1, 7)]
    + ["passado_livre", "passado_protegido", "passado_reis", "vez"]
)
_SEM_FASE = (
    ["rei_ataque", "xeque_cavalo", "xeque_bispo", "xeque_torre", "xeque_dama"]
    + ["rei_escudo", "rei_coluna"]
    + [
        f"{n}_{q}"
        for n in ("menor_por_peao", "maior_por_peao", "maior_por_menor", "dama_por_torre")
        + ("peao_pendurado", "menor_pendurada", "maior_pendurada")
        for q in ("vez", "espera")
    ]
)
#: Nomes dos pesos, em centipeões; ``_mj`` = meio-jogo, ``_f`` = final.
PESOS: tuple[str, ...] = tuple([f"{n}_{x}" for n in _FASE for x in ("mj", "f")] + _SEM_FASE)
#: Correções por casa, opcionais: 64 valores em centipeões por peça e fase, do ponto de vista das
#: brancas (índice 0 = a1, 63 = h8), somados à tabela da peça. Sem elas, a avaliação não muda.
TABELAS: tuple[str, ...] = tuple(
    f"casas_{n}_{x}"
    for n in ("peao", "cavalo", "bispo", "torre", "dama", "rei")
    for x in ("mj", "f")
)

#: Unidades de ataque por tipo de peça e porcentagem pelo número de atacantes.
_UNIDADES = (0, 0, 2, 2, 3, 5, 0)
_JUNTAS = (0.0, 0.0, 0.5, 0.75, 0.88, 0.94, 0.97) + (0.99,) * 12
_FASE_DE = (0, 0, 1, 1, 2, 4, 0)
_NOMES = (None, "peao", "cavalo", "bispo", "torre", "dama", "rei")
_LETRA = (None, "P", "N", "B", "R", "Q")
_DIRECOES = (None, None, None, (4, 5, 6, 7), (0, 1, 2, 3), (0, 1, 2, 3, 4, 5, 6, 7))
#: _ZONA[rei][casa] = 1 se a casa é a do rei ou vizinha dela.
_ZONA = [bytes(int(s == k or s in KING_ATTACKS[k]) for s in range(64)) for k in range(64)]
#: Distância entre casas em lances de rei.
_DIST = [
    [max(abs((a & 7) - (b & 7)), abs((a >> 3) - (b >> 3))) for b in range(64)] for a in range(64)
]


class Pesos:
    """Pesos de ``Genome.ampla`` em tabelas, uma vez por genoma."""

    def __init__(self, d: dict):
        desconhecidos = set(d) - set(PESOS) - set(TABELAS)
        if desconhecidos:
            raise ValueError(f"pesos desconhecidos na avaliação ampla: {sorted(desconhecidos)}")
        g = {n: float(d.get(n, 0.0)) for n in PESOS}
        casas = {n: [float(x) for x in d.get(n, (0.0,) * 64)] for n in TABELAS}
        for n, v in casas.items():
            if len(v) != 64:
                raise ValueError(f"{n} precisa de 64 valores, um por casa; tem {len(v)}")
        # tabela[peça + 6][casa]: valor + tabela peça-casa, com sinal (brancas positivo)
        self.mj = [[0.0] * 64 for _ in range(13)]
        self.f = [[0.0] * 64 for _ in range(13)]
        for x, tab in (("mj", self.mj), ("f", self.f)):
            for k in range(1, 7):
                extra = casas[f"casas_{_NOMES[k]}_{x}"]
                for s in range(64):
                    if k < 6:
                        v = g[f"{_NOMES[k]}_{x}"] + g[f"tabela_{x}"] * PST_WHITE[_LETRA[k]][s]
                    else:
                        v = g[f"tabela_rei_{x}"] * PST_WHITE["K" if x == "mj" else "K_END"][s]
                    v += extra[s]
                    tab[6 + k][s] = v
                    tab[6 - k][s ^ 56] = -v
        self.mob = tuple(
            (0.0, 0.0)
            if not 2 <= k <= 5
            else (g[f"mob_{_NOMES[k]}_mj"], g[f"mob_{_NOMES[k]}_f"])
            for k in range(7)
        )
        par = lambda n: (g[n + "_mj"], g[n + "_f"])  # noqa: E731
        self.par_bispos, self.aberta = par("par_bispos"), par("torre_aberta")
        self.semi, self.dobrado = par("torre_semiaberta"), par("dobrado")
        self.isolado, self.atrasado = par("isolado"), par("atrasado")
        self.passado = tuple(par(f"passado{r}") if 1 <= r <= 6 else (0.0, 0.0) for r in range(8))
        self.livre, self.protegido = par("passado_livre"), par("passado_protegido")
        self.reis, self.vez = par("passado_reis"), par("vez")
        self.ataque = g["rei_ataque"]
        self.xeques = (g["xeque_cavalo"], g["xeque_bispo"], g["xeque_torre"], g["xeque_dama"])
        self.escudo, self.coluna = g["rei_escudo"], g["rei_coluna"]
        # ameaças: [quem espera, quem tem a vez]
        a = lambda n: (g[n + "_espera"], g[n + "_vez"])  # noqa: E731
        self.por_peao = (None, None, *[a("menor_por_peao")] * 2, *[a("maior_por_peao")] * 2)
        self.por_menor, self.por_torre = a("maior_por_menor"), a("dama_por_torre")
        self.pendurada = (
            None,
            a("peao_pendurado"),
            *[a("menor_pendurada")] * 2,
            *[a("maior_pendurada")] * 2,
        )


def avalia(squares, brancas_jogam: bool, w: Pesos) -> float:
    """Nota em centipeões do ponto de vista das brancas, sem o "mop-up" dos finais."""
    mj = f = resto = 0.0
    fase = 0
    tab_mj, tab_f = w.mj, w.f
    kw = kb = 0
    att_w, att_b = [0] * 64, [0] * 64  # bit k = atacada por peça do tipo k
    pecas = []
    peoes_w, peoes_b = [], []
    # Por coluna (índice = coluna + 1, com sentinelas), em fileiras relativas a cada lado: o
    # peão mais recuado (9 = nenhum) e a contagem.
    recuado_w, recuado_b = [9] * 10, [9] * 10
    cont_w, cont_b = [0] * 10, [0] * 10
    bispos_w = bispos_b = damas_w = damas_b = 0

    for s in range(64):
        p = squares[s]
        if not p:
            continue
        mj += tab_mj[p + 6][s]
        f += tab_f[p + 6][s]
        if p == 1:
            c, r = (s & 7) + 1, s >> 3
            peoes_w.append(s)
            cont_w[c] += 1
            if r < recuado_w[c]:
                recuado_w[c] = r
            for t in PAWN_ATTACKS[1][s]:
                att_w[t] |= 2
        elif p == -1:
            c, r = (s & 7) + 1, 7 - (s >> 3)
            peoes_b.append(s)
            cont_b[c] += 1
            if r < recuado_b[c]:
                recuado_b[c] = r
            for t in PAWN_ATTACKS[-1][s]:
                att_b[t] |= 2
        elif p == 6:
            kw = s
        elif p == -6:
            kb = s
        else:
            pecas.append(s)
            if p > 0:
                fase += _FASE_DE[p]
                if p == 3:
                    bispos_w += 1
                elif p == 5:
                    damas_w += 1
            else:
                fase += _FASE_DE[-p]
                if p == -3:
                    bispos_b += 1
                elif p == -5:
                    damas_b += 1

    # Mobilidade (casas que não são de peça própria nem atacadas por peão inimigo), torres em
    # coluna aberta e unidades de ataque à zona do rei inimigo.
    zona_b, zona_w = _ZONA[kb], _ZONA[kw]
    un_w = un_b = n_w = n_b = 0
    for s in pecas:
        p = squares[s]
        if p > 0:
            k, cor, att, contra, zona = p, 1, att_w, att_b, zona_b
        else:
            k, cor, att, contra, zona = -p, -1, att_b, att_w, zona_w
        bit = 1 << k
        mob = toca = 0
        if k == 2:
            for t in KNIGHT_ATTACKS[s]:
                att[t] |= bit
                toca += zona[t]
                if squares[t] * cor <= 0 and not contra[t] & 2:
                    mob += 1
        else:
            for d in _DIRECOES[k]:
                for t in RAYS[d][s]:
                    att[t] |= bit
                    toca += zona[t]
                    q = squares[t]
                    if q * cor <= 0 and not contra[t] & 2:
                        mob += 1
                    if q:
                        break
            if k == 4:
                c = (s & 7) + 1
                proprios, deles = (cont_w, cont_b) if cor > 0 else (cont_b, cont_w)
                if not proprios[c]:
                    a, b = w.semi if deles[c] else w.aberta
                    mj += cor * a
                    f += cor * b
        a, b = w.mob[k]
        mj += cor * mob * a
        f += cor * mob * b
        if toca:
            if cor > 0:
                un_w += _UNIDADES[k] * toca
                n_w += 1
            else:
                un_b += _UNIDADES[k] * toca
                n_b += 1
    for t in KING_ATTACKS[kw]:
        att_w[t] |= 64
    for t in KING_ATTACKS[kb]:
        att_b[t] |= 64

    par = (bispos_w >= 2) - (bispos_b >= 2)
    if par:
        mj += par * w.par_bispos[0]
        f += par * w.par_bispos[1]

    # Peões
    for cor, peoes, cont, recuado, recuado_deles, rei, rei_deles, att in (
        (1, peoes_w, cont_w, recuado_w, recuado_b, kw, kb, att_w),
        (-1, peoes_b, cont_b, recuado_b, recuado_w, kb, kw, att_b),
    ):
        a = b = 0.0
        for s in peoes:
            c = (s & 7) + 1
            r = s >> 3 if cor > 0 else 7 - (s >> 3)
            if cont[c] > 1:
                a += w.dobrado[0]
                b += w.dobrado[1]
            if not cont[c - 1] and not cont[c + 1]:
                a += w.isolado[0]
                b += w.isolado[1]
            elif recuado[c - 1] > r and recuado[c + 1] > r:
                a += w.atrasado[0]
                b += w.atrasado[1]
            # Passado: nenhum peão inimigo à frente nas três colunas. O mais recuado dele, visto
            # do nosso lado, é o da fileira 7 - recuado (9 = nenhum vira -2).
            if (
                7 - recuado_deles[c - 1] <= r
                and 7 - recuado_deles[c] <= r
                and 7 - recuado_deles[c + 1] <= r
            ):
                x = w.passado[r]
                a += x[0]
                b += x[1]
                if not squares[s + 8 * cor]:
                    a += (r - 1) * w.livre[0]
                    b += (r - 1) * w.livre[1]
                if att[s] & 2:
                    a += w.protegido[0]
                    b += w.protegido[1]
                fim = (s & 7) + (56 if cor > 0 else 0)
                x = (_DIST[rei_deles][fim] - _DIST[rei][fim]) * (r - 1)
                a += x * w.reis[0]
                b += x * w.reis[1]
        mj += cor * a
        f += cor * b

    # Ataque ao rei, só com a dama do atacante no tabuleiro
    if damas_w:
        resto += _pressao(squares, 1, kb, un_w, n_w, att_w, att_b, peoes_b, cont_b, w)
    if damas_b:
        resto -= _pressao(squares, -1, kw, un_b, n_b, att_b, att_w, peoes_w, cont_w, w)

    # Ameaças a peças e peões; valem negativo para o dono da peça atacada (pesos < 0)
    for s in pecas:
        p = squares[s]
        if p > 0:
            k, cor, a, d, vez = p, 1, att_b[s], att_w[s], brancas_jogam
        else:
            k, cor, a, d, vez = -p, -1, att_w[s], att_b[s], not brancas_jogam
        if not a:
            continue
        if a & 2:
            resto += cor * w.por_peao[k][vez]
        elif k >= 4 and a & 12:
            resto += cor * w.por_menor[vez]
        elif k == 5 and a & 16:
            resto += cor * w.por_torre[vez]
        elif not d:
            resto += cor * w.pendurada[k][vez]
    for s in peoes_w:
        if att_b[s] and not att_w[s]:
            resto += w.pendurada[1][brancas_jogam]
    for s in peoes_b:
        if att_w[s] and not att_b[s]:
            resto -= w.pendurada[1][not brancas_jogam]

    if brancas_jogam:
        mj += w.vez[0]
        f += w.vez[1]
    else:
        mj -= w.vez[0]
        f -= w.vez[1]
    if fase > 24:
        fase = 24
    return (mj * fase + f * (24 - fase)) / 24.0 + resto


def _pressao(squares, cor, rei, unidades, n, att, defesa, peoes, cont, w) -> float:
    """Pressão da cor ``cor`` (que tem dama) sobre o ``rei`` adversário, em centipeões."""
    total = w.ataque * unidades * _JUNTAS[n]
    # Xeques seguros: casas de onde a peça daria xeque, que ela alcança e ninguém defende, ou
    # que só o rei defende e mais de um tipo de peça ataca (o rei não pode capturar).
    xc = xb = xt = xd = 0
    for d in range(8):
        reta = d < 4
        for t in RAYS[d][rei]:
            q = squares[t]
            if q * cor > 0:
                break
            a = att[t]
            if a & 56:
                df = defesa[t]
                if not df or (df == 64 and a & (a - 1)):
                    if a & 32:
                        xd = 1
                    if reta:
                        if a & 16:
                            xt = 1
                    elif a & 8:
                        xb = 1
            if q:
                break
    for t in KNIGHT_ATTACKS[rei]:
        if att[t] & 4 and not defesa[t] and squares[t] * cor <= 0:
            xc = 1
            break
    x = w.xeques
    total += xc * x[0] + xb * x[1] + xt * x[2] + xd * x[3]
    # Escudo e colunas abertas do rei atacado (pesos negativos para o escudo)
    c, r = rei & 7, rei >> 3
    escudo = 0
    for s in peoes:
        dc = (s & 7) - c
        if -1 <= dc <= 1 and 1 <= ((s >> 3) - r) * -cor <= 2:
            escudo += 1
    abertas = 0
    for i in range(max(1, c), min(8, c + 2) + 1):
        if not cont[i]:
            abertas += 1
    return total + w.escudo * escudo + w.coluna * abertas
