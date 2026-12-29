"""Embute no tabuleiro o Stockfish 10 em WebAssembly, que dá a avaliação da aba Estudo.

Usa o pacote ``stockfish.js`` 10.0.2 do npm (Niklas Fiekas, GPLv3; o mesmo código da análise no
navegador do Lichess na época): uma thread só, sem SharedArrayBuffer, por isso roda num Web Worker
comum. Grava dois blocos em ``tabuleiro/tabuleiro.html``: ``srcSf`` (o carregador, com o binário
passado por variável em vez de baixado) e ``sfWasm`` (o binário em base64).

Uso: npm pack stockfish.js@10.0.2 && tar xzf stockfish.js-10.0.2.tgz
     python tools/embutir_stockfish.py package [--html tabuleiro/tabuleiro.html]
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SHA256 = {
    "stockfish.wasm": "45816b436eb8c180acb2c5b9fda0148101f411edbfa6bf919918e0a362eafca8",
    "stockfish.wasm.js": "064175042d8b72eb9fba8311b730f6f5cebcfec736494698d675dc433f3bd275",
}
#: O carregador procura o binário por URL; com ``wasmBinary`` ele usa o que já está na memória.
ANTES = ",{locateFile:"
DEPOIS = ',{wasmBinary:sfBinary,onAbort:function(e){postMessage("sf-erro "+e)},locateFile:'


def ler(pasta: Path, nome: str) -> bytes:
    dados = (pasta / nome).read_bytes()
    if hashlib.sha256(dados).hexdigest() != SHA256[nome]:
        raise SystemExit(f"{nome}: não é o arquivo do stockfish.js 10.0.2")
    return dados


def blocos(pasta: Path) -> str:
    js = ler(pasta, "stockfish.wasm.js").decode("utf-8").strip()
    if js.count(ANTES) != 1 or "</script" in js:
        raise SystemExit("stockfish.wasm.js: formato inesperado")
    js = js.replace(ANTES, DEPOIS)
    wasm = base64.b64encode(ler(pasta, "stockfish.wasm")).decode("ascii")
    return (
        f'<script type="text/plain" id="srcSf">\n{js}\n</script>\n'
        f'<script type="text/plain" id="sfWasm">{wasm}</script>\n'
    )


def embutir(html: str, novo: str) -> str:
    html = re.sub(
        r'<script type="text/plain" id="(?:srcSf|sfWasm)">.*?</script>\n', "", html, flags=re.S
    )
    marca = '<script id="srcEngine">'
    if html.count(marca) != 1:
        raise SystemExit("tabuleiro.html: bloco srcEngine não encontrado")
    return html.replace(marca, novo + marca)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("pacote", type=Path, help="pasta do pacote npm stockfish.js 10.0.2")
    ap.add_argument("--html", type=Path, default=RAIZ / "tabuleiro" / "tabuleiro.html")
    args = ap.parse_args()
    html = args.html.read_text(encoding="utf-8")
    args.html.write_text(embutir(html, blocos(args.pacote)), encoding="utf-8")


if __name__ == "__main__":
    main()
