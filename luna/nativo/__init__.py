"""Núcleo da busca em C (``motor.c``): a mesma árvore de ``luna/search.py``, bem mais rápida.

``Searcher`` continua mandando na raiz, no aprofundamento, no resgate e no tempo; aqui só se
busca cada lance da raiz. A biblioteca é compilada na primeira vez com o compilador C da
máquina (``cc``, ``gcc`` ou ``clang``) e guardada ao lado do código, com o resumo do código no
nome. Sem compilador, ``carrega()`` devolve None e a Luna segue no Python, igual, só mais lenta.

Depois de mudar ``motor.c``, ``python tools/embutir_nativo.py`` refaz a versão em WebAssembly do
tabuleiro. ``zobrist.h`` sai de ``gera_zobrist()``, se um dia as chaves do Python mudarem.
"""

from __future__ import annotations

import ctypes
import hashlib
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Optional

from chess_engine import tables as T

PASTA = Path(__file__).resolve().parent
OPCOES = ("-O3", "-std=c11", "-ffp-contract=off", "-shared", "-fPIC", "-fvisibility=hidden")
INFINITO = float("inf")
TT_BITS = 20  # como FixedTT()

_lib: Optional[ctypes.CDLL] = None
_tentou = False
motivo = ""  # por que não há núcleo, se ``carrega()`` devolveu None


def _compila() -> Path:
    fontes = [PASTA / "motor.c", PASTA / "zobrist.h"]
    resumo = hashlib.sha256(b"".join(f.read_bytes() for f in fontes) + repr(OPCOES).encode())
    nome = f"_motor-{os.uname().machine}-{resumo.hexdigest()[:12]}.so"
    pastas = (PASTA, Path(tempfile.gettempdir()) / f"luna-nativo-{os.getuid()}")
    for pasta in pastas:
        if (pasta / nome).exists() and (pasta / nome).stat().st_uid in (os.getuid(), 0):
            return pasta / nome
    cc = next((c for c in ("cc", "gcc", "clang") if shutil.which(c)), None)
    if cc is None:
        raise RuntimeError("nenhum compilador C instalado (cc, gcc ou clang)")
    erro: Exception = RuntimeError("sem pasta para gravar")
    for pasta in pastas:
        try:
            pasta.mkdir(mode=0o700, exist_ok=True)
            fd, provisorio = tempfile.mkstemp(suffix=".so", dir=pasta)
        except OSError as e:
            erro = e
            continue
        os.close(fd)
        try:
            subprocess.run(
                [cc, *OPCOES, "-o", provisorio, str(fontes[0])],
                check=True,
                capture_output=True,
                text=True,
            )
            os.replace(provisorio, pasta / nome)  # atômico: vários processos podem compilar
            return pasta / nome
        except subprocess.CalledProcessError as e:
            raise RuntimeError(f"{cc} não compilou motor.c: {e.stderr.strip()[:500]}") from e
        finally:
            Path(provisorio).unlink(missing_ok=True)
    raise erro


def carrega() -> Optional[ctypes.CDLL]:
    """A biblioteca, compilada se preciso, ou None (com a causa em ``motivo``)."""
    global _lib, _tentou, motivo
    if _tentou:
        return _lib
    _tentou = True
    if os.environ.get("LUNA_NATIVO") == "0":
        motivo = "desligado por LUNA_NATIVO=0"
        return None
    try:
        lib = ctypes.CDLL(str(_compila()))
    except (OSError, RuntimeError, AttributeError) as e:  # AttributeError: os.uname no Windows
        motivo = str(e)
        return None
    i, d, p, u = ctypes.c_int, ctypes.c_double, ctypes.c_void_p, ctypes.c_ulonglong
    for nome, volta, args in (
        ("tamanho", d, (i,)),
        ("monta", None, (p, i, i, i)),
        ("pesos", ctypes.POINTER(d), (p,)),
        ("quantos_pesos", i, ()),
        ("vazio", None, (p,)),
        ("repete", None, (p, u)),
        ("casa", None, (p, i, i)),
        ("inicia", None, (p, i, i, i, i, i)),
        ("joga", None, (p, i)),
        ("volta", None, (p,)),
        ("chave", u, (p,)),
        ("novo_lance", None, (p, i)),
        ("limites", None, (p, d, d, i, d)),
        ("busca", d, (p, i, i, d, d, i)),
        ("parou", i, (p,)),
        ("estendeu", i, (p,)),
        ("nos", d, (p,)),
        ("conta_nos", None, (p, d)),
        ("nota", d, (p,)),
        ("lance_da_tabela", i, (p,)),
        ("gera", i, (p, ctypes.POINTER(i), i)),
        ("perft", d, (p, i)),
    ):
        f = getattr(lib, "motor_" + nome)
        f.restype, f.argtypes = volta, args
    _lib = lib
    return lib


def vetor_de_pesos(genome, contempt: float) -> list[float]:
    """Os pesos do genoma na ordem do ``Pesos`` de ``motor.c`` (o tabuleiro usa a mesma)."""
    from luna.avaliacao_ampla import Pesos

    w, g = Pesos(genome.ampla), genome.genes
    v: list[float] = [x for tab in (w.mj, w.f) for linha in tab for x in linha]
    for pares in (w.mob, w.passado, (*w.por_peao,), (*w.pendurada,)):
        for par in pares:
            v += par or (0.0, 0.0)
    for par in (w.par_bispos, w.aberta, w.semi, w.dobrado, w.isolado, w.atrasado, w.livre):
        v += par
    for par in (w.protegido, w.reis, w.vez, w.por_menor, w.por_torre):
        v += par
    v += [w.ataque, w.escudo, w.coluna, *w.xeques, 0.0]
    v += [g[k] for k in ("pawn", "knight", "bishop", "rook", "queen")]
    return [float(x) for x in (*v, g["king_edge"], g["king_proximity"], contempt)]


class Nucleo:
    """Um motor com a sua tabela de transposição, a sua history e os pesos de um genoma."""

    def __init__(
        self,
        genome,
        quiescence_depth: int,
        contempt: float,
        futility: bool,
        lmr_log: bool = False,
        late_prune: bool = False,
    ):
        lib = carrega()
        if lib is None:
            raise RuntimeError(f"núcleo em C indisponível: {motivo}")
        self.lib = lib
        self._memoria = ctypes.create_string_buffer(int(lib.motor_tamanho(TT_BITS)) + 16)
        base = ctypes.addressof(self._memoria)
        self.m = m = ctypes.c_void_p(base + (-base & 15))
        opcoes = bool(futility) + 2 * bool(lmr_log) + 4 * bool(late_prune)
        lib.motor_monta(m, TT_BITS, quiescence_depth, opcoes)
        pesos = vetor_de_pesos(genome, contempt)
        if len(pesos) != lib.motor_quantos_pesos():
            raise RuntimeError("o vetor de pesos não bate com o Pesos de motor.c")
        destino = lib.motor_pesos(m)
        for i, x in enumerate(pesos):
            destino[i] = x

    def posicao(self, board) -> None:
        """Copia um ``chess_engine.Board``, com as chaves que ainda podem se repetir."""
        lib, m = self.lib, self.m
        lib.motor_vazio(m)
        for chave in board._hashes[:-1][-(board.halfmove_clock + 1) :]:
            lib.motor_repete(m, chave)
        for casa, peca in enumerate(board.squares):
            if peca:
                lib.motor_casa(m, casa, peca)
        ep = -1 if board.ep_square is None else board.ep_square
        lib.motor_inicia(
            m, board.turn, board.castling, ep, board.halfmove_clock, board.fullmove_number
        )


def gera_zobrist() -> str:
    """O conteúdo de ``zobrist.h``."""

    def linhas(chaves) -> str:
        grupos = [chaves[i : i + 4] for i in range(0, len(chaves), 4)]
        return ",\n     ".join(", ".join(f"{x}ULL" for x in g) for g in grupos)

    pecas = ",\n".join(f"    {{{linhas(casas)}}}" for casas in T.ZOBRIST_PIECE)
    return (
        "/* Chaves Zobrist de chess_engine/tables.py. Gerado por luna.nativo.gera_zobrist(); "
        "não edite. */\n"
        f"static const u64 Z_PECA[13][64] = {{\n{pecas}}};\n"
        f"static const u64 Z_ROQUE[16] = {{\n     {linhas(T.ZOBRIST_CASTLING)}}};\n"
        f"static const u64 Z_EP[8] = {{\n     {linhas(T.ZOBRIST_EP_FILE)}}};\n"
        f"static const u64 Z_PRETAS = {T.ZOBRIST_BLACK_TO_MOVE}ULL;\n"
    )
