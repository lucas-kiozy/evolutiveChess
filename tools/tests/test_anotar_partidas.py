"""Anotação das partidas do tabuleiro com o Stockfish (tools/anotar_partidas.py)."""

import shutil
import sys
from pathlib import Path

import pytest

pytest.importorskip("chess")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
STOCKFISH = shutil.which("stockfish") or "/usr/games/stockfish"


@pytest.mark.skipif(not Path(STOCKFISH).exists(), reason="precisa do Stockfish")
def test_anota_cada_posicao_e_o_mate():
    from anotar_partidas import MATE, anotar_partida

    # Mate do louco: 4 meios-lances, 5 posições; a última já é mate das pretas
    r = anotar_partida((["f2f3", "e7e5", "g2g4", "d8h4"], STOCKFISH, 20_000))
    assert len(r["sf_cp"]) == len(r["sf_best"]) == 5
    assert r["sf_cp"][-1] == -MATE and r["sf_best"][-1] == ""
    assert r["sf_best"][3] == "d8h4"  # o Stockfish acha o mate em 1
    assert r["sf_cp"][3] == -(MATE - 1)
