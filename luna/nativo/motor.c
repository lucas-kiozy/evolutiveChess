/* Núcleo da busca da Luna em C: o mesmo cálculo de luna/search.py, só que mais rápido.
 *
 * O que está aqui: fazer e desfazer lances, gerar lances (chess_engine/board.py), a avaliação
 * ampla (luna/avaliacao_ampla.py) com o "mop-up" dos finais (luna/evaluation.py), a troca
 * estática (SEE), a tabela de transposição (FixedTT) e a busca abaixo da raiz (_negamax,
 * _quiescence, _qs_evasions). O que NÃO está: os pesos, o laço da raiz, o aprofundamento, o
 * resgate e o controle de tempo entre camadas. Tudo isso continua no Python (luna/search.py) e
 * no JavaScript (tabuleiro), que chamam motor_busca() uma vez por lance da raiz.
 *
 * Regra de manutenção: a árvore é idêntica à do Python (mesmo lance, nota e número de nós), com
 * os mesmos doubles somados na mesma ordem. Mudou uma regra em search.py, board.py ou
 * avaliacao_ampla.py, muda aqui junto; luna/tests/test_nativo.py acusa a diferença. Compile sem
 * -ffast-math e com -ffp-contract=off.
 *
 * Só vale para a busca oficial: lance nulo, LMR, PVS, qs_see, qs_evasions, order_see e tt_fixed
 * ligados e avaliação ampla. ``futility``, ``lmr_log`` e ``late_prune`` são opções (motor_monta). Sem libc, para
 * compilar em WebAssembly.
 *
 * Casas 0..63 (a1 = 0, h8 = 63); peças 1..6 = P N B R Q K, negativas para as pretas; lance =
 * origem | destino << 6 | promoção << 12. */
#ifndef __wasm__
#define _POSIX_C_SOURCE 199309L /* clock_gettime */
#endif
typedef unsigned long long u64;
typedef unsigned char u8;
typedef unsigned short u16;
typedef signed char i8;

#include "zobrist.h"

#define MATE 100000.0
#define MAX_PLY 1000
#define PERTO_DE_MATE (MATE - MAX_PLY)
#define INFINITO __builtin_inf()
#define SEM_LANCE (-1)

/* Constantes de luna/search.py */
#define NULL_MIN_DEPTH 3
#define NULL_REDUCTION 2
#define LMR_MIN_DEPTH 3
#define LMR_FULL_MOVES 4
#define LATE_PRUNE_DEPTH 4
#define LATE_PRUNE_BASE 4
#define DELTA_MARGIN 200.0
#define QS_EVASION_FLOOR (-2)
#define FUTILITY_REVERSE_DEPTH 3
#define FUTILITY_DEPTH 2
#define FUTILITY_MARGIN 120.0
#define NULL_WINDOW 1.5
#define CLOCK_EVERY 4096

#define MAX_PILHA 2048 /* lances desde a raiz mais o histórico para repetição */
#define MAX_KILLER 1100
#define BITS_NOTAS 18 /* cache de avaliação: 2^18 posições */

enum { EXATO, INFERIOR, SUPERIOR };

#ifdef __wasm__
#define API(nome) __attribute__((export_name(#nome)))
__attribute__((import_module("env"), import_name("agora"))) double agora(void);
#else
#define API(nome) __attribute__((visibility("default")))
#include <time.h>
static double agora(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return (double)t.tv_sec + (double)t.tv_nsec * 1e-9;
}
#endif

/* ---------- tabelas fixas, na mesma ordem de chess_engine/tables.py ---------- */
static i8 RAIO[8][64][8], CAVALO[64][9], REI[64][9], PEAO[2][64][3]; /* listas terminadas em -1 */
static i8 DIRECAO[64][64];
static u8 ZONA[64][64], DIST[64][64], ROQUE_PERDE[64];
static int pronto;
#define PEAO_DE(cor) PEAO[(cor) > 0]

static int absi(int x) { return x < 0 ? -x : x; }
static double absd(double x) { return x < 0 ? -x : x; }

static void monta_tabelas(void) {
    static const i8 DIR[8][2] = {{0, 1}, {0, -1}, {1, 0}, {-1, 0}, {1, 1}, {-1, 1}, {1, -1}, {-1, -1}};
    static const i8 CAV[8][2] = {{1, 2}, {2, 1}, {2, -1}, {1, -2}, {-1, -2}, {-2, -1}, {-2, 1}, {-1, 2}};
    if (pronto) return;
    for (int s = 0; s < 64; s++) {
        int c = s & 7, l = s >> 3, n = 0, k = 0;
        for (int b = 0; b < 64; b++) DIRECAO[s][b] = -1;
        for (int d = 0; d < 8; d++) {
            int m = 0;
            for (int x = c + DIR[d][0], y = l + DIR[d][1]; x >= 0 && x < 8 && y >= 0 && y < 8;
                 x += DIR[d][0], y += DIR[d][1]) {
                RAIO[d][s][m++] = (i8)(y * 8 + x);
                DIRECAO[s][y * 8 + x] = (i8)d;
            }
            RAIO[d][s][m] = -1;
            if (m) REI[s][k++] = RAIO[d][s][0];
            int x = c + CAV[d][0], y = l + CAV[d][1];
            if (x >= 0 && x < 8 && y >= 0 && y < 8) CAVALO[s][n++] = (i8)(y * 8 + x);
        }
        REI[s][k] = CAVALO[s][n] = -1;
        for (int cor = 0; cor < 2; cor++) {
            int y = l + (cor ? 1 : -1), m = 0;
            if (y >= 0 && y < 8) {
                if (c > 0) PEAO[cor][s][m++] = (i8)(y * 8 + c - 1);
                if (c < 7) PEAO[cor][s][m++] = (i8)(y * 8 + c + 1);
            }
            PEAO[cor][s][m] = -1;
        }
        for (int b = 0; b < 64; b++) {
            int dc = absi(c - (b & 7)), dl = absi(l - (b >> 3));
            DIST[s][b] = (u8)(dc > dl ? dc : dl);
            ZONA[s][b] = DIST[s][b] <= 1;
        }
        ROQUE_PERDE[s] = 15;
    }
    ROQUE_PERDE[4] = 12, ROQUE_PERDE[0] = 13, ROQUE_PERDE[7] = 14;
    ROQUE_PERDE[60] = 3, ROQUE_PERDE[56] = 7, ROQUE_PERDE[63] = 11;
    pronto = 1;
}

/* ---------- estado ---------- */
/* Pesos já em tabelas (luna.avaliacao_ampla.Pesos). Só doubles, nesta ordem: quem chama
 * preenche como um vetor (luna/nativo/__init__.py e o tabuleiro). Pares = {meio-jogo, final} ou
 * {quem espera, quem tem a vez}. */
typedef struct {
    double mj[13][64], f[13][64], mob[7][2], passado[8][2], por_peao[6][2], pendurada[6][2];
    double par_bispos[2], aberta[2], semi[2], dobrado[2], isolado[2], atrasado[2], livre[2];
    double protegido[2], reis[2], vez[2], por_menor[2], por_torre[2];
    double ataque, escudo, coluna, xeques[4];
    double valor[6], king_edge, king_proximity, contempt; /* genes; valor[0] = 0 */
} Pesos;

typedef struct { int lance, peca, captura, roque, ep, meios, xeque; u64 ep_chave, chave; } Desfaz;
typedef struct { u64 chave; double nota; int geracao; u16 lance; i8 prof; u8 tipo; } Entrada;
typedef struct { u64 chave; double nota; } Nota;

typedef struct {
    Pesos w;
    int casa[64], vez, roque, ep, meios, numero, rei[3] /* rei[cor + 1] */, xeque;
    u64 chave, ep_chave;
    Desfaz pilha[MAX_PILHA];
    u64 historico[MAX_PILHA];
    int topo, nh;
    int qdepth, futilidade, lmr_log, corta_tardios;
    int killer[MAX_KILLER][2], history[2][1 << 15];
    /* limites do lance */
    double prazo, estende; /* em segundos do relógio agora(); infinito = sem */
    int instavel, estendeu, parou;
    u64 nos, teto;
    int geracao, vale_desde;
    u64 mascara;
    Nota notas[1 << BITS_NOTAS];
    Entrada tt[]; /* 2 vagas por índice */
} Motor;

/* ---------- regras (chess_engine/board.py) ---------- */
static int atacada(const Motor *m, int s, int por) {
    const int *q = m->casa;
    const i8 *t;
    for (t = PEAO_DE(-por)[s]; *t >= 0; t++) if (q[*t] == por) return 1;
    for (t = CAVALO[s]; *t >= 0; t++) if (q[*t] == 2 * por) return 1;
    for (t = REI[s]; *t >= 0; t++) if (q[*t] == 6 * por) return 1;
    for (int d = 0; d < 8; d++) {
        int linha = (d < 4 ? 4 : 3) * por;
        for (t = RAIO[d][s]; *t >= 0; t++) {
            int p = q[*t];
            if (!p) continue;
            if (p == 5 * por || p == linha) return 1;
            break;
        }
    }
    return 0;
}

static int ep_legal(Motor *m, int de) {
    int *q = m->casa, us = m->vez, c = m->ep - 8 * us;
    q[de] = 0, q[c] = 0, q[m->ep] = us;
    int ok = !atacada(m, m->rei[us + 1], -us);
    q[m->ep] = 0, q[c] = -us, q[de] = us;
    return ok;
}

static u64 chave_ep(Motor *m) {
    if (m->ep < 0) return 0;
    for (const i8 *t = PEAO_DE(-m->vez)[m->ep]; *t >= 0; t++)
        if (m->casa[*t] == m->vez && ep_legal(m, *t)) return Z_EP[m->ep & 7];
    return 0;
}

/* Peças cravadas no rei de quem joga: crava[casa] = direção da cravada ou -1. Devolve quantas
 * peças de linha dão xeque; ``de`` recebe a casa da última. */
static int cravadas(const Motor *m, i8 *crava, int *de) {
    int us = m->vez, k = m->rei[us + 1], n = 0;
    __builtin_memset(crava, -1, 64);
    for (int d = 0; d < 8; d++) {
        int linha = d < 4 ? 4 : 3, propria = -1;
        for (const i8 *t = RAIO[d][k]; *t >= 0; t++) {
            int p = m->casa[*t] * us;
            if (!p) continue;
            if (p > 0) {
                if (propria >= 0) break;
                propria = *t;
                continue;
            }
            if (-p == 5 || -p == linha) {
                if (propria >= 0) crava[propria] = (i8)d;
                else n++, *de = *t;
            }
            break;
        }
    }
    return n;
}

static int gera(Motor *m, int *mv, int so_capturas) {
    int *q = m->casa, us = m->vez, them = -us, k = m->rei[us + 1];
    int n = 0, lim = so_capturas ? -1 : 0, xeque_de = -1;
    const i8 *t;
    i8 crava[64];
    int nx = cravadas(m, crava, &xeque_de);
    for (t = CAVALO[k]; *t >= 0; t++) if (q[*t] == 2 * them) nx++, xeque_de = *t;
    for (t = PEAO_DE(us)[k]; *t >= 0; t++) if (q[*t] == them) nx++, xeque_de = *t;
    q[k] = 0;
    for (t = REI[k]; *t >= 0; t++)
        if (q[*t] * us <= lim && !atacada(m, *t, them)) mv[n++] = k | *t << 6;
    q[k] = 6 * us;
    if (nx > 1) return n;
    u64 alvo = ~0ULL; /* em xeque: só capturar quem dá xeque ou interpor */
    if (nx) {
        alvo = 1ULL << xeque_de;
        int d = DIRECAO[k][xeque_de];
        if (d >= 0) for (t = RAIO[d][k]; *t != xeque_de; t++) alvo |= 1ULL << *t;
    }
    if (!nx && !so_capturas) {
        int b = us > 0 ? 0 : 56, torre = 4 * us; /* roques: pequeno e grande */
        if ((m->roque & (us > 0 ? 1 : 4)) && q[b + 7] == torre && !q[b + 5] && !q[b + 6] &&
            !atacada(m, b + 5, them) && !atacada(m, b + 6, them))
            mv[n++] = (b + 4) | (b + 6) << 6;
        if ((m->roque & (us > 0 ? 2 : 8)) && q[b] == torre && !q[b + 1] && !q[b + 2] && !q[b + 3] &&
            !atacada(m, b + 3, them) && !atacada(m, b + 2, them))
            mv[n++] = (b + 4) | (b + 2) << 6;
    }
    int frente = 8 * us, inicial = us > 0 ? 1 : 6, ultima = us > 0 ? 7 : 0;
    for (int s = 0; s < 64; s++) {
        int p = q[s] * us, c = crava[s];
        if (p <= 0 || p == 6) continue;
        if (p == 2) {
            if (c >= 0) continue;
            for (t = CAVALO[s]; *t >= 0; t++)
                if (q[*t] * us <= lim && (alvo >> *t & 1)) mv[n++] = s | *t << 6;
        } else if (p == 1) {
            int para[4], np = 0, x = s + frente;
            if (!q[x] && (!so_capturas || x >> 3 == ultima)) {
                para[np++] = x;
                if (!so_capturas && s >> 3 == inicial && !q[x + frente]) para[np++] = x + frente;
            }
            for (t = PEAO_DE(us)[s]; *t >= 0; t++) if (q[*t] * us < 0) para[np++] = *t;
            for (int i = 0; i < np; i++) {
                x = para[i];
                if (!(alvo >> x & 1) || (c >= 0 && DIRECAO[k][x] != c)) continue;
                if (x >> 3 == ultima) for (int r = 5; r >= 2; r--) mv[n++] = s | x << 6 | r << 12;
                else mv[n++] = s | x << 6;
            }
        } else {
            for (int d = p == 3 ? 4 : 0, ate = p == 4 ? 4 : 8; d < ate; d++)
                for (t = RAIO[d][s]; *t >= 0; t++) {
                    int v = q[*t] * us;
                    if (v > 0) break;
                    if ((v < 0 || !so_capturas) && (alvo >> *t & 1) && (c < 0 || DIRECAO[k][*t] == c))
                        mv[n++] = s | *t << 6;
                    if (v < 0) break;
                }
        }
    }
    if (m->ep >= 0)
        for (t = PEAO_DE(them)[m->ep]; *t >= 0; t++)
            if (q[*t] == us && ep_legal(m, *t)) mv[n++] = *t | m->ep << 6;
    return n;
}

static int tem_lance(Motor *m) {
    int mv[256], *q = m->casa, us = m->vez, k = m->rei[us + 1], de;
    const i8 *t;
    i8 crava[64];
    if (m->xeque) return gera(m, mv, 0) > 0;
    cravadas(m, crava, &de);
    for (int s = 0; s < 64; s++) {
        int p = q[s] * us, c = crava[s];
        if (p <= 0 || p == 6) continue;
        if (p == 2) {
            if (c >= 0) continue;
            for (t = CAVALO[s]; *t >= 0; t++) if (q[*t] * us <= 0) return 1;
        } else if (p == 1) {
            int x = s + 8 * us;
            if (!q[x] && (c < 0 || DIRECAO[k][x] == c)) return 1;
            for (t = PEAO_DE(us)[s]; *t >= 0; t++)
                if (q[*t] * us < 0 && (c < 0 || DIRECAO[k][*t] == c)) return 1;
        } else {
            for (int d = p == 3 ? 4 : 0, ate = p == 4 ? 4 : 8; d < ate; d++) {
                int x = RAIO[d][s][0];
                if (x >= 0 && q[x] * us <= 0 && (c < 0 || DIRECAO[k][x] == c)) return 1;
            }
        }
    }
    return gera(m, mv, 0) > 0;
}

static void guarda(Motor *m, int lance, int p, int c) {
    m->pilha[m->topo++] =
        (Desfaz){lance, p, c, m->roque, m->ep, m->meios, m->xeque, m->ep_chave, m->chave};
}

static void faz(Motor *m, int lance) {
    int *q = m->casa, us = m->vez, de = lance & 63, para = lance >> 6 & 63, promo = lance >> 12;
    int p = q[de], c = q[para], tipo = p * us, novo_ep = -1;
    guarda(m, lance, p, c);
    u64 h = m->chave ^ Z_ROQUE[m->roque] ^ m->ep_chave ^ Z_PRETAS ^ Z_PECA[p + 6][de];
    q[de] = 0;
    if (c) h ^= Z_PECA[c + 6][para];
    m->meios = tipo == 1 || c ? 0 : m->meios + 1;
    if (tipo == 1) {
        if (para == m->ep) {
            int s = para - 8 * us;
            h ^= Z_PECA[-p + 6][s];
            q[s] = 0;
        } else if (absi(para - de) == 16) novo_ep = (de + para) >> 1;
        if (promo) p = promo * us;
    } else if (tipo == 6) {
        m->rei[us + 1] = para;
        if (absi(para - de) == 2) { /* roque: move a torre */
            int td = para > de ? de + 3 : de - 4, tp = para > de ? de + 1 : de - 1, r = q[td];
            q[td] = 0, q[tp] = r;
            h ^= Z_PECA[r + 6][td] ^ Z_PECA[r + 6][tp];
        }
    }
    q[para] = p;
    h ^= Z_PECA[p + 6][para];
    m->roque &= ROQUE_PERDE[de] & ROQUE_PERDE[para];
    m->ep = novo_ep;
    if (us < 0) m->numero++;
    m->vez = -us;
    m->ep_chave = chave_ep(m);
    m->chave = m->historico[m->nh++] = h ^ Z_ROQUE[m->roque] ^ m->ep_chave;
    m->xeque = atacada(m, m->rei[-us + 1], us);
}

static void passa(Motor *m) { /* lance nulo */
    guarda(m, SEM_LANCE, 0, 0);
    m->chave ^= m->ep_chave ^ Z_PRETAS;
    m->ep_chave = 0, m->ep = -1, m->meios = 0, m->xeque = 0;
    if (m->vez < 0) m->numero++;
    m->vez = -m->vez;
    m->historico[m->nh++] = m->chave;
}

static void desfaz(Motor *m) {
    const Desfaz *u = &m->pilha[--m->topo];
    int *q = m->casa, us = m->vez = -m->vez;
    if (us < 0) m->numero--;
    if (u->lance >= 0) {
        int de = u->lance & 63, para = u->lance >> 6 & 63, tipo = u->peca * us;
        q[de] = u->peca, q[para] = u->captura;
        if (tipo == 1 && para == u->ep) q[para - 8 * us] = -us;
        else if (tipo == 6) {
            m->rei[us + 1] = de;
            if (absi(para - de) == 2) {
                int td = para > de ? de + 3 : de - 4, tp = para > de ? de + 1 : de - 1;
                q[td] = q[tp], q[tp] = 0;
            }
        }
    }
    m->roque = u->roque, m->ep = u->ep, m->meios = u->meios, m->xeque = u->xeque;
    m->ep_chave = u->ep_chave, m->chave = u->chave;
    m->nh--;
}

static int repetida(const Motor *m) { /* a posição já apareceu antes na partida ou na linha? */
    int fim = m->nh - 1, ate = fim - m->meios;
    if (ate < 0) ate = 0;
    for (int i = fim - 2; i >= ate; i -= 2) if (m->historico[i] == m->chave) return 1;
    return 0;
}

/* ---------- avaliação (luna/avaliacao_ampla.py e o "mop-up" de luna/evaluation.py) ---------- */
/* Bits de ``ataca``: 1 << tipo da peça (2 = peão, 4, 8, 16, 32; 64 = rei). */
static double pressao(const Motor *m, int cor, int rei, int unidades, int n, const u8 *att,
                      const u8 *def, const int *peoes, int np, const int *por_coluna) {
    static const double JUNTAS[] = {0.0,  0.0,  0.5,  0.75, 0.88, 0.94, 0.97, 0.99, 0.99, 0.99,
                                    0.99, 0.99, 0.99, 0.99, 0.99, 0.99, 0.99, 0.99, 0.99};
    const Pesos *w = &m->w;
    const int *q = m->casa;
    const i8 *t;
    double total = w->ataque * unidades * JUNTAS[n];
    int xc = 0, xb = 0, xt = 0, xd = 0; /* xeques seguros de cavalo, bispo, torre e dama */
    for (int d = 0; d < 8; d++)
        for (t = RAIO[d][rei]; *t >= 0; t++) {
            int p = q[*t], a = att[*t], df = def[*t];
            if (p * cor > 0) break;
            if ((a & 56) && (!df || (df == 64 && (a & (a - 1))))) {
                if (a & 32) xd = 1;
                if (d < 4) { if (a & 16) xt = 1; }
                else if (a & 8) xb = 1;
            }
            if (p) break;
        }
    for (t = CAVALO[rei]; *t >= 0; t++)
        if ((att[*t] & 4) && !def[*t] && q[*t] * cor <= 0) { xc = 1; break; }
    total += xc * w->xeques[0] + xb * w->xeques[1] + xt * w->xeques[2] + xd * w->xeques[3];
    int c = rei & 7, r = rei >> 3, escudo = 0, abertas = 0;
    for (int i = 0; i < np; i++) {
        int dc = (peoes[i] & 7) - c, dr = ((peoes[i] >> 3) - r) * -cor;
        if (dc >= -1 && dc <= 1 && dr >= 1 && dr <= 2) escudo++;
    }
    for (int i = c > 1 ? c : 1, ate = c + 2 < 8 ? c + 2 : 8; i <= ate; i++)
        if (!por_coluna[i]) abertas++;
    return total + w->escudo * escudo + w->coluna * abertas;
}

static double final_do_rei(const Motor *m, int kw, int kb) { /* _mop_up e _king_chase */
    const Pesos *w = &m->w;
    double material = 0, outras = 0;
    for (int s = 0; s < 64; s++) {
        int p = m->casa[s];
        if (!p || p == 6 || p == -6) continue;
        double v = w->valor[absi(p)];
        material += p > 0 ? v : -v;
        if (p != 1 && p != -1) outras += v;
    }
    if (outras > 2 * w->valor[4] + w->valor[3] || absd(material) < w->valor[3]) return 0;
    int fraco = material > 0 ? kb : kw, c = fraco & 7, l = fraco >> 3;
    int ao_centro = (3 - c > c - 4 ? 3 - c : c - 4) + (3 - l > l - 4 ? 3 - l : l - 4);
    int dist = absi((kw & 7) - (kb & 7)) + absi((kw >> 3) - (kb >> 3));
    double x = w->king_edge * ao_centro + w->king_proximity * (14 - dist);
    return material > 0 ? x : -x;
}

/* O que cada lado tem; índice 0 = brancas, 1 = pretas. */
typedef struct {
    u8 ataca[64];
    int peao[16], np, rei, bispos, damas, unidades, atacantes;
    int recuado[10], por_coluna[10]; /* por coluna + 1, com sentinelas */
} Lado;

static double avalia(const Motor *m) { /* do ponto de vista de quem joga */
    static const int FASE[7] = {0, 0, 1, 1, 2, 4, 0}, UNIDADES[7] = {0, 0, 2, 2, 3, 5, 0};
    const Pesos *w = &m->w;
    const int *q = m->casa;
    const i8 *t;
    double mj = 0, f = 0, resto = 0;
    int fase = 0, peca[64], n = 0;
    Lado L[2];
    __builtin_memset(L, 0, sizeof L);
    for (int i = 0; i < 10; i++) L[0].recuado[i] = L[1].recuado[i] = 9;
    for (int s = 0; s < 64; s++) {
        int p = q[s];
        if (!p) continue;
        mj += w->mj[p + 6][s];
        f += w->f[p + 6][s];
        Lado *a = &L[p < 0];
        int k = absi(p);
        if (k == 1) {
            int c = (s & 7) + 1, r = p > 0 ? s >> 3 : 7 - (s >> 3);
            a->peao[a->np++] = s;
            a->por_coluna[c]++;
            if (r < a->recuado[c]) a->recuado[c] = r;
            for (t = PEAO_DE(p)[s]; *t >= 0; t++) a->ataca[*t] |= 2;
        } else if (k == 6) a->rei = s;
        else {
            peca[n++] = s;
            fase += FASE[k];
            if (k == 3) a->bispos++;
            if (k == 5) a->damas++;
        }
    }
    for (int i = 0; i < n; i++) {
        int s = peca[i], p = q[s], cor = p > 0 ? 1 : -1, k = p * cor, mob = 0, toca = 0;
        Lado *a = &L[p < 0];
        const Lado *b = &L[p > 0];
        const u8 *zona = ZONA[b->rei];
        u8 bit = (u8)(1 << k);
        if (k == 2) {
            for (t = CAVALO[s]; *t >= 0; t++) {
                a->ataca[*t] |= bit;
                toca += zona[*t];
                if (q[*t] * cor <= 0 && !(b->ataca[*t] & 2)) mob++;
            }
        } else {
            for (int d = k == 3 ? 4 : 0, ate = k == 4 ? 4 : 8; d < ate; d++)
                for (t = RAIO[d][s]; *t >= 0; t++) {
                    a->ataca[*t] |= bit;
                    toca += zona[*t];
                    if (q[*t] * cor <= 0 && !(b->ataca[*t] & 2)) mob++;
                    if (q[*t]) break;
                }
            if (k == 4 && !a->por_coluna[(s & 7) + 1]) {
                const double *x = b->por_coluna[(s & 7) + 1] ? w->semi : w->aberta;
                mj += cor * x[0];
                f += cor * x[1];
            }
        }
        mj += cor * mob * w->mob[k][0];
        f += cor * mob * w->mob[k][1];
        if (toca) a->unidades += UNIDADES[k] * toca, a->atacantes++;
    }
    for (int i = 0; i < 2; i++) for (t = REI[L[i].rei]; *t >= 0; t++) L[i].ataca[*t] |= 64;
    int par = (L[0].bispos >= 2) - (L[1].bispos >= 2);
    if (par) mj += par * w->par_bispos[0], f += par * w->par_bispos[1];
    for (int i = 0; i < 2; i++) { /* estrutura de peões */
        const Lado *eu = &L[i], *ele = &L[!i];
        const int *cont = eu->por_coluna, *meu = eu->recuado, *dele = ele->recuado;
        int cor = i ? -1 : 1;
        double a = 0, b = 0;
        for (int j = 0; j < eu->np; j++) {
            int s = eu->peao[j], c = (s & 7) + 1, r = cor > 0 ? s >> 3 : 7 - (s >> 3);
            if (cont[c] > 1) a += w->dobrado[0], b += w->dobrado[1];
            if (!cont[c - 1] && !cont[c + 1]) a += w->isolado[0], b += w->isolado[1];
            else if (meu[c - 1] > r && meu[c + 1] > r) a += w->atrasado[0], b += w->atrasado[1];
            if (7 - dele[c - 1] > r || 7 - dele[c] > r || 7 - dele[c + 1] > r) continue;
            a += w->passado[r][0], b += w->passado[r][1];
            if (!q[s + 8 * cor]) a += (r - 1) * w->livre[0], b += (r - 1) * w->livre[1];
            if (eu->ataca[s] & 2) a += w->protegido[0], b += w->protegido[1];
            int fim = (s & 7) + (cor > 0 ? 56 : 0);
            int x = ((int)DIST[ele->rei][fim] - (int)DIST[eu->rei][fim]) * (r - 1);
            a += x * w->reis[0], b += x * w->reis[1];
        }
        mj += cor * a;
        f += cor * b;
    }
    if (L[0].damas)
        resto += pressao(m, 1, L[1].rei, L[0].unidades, L[0].atacantes, L[0].ataca, L[1].ataca,
                         L[1].peao, L[1].np, L[1].por_coluna);
    if (L[1].damas)
        resto -= pressao(m, -1, L[0].rei, L[1].unidades, L[1].atacantes, L[1].ataca, L[0].ataca,
                         L[0].peao, L[0].np, L[0].por_coluna);
    int brancas = m->vez > 0;
    for (int i = 0; i < n; i++) { /* ameaças às peças e, abaixo, aos peões */
        int s = peca[i], p = q[s], cor = p > 0 ? 1 : -1, k = p * cor, vez = (cor > 0) == brancas;
        int a = L[p > 0].ataca[s], d = L[p < 0].ataca[s];
        if (!a) continue;
        if (a & 2) resto += cor * w->por_peao[k][vez];
        else if (k >= 4 && (a & 12)) resto += cor * w->por_menor[vez];
        else if (k == 5 && (a & 16)) resto += cor * w->por_torre[vez];
        else if (!d) resto += cor * w->pendurada[k][vez];
    }
    for (int i = 0; i < L[0].np; i++)
        if (L[1].ataca[L[0].peao[i]] && !L[0].ataca[L[0].peao[i]]) resto += w->pendurada[1][brancas];
    for (int i = 0; i < L[1].np; i++)
        if (L[0].ataca[L[1].peao[i]] && !L[1].ataca[L[1].peao[i]]) resto -= w->pendurada[1][!brancas];
    if (brancas) mj += w->vez[0], f += w->vez[1];
    else mj -= w->vez[0], f -= w->vez[1];
    if (fase > 24) fase = 24;
    double nota = (mj * fase + f * (24 - fase)) / 24.0 + resto;
    nota += final_do_rei(m, L[0].rei, L[1].rei);
    return brancas ? nota : -nota;
}

static double estatica(Motor *m) { /* com cache; guarda a chave inteira, então é exato */
    Nota *c = &m->notas[m->chave & ((1 << BITS_NOTAS) - 1)];
    if (c->chave != m->chave) c->nota = avalia(m), c->chave = m->chave;
    return c->nota;
}

/* ---------- troca estática (Board.see) ---------- */
static int menor_atacante(const int *q, int alvo, int lado) {
    const i8 *t;
    for (t = PEAO_DE(-lado)[alvo]; *t >= 0; t++) if (q[*t] == lado) return *t;
    for (t = CAVALO[alvo]; *t >= 0; t++) if (q[*t] == 2 * lado) return *t;
    int melhor = -1, tipo = 7;
    for (int d = 0; d < 8; d++)
        for (t = RAIO[d][alvo]; *t >= 0; t++) {
            int k = q[*t] * lado;
            if (!k) continue;
            if (k > 0 && k < tipo && (k == 5 || (k == 3 && d >= 4) || (k == 4 && d < 4)))
                melhor = *t, tipo = k;
            break;
        }
    if (melhor >= 0) return melhor;
    for (t = REI[alvo]; *t >= 0; t++) if (q[*t] == 6 * lado) return *t;
    return -1;
}

static int see(const Motor *m, int lance) {
    static const int V[7] = {0, 100, 300, 300, 500, 900, 20000};
    int q[64], ganho[40], n = 0, de = lance & 63, para = lance >> 6 & 63;
    __builtin_memcpy(q, m->casa, sizeof q);
    int p = q[de], vitima = q[para];
    ganho[n++] = vitima ? V[absi(vitima)] : V[1];
    if (!vitima && absi(p) == 1 && (para - de) % 8) q[p > 0 ? para - 8 : para + 8] = 0;
    int na_casa = V[absi(p)], lado = p > 0 ? -1 : 1;
    q[de] = 0, q[para] = p;
    for (int a; (a = menor_atacante(q, para, lado)) >= 0; lado = -lado) {
        ganho[n] = na_casa - ganho[n - 1];
        n++;
        na_casa = V[absi(q[a])];
        q[para] = q[a], q[a] = 0;
    }
    for (int i = n - 1; i > 0; i--) {
        int x = -ganho[i - 1];
        ganho[i - 1] = -(x > ganho[i] ? x : ganho[i]);
    }
    return ganho[0];
}

/* ---------- tabela de transposição (FixedTT) ---------- */
static Entrada *le(Motor *m, u64 chave) {
    Entrada *e = &m->tt[(chave & m->mascara) << 1];
    for (int j = 0; j < 2; j++, e++) if (e->chave == chave && e->geracao >= m->vale_desde) return e;
    return 0;
}
static double para_tabela(double s, int ply) {
    return s >= PERTO_DE_MATE ? s + ply : s <= -PERTO_DE_MATE ? s - ply : s;
}
static double da_tabela(double s, int ply) {
    return s >= PERTO_DE_MATE ? s - ply : s <= -PERTO_DE_MATE ? s + ply : s;
}
static void grava(Motor *m, u64 chave, int prof, double nota, int tipo, int lance, int ply) {
    Entrada *e = &m->tt[(chave & m->mascara) << 1];
    Entrada nova = {chave, para_tabela(nota, ply), m->geracao, (u16)lance, (i8)prof, (u8)tipo};
    for (int j = 0; j < 2; j++)
        if (e[j].chave == chave && e[j].geracao >= m->vale_desde) {
            if (e[j].prof > prof && e[j].geracao == m->geracao) return;
            if (lance == SEM_LANCE) nova.lance = e[j].lance;
            e[j] = nova;
            return;
        }
    /* geracao 0 = vaga vazia; a geração atual é sempre >= vale_desde */
    if (e->geracao != m->geracao || e->prof <= prof) {
        if (e->geracao == m->geracao) e[1] = e[0];
        e[0] = nova;
    } else e[1] = nova;
}

/* ---------- ordenação ---------- */
static const int ORDEM[7] = {0, 1, 3, 3, 5, 9, 0};

static void ordena(int *mv, double *k, int n) { /* estável, como sorted() */
    for (int i = 1; i < n; i++) {
        double x = k[i];
        int l = mv[i], j = i - 1;
        for (; j >= 0 && k[j] > x; j--) k[j + 1] = k[j], mv[j + 1] = mv[j];
        k[j + 1] = x, mv[j + 1] = l;
    }
}
static int vitima(const Motor *m, int lance) {
    int para = lance >> 6 & 63;
    if (m->casa[para]) return absi(m->casa[para]);
    return para == m->ep && m->casa[lance & 63] * m->vez == 1;
}
static void ordena_capturas(const Motor *m, int *mv, int n) { /* _ordered */
    double k[256];
    for (int i = 0; i < n; i++) {
        int v = vitima(m, mv[i]);
        k[i] = -((v ? 10 * ORDEM[v] - ORDEM[absi(m->casa[mv[i] & 63])] + 100 : 0) + (mv[i] >> 12 ? 90 : 0));
    }
    ordena(mv, k, n);
}
/* _ordered_heuristic; devolve em ``ruins`` as capturas que perdem na troca */
static int ordena_busca(const Motor *m, int *mv, int n, int ply, int da_tt, int *ruins) {
    double k[256];
    int nr = 0;
    const int *kl = m->killer[ply], *h = m->history[m->vez > 0];
    for (int i = 0; i < n; i++) {
        int l = mv[i], v, promo = l >> 12 != 0;
        if (l == da_tt) k[i] = -1e12;
        else if ((v = vitima(m, l)) || promo) {
            int agressor = ORDEM[absi(m->casa[l & 63])];
            if (v && !promo && see(m, l) < 0) {
                ruins[nr++] = l;
                k[i] = -1e7 - 10 * ORDEM[v] + agressor;
            } else k[i] = -(1e9 + 90 * promo + (v ? 10 * ORDEM[v] - agressor + 100 : 0));
        } else if (l == kl[0]) k[i] = -1e8;
        else if (l == kl[1]) k[i] = -1e8 + 1;
        else k[i] = -(double)h[l];
    }
    ordena(mv, k, n);
    return nr;
}

/* ---------- busca (luna/search.py) ---------- */
static int conta_no(Motor *m) { /* _tick; devolve 1 se o lance acabou */
    m->nos++;
    if (m->nos > m->teto) return m->parou = 1;
    if (m->nos % CLOCK_EVERY == 0 && m->prazo != INFINITO && agora() > m->prazo) {
        if (m->estende != INFINITO && m->instavel) {
            m->prazo = m->estende, m->estende = INFINITO, m->estendeu = 1;
            return 0;
        }
        return m->parou = 1;
    }
    return 0;
}
static double empate(const Motor *m, int ply) { return ply % 2 ? m->w.contempt : -m->w.contempt; }

static double quiescencia(Motor *m, double alfa, double beta, int ply, int q) {
    int mv[256], evasao = q > QS_EVASION_FLOOR && m->xeque, n;
    double parado = 0, melhor = -INFINITO;
    if (evasao) {
        n = gera(m, mv, 0);
        if (!n) return -(MATE - ply);
    } else {
        parado = estatica(m);
        if (q <= 0 || parado >= beta) return parado;
        if (parado > alfa) alfa = parado;
        n = gera(m, mv, 1);
    }
    ordena_capturas(m, mv, n);
    for (int i = 0; i < n; i++) {
        if (!evasao && !(mv[i] >> 12)) {
            if (parado + m->w.valor[vitima(m, mv[i])] + DELTA_MARGIN < alfa) continue;
            if (see(m, mv[i]) < 0) continue;
        }
        if (conta_no(m)) return 0;
        faz(m, mv[i]);
        double s = -quiescencia(m, -beta, -alfa, ply + 1, q - 1);
        desfaz(m);
        if (m->parou) return 0;
        if (s > melhor) melhor = s;
        if (s >= beta) return s;
        if (s > alfa) alfa = s;
    }
    return evasao ? melhor : alfa;
}

static int tem_peca(const Motor *m) { /* has_non_pawn_material de quem joga */
    for (int s = 0; s < 64; s++) {
        int p = m->casa[s] * m->vez;
        if (p >= 2 && p <= 5) return 1;
    }
    return 0;
}

/* ln(0..63), com ln(0) = 0, para a redução logarítmica sem depender de libc. */
static const double LN[64] = {
    0.0, 0.0, 0.6931471805599453, 1.0986122886681098,
    1.3862943611198906, 1.6094379124341003, 1.791759469228055, 1.9459101490553132,
    2.0794415416798357, 2.1972245773362196, 2.302585092994046, 2.3978952727983707,
    2.4849066497880004, 2.5649493574615367, 2.6390573296152584, 2.70805020110221,
    2.772588722239781, 2.833213344056216, 2.8903717578961645, 2.9444389791664403,
    2.995732273553991, 3.044522437723423, 3.091042453358316, 3.1354942159291497,
    3.1780538303479458, 3.2188758248682006, 3.258096538021482, 3.295836866004329,
    3.332204510175204, 3.367295829986474, 3.4011973816621555, 3.4339872044851463,
    3.4657359027997265, 3.4965075614664802, 3.5263605246161616, 3.5553480614894135,
    3.58351893845611, 3.6109179126442243, 3.6375861597263857, 3.6635616461296463,
    3.6888794541139363, 3.713572066704308, 3.7376696182833684, 3.7612001156935624,
    3.784189633918261, 3.8066624897703196, 3.828641396489095, 3.8501476017100584,
    3.871201010907891, 3.8918202981106265, 3.912023005428146, 3.9318256327243257,
    3.9512437185814275, 3.970291913552122, 3.9889840465642745, 4.007333185232471,
    4.02535169073515, 4.04305126783455, 4.060443010546419, 4.07753744390572,
    4.0943445622221, 4.110873864173311, 4.127134385045092, 4.143134726391533};
/* Meios-lances tirados do lance de índice i (a mesma conta de luna.search.log_reduction). */
static int reducao_log(int prof, int i) {
    int r = (int)(0.5 + LN[prof > 63 ? 63 : prof] * LN[i > 63 ? 63 : i] / 2);
    if (r > prof - 2) r = prof - 2;
    return r < 1 ? 1 : r;
}
static double negamax(Motor *m, int prof, double alfa, double beta, int ply, int ext, int pode_passar) {
    if (conta_no(m)) return 0;
    if (repetida(m)) return empate(m, ply);
    int xeque = m->xeque;
    if (ext && xeque) prof++, ext--;
    if (prof <= 0) {
        if (!tem_lance(m)) return xeque ? -(MATE - ply) : empate(m, ply);
        return quiescencia(m, alfa, beta, ply, m->qdepth);
    }
    u64 chave = m->chave;
    int da_tt = SEM_LANCE;
    const Entrada *e = le(m, chave);
    if (e) {
        if (e->lance != (u16)SEM_LANCE) da_tt = e->lance;
        if (e->prof >= prof) {
            double s = da_tabela(e->nota, ply);
            if (e->tipo == EXATO || (e->tipo == INFERIOR && s >= beta) || (e->tipo == SUPERIOR && s <= alfa))
                return s;
        }
    }
    int mv[256], n = gera(m, mv, 0), futil = 0;
    if (!n) return xeque ? -(MATE - ply) : empate(m, ply);
    if (m->futilidade && prof <= FUTILITY_REVERSE_DEPTH && !xeque && beta - alfa <= NULL_WINDOW &&
        absd(beta) < PERTO_DE_MATE) {
        double nota = estatica(m);
        if (pode_passar && nota - FUTILITY_MARGIN * prof >= beta) return nota;
        futil = prof <= FUTILITY_DEPTH && nota + FUTILITY_MARGIN * prof <= alfa;
    }
    if (pode_passar && prof >= NULL_MIN_DEPTH && !xeque && absd(beta) < PERTO_DE_MATE && tem_peca(m)) {
        int r = NULL_REDUCTION + (prof >= 6);
        passa(m);
        double s = -negamax(m, prof - 1 - r, -beta, -beta + 1, ply + 1, ext, 0);
        desfaz(m);
        if (m->parou) return 0;
        if (s >= beta) return s >= PERTO_DE_MATE ? beta : s;
    }
    double alfa0 = alfa;
    /* Índice a partir do qual os lances quietos são cortados (late_prune); 256 = nunca. */
    int corte = m->corta_tardios && prof <= LATE_PRUNE_DEPTH && !xeque && beta - alfa <= NULL_WINDOW &&
                        absd(alfa) < PERTO_DE_MATE
                    ? LATE_PRUNE_BASE + prof * prof
                    : 256;
    int melhor = SEM_LANCE, lmr = prof >= LMR_MIN_DEPTH && !xeque;
    int *kl = m->killer[ply], k0 = kl[0], k1 = kl[1], ruins[256];
    int nr = ordena_busca(m, mv, n, ply, da_tt, ruins);
    for (int i = 0; i < n; i++) {
        int l = mv[i], quieto = !(vitima(m, l) || l >> 12), reduz = 0;
        double s;
        faz(m, l);
        if (quieto && ((futil && i > 0) || i >= corte) && !m->xeque) {
            desfaz(m);
            continue;
        }
        if (lmr && i >= LMR_FULL_MOVES && l != da_tt && l != k0 && l != k1 && !m->xeque) {
            int tardio = quieto;
            for (int j = 0; j < nr && !tardio; j++) tardio = ruins[j] == l;
            if (tardio) reduz = m->lmr_log ? reducao_log(prof, i) : i >= 2 * LMR_FULL_MOVES && prof >= 6 ? 2 : 1;
        }
        if (i > 0) {
            s = -negamax(m, prof - 1 - reduz, -alfa - 1, -alfa, ply + 1, ext, 1);
            if (!m->parou && s > alfa && (reduz || s < beta))
                s = -negamax(m, prof - 1, -beta, -alfa, ply + 1, ext, 1);
        } else s = -negamax(m, prof - 1, -beta, -alfa, ply + 1, ext, 1);
        desfaz(m);
        if (m->parou) return 0;
        if (s >= beta) {
            if (quieto) {
                if (l != kl[0] && l != kl[1]) kl[1] = kl[0], kl[0] = l;
                m->history[m->vez > 0][l] += prof * prof;
            }
            grava(m, chave, prof, s, INFERIOR, l, ply);
            return s;
        }
        if (s > alfa) alfa = s, melhor = l;
    }
    grava(m, chave, prof, alfa, alfa > alfa0 ? EXATO : SUPERIOR, melhor, ply);
    return alfa;
}

/* ---------- o que o Python e o JavaScript chamam ---------- */
/* Bytes de um motor com 2^bits índices na tabela. Quem chama aloca e zera a memória. */
API(motor_tamanho) double motor_tamanho(int bits) {
    return (double)sizeof(Motor) + (double)(2ULL << bits) * (double)sizeof(Entrada);
}
/* ``opcoes``: 1 = futility, 2 = lmr_log, 4 = late_prune (somadas). */
API(motor_monta) void motor_monta(Motor *m, int bits, int qdepth, int opcoes) {
    monta_tabelas();
    m->mascara = (1ULL << bits) - 1;
    m->geracao = m->vale_desde = 1;
    m->qdepth = qdepth;
    m->futilidade = opcoes & 1, m->lmr_log = opcoes & 2, m->corta_tardios = opcoes & 4;
    m->chave = 0;
    for (int i = 0; i < 1 << BITS_NOTAS; i++) m->notas[i].chave = ~0ULL; /* chaves têm 63 bits */
}
API(motor_pesos) double *motor_pesos(Motor *m) { return (double *)&m->w; }
API(motor_quantos_pesos) int motor_quantos_pesos(void) { return sizeof(Pesos) / sizeof(double); }

/* Posição: motor_vazio(), motor_repete() para as chaves anteriores (se houver), motor_casa() para
 * as peças e motor_inicia(). */
API(motor_vazio) void motor_vazio(Motor *m) {
    __builtin_memset(m->casa, 0, sizeof m->casa);
    m->topo = m->nh = 0;
}
API(motor_repete) void motor_repete(Motor *m, u64 chave) { m->historico[m->nh++] = chave; }
API(motor_casa) void motor_casa(Motor *m, int s, int p) { m->casa[s] = p; }
API(motor_inicia) void motor_inicia(Motor *m, int vez, int roque, int ep, int meios, int numero) {
    u64 h = 0;
    m->vez = vez, m->roque = roque, m->ep = ep, m->meios = meios, m->numero = numero;
    for (int s = 0; s < 64; s++) {
        int p = m->casa[s];
        if (p == 6 || p == -6) m->rei[p / 6 + 1] = s;
        if (p) h ^= Z_PECA[p + 6][s];
    }
    m->ep_chave = chave_ep(m);
    h ^= Z_ROQUE[roque] ^ m->ep_chave;
    if (vez < 0) h ^= Z_PRETAS;
    m->chave = m->historico[m->nh++] = h;
    m->xeque = atacada(m, m->rei[vez + 1], -vez);
}
API(motor_joga) void motor_joga(Motor *m, int lance) { faz(m, lance); }
API(motor_volta) void motor_volta(Motor *m) { desfaz(m); }
API(motor_chave) u64 motor_chave(const Motor *m) { return m->chave; }

/* Começa um lance: com ``mantem``, a tabela fica e a history cai pela metade (keep_tables). */
API(motor_novo_lance) void motor_novo_lance(Motor *m, int mantem) {
    m->geracao++;
    if (!mantem) m->vale_desde = m->geracao;
    for (int i = 0; i < MAX_KILLER; i++) m->killer[i][0] = m->killer[i][1] = SEM_LANCE;
    int *h = m->history[0];
    for (int i = 0; i < 2 << 15; i++) h[i] = mantem ? h[i] / 2 : 0;
}

/* Limites: segundos a partir de agora (infinito = sem) e total de nós. */
API(motor_limites) void motor_limites(Motor *m, double prazo, double estende, int instavel, double teto) {
    double t = agora();
    m->prazo = prazo == INFINITO ? INFINITO : t + prazo;
    m->estende = estende == INFINITO ? INFINITO : t + estende;
    m->instavel = instavel;
    m->estendeu = m->parou = 0;
    m->teto = teto == INFINITO ? ~0ULL : (u64)teto;
}
/* Nota de ``lance`` na posição atual, de quem o joga (o corpo do laço de Searcher._root). Se
 * motor_parou(), a nota não vale. */
API(motor_busca) double motor_busca(Motor *m, int lance, int prof, double alfa, double beta, int ext) {
    faz(m, lance);
    double s = -negamax(m, prof - 1, -beta, -alfa, 1, ext, 1);
    desfaz(m);
    return s;
}
API(motor_parou) int motor_parou(const Motor *m) { return m->parou; }
API(motor_estendeu) int motor_estendeu(const Motor *m) { return m->estendeu; }
API(motor_nos) double motor_nos(const Motor *m) { return (double)m->nos; }
API(motor_conta_nos) void motor_conta_nos(Motor *m, double nos) { m->nos = (u64)nos; }
API(motor_nota) double motor_nota(const Motor *m) { return avalia(m); }
/* Melhor lance guardado na tabela para a posição atual, ou -1 (linha esperada no tabuleiro). */
API(motor_lance_da_tabela) int motor_lance_da_tabela(Motor *m) {
    const Entrada *e = le(m, m->chave);
    return e && e->lance != (u16)SEM_LANCE ? e->lance : SEM_LANCE;
}
API(motor_gera) int motor_gera(Motor *m, int *mv, int so_capturas) { return gera(m, mv, so_capturas); }
static u64 perft(Motor *m, int prof) {
    int mv[256], n = gera(m, mv, 0);
    if (prof <= 1) return prof ? (u64)n : 1;
    u64 total = 0;
    for (int i = 0; i < n; i++) faz(m, mv[i]), total += perft(m, prof - 1), desfaz(m);
    return total;
}
API(motor_perft) double motor_perft(Motor *m, int prof) { return (double)perft(m, prof); }
