"""Roda o teste de navegador da avaliação do Estudo pelo Stockfish (tabuleiro/tests/avaliacao.cjs).

Pula se não houver Node com o pacote playwright e o Chromium instalados.
"""

import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).with_name("avaliacao.cjs")


def _tem_playwright() -> bool:
    node = shutil.which("node")
    if not node:
        return False
    r = subprocess.run([node, "-e", "require('playwright')"], capture_output=True)
    return r.returncode == 0


@pytest.mark.skipif(not _tem_playwright(), reason="precisa de node + playwright")
def test_avaliacao_do_estudo():
    r = subprocess.run(["node", str(SCRIPT)], capture_output=True, text=True, timeout=180)
    assert r.returncode == 0, r.stdout + r.stderr
