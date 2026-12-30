"""Compila o núcleo em C da busca para WebAssembly e o embute no tabuleiro.

    python tools/embutir_nativo.py

Rode depois de mudar ``luna/nativo/motor.c`` (``tabuleiro/tests/test_paridade.py`` acusa se
esquecer). Precisa do ``clang`` com alvo wasm32 e do ``wasm-ld``. O módulo vai em base64 num
``<script type="text/plain" id="lunaWasm">``, com o resumo do código-fonte em ``data-fonte``.
"""

from __future__ import annotations

import base64
import hashlib
import re
import subprocess
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
NATIVO = RAIZ / "luna" / "nativo"
HTML = RAIZ / "tabuleiro" / "tabuleiro.html"
OPCOES = (
    "--target=wasm32 -O3 -std=c11 -ffp-contract=off -mbulk-memory -nostdlib -fvisibility=hidden "
    "-Wl,--no-entry,--stack-first,-z,stack-size=1048576,--export=__heap_base,--strip-all"
).split()
SCRIPT = re.compile(r'<script type="text/plain" id="lunaWasm"[^>]*>[^<]*</script>\n')


def resumo_da_fonte() -> str:
    fontes = (NATIVO / "motor.c", NATIVO / "zobrist.h")
    return hashlib.sha256(b"".join(f.read_bytes() for f in fontes)).hexdigest()


def compila() -> bytes:
    with tempfile.TemporaryDirectory() as pasta:
        saida = Path(pasta) / "motor.wasm"
        subprocess.run(["clang", *OPCOES, "-o", saida, NATIVO / "motor.c"], check=True)
        return saida.read_bytes()


def main() -> None:
    wasm = compila()
    texto = (
        f'<script type="text/plain" id="lunaWasm" data-fonte="{resumo_da_fonte()}">'
        f"{base64.b64encode(wasm).decode()}</script>\n"
    )
    html = HTML.read_text(encoding="utf-8")
    if SCRIPT.search(html):
        html = SCRIPT.sub(lambda _: texto, html, count=1)
    else:
        html = html.replace('<script id="srcLuna">\n', texto + '<script id="srcLuna">\n', 1)
    HTML.write_text(html, encoding="utf-8")
    print(f"motor.wasm: {len(wasm)} bytes embutidos em {HTML.relative_to(RAIZ)}")


if __name__ == "__main__":
    main()
