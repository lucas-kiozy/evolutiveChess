"""Livro de 40 aberturas equilibradas da teoria corrente (6 a 8 meios-lances).

É o livro da análise do critério de seleção de 2026-10-08
(``analises/criterio-selecao/scripts/livro.py``), convertido para UCI. Jogar a
mesma abertura duas vezes com as cores trocadas faz a vantagem da abertura entrar
com sinal oposto nas duas partidas e se cancelar no par: é a técnica de números
aleatórios comuns (Glasserman e Yao, 1992, Management Science 38(6):884-908).
"""

# fmt: off
BOOK: tuple[tuple[str, ...], ...] = tuple(tuple(line.split()) for line in (
    "e2e4 e7e5 g1f3 b8c6 f1b5 a7a6",  # e4 e5 Nf3 Nc6 Bb5 a6
    "e2e4 e7e5 g1f3 b8c6 f1c4 f8c5",  # e4 e5 Nf3 Nc6 Bc4 Bc5
    "e2e4 c7c5 g1f3 d7d6 d2d4 c5d4 f3d4 g8f6",  # e4 c5 Nf3 d6 d4 cxd4 Nxd4 Nf6
    "e2e4 c7c5 g1f3 b8c6 d2d4 c5d4 f3d4 g7g6",  # e4 c5 Nf3 Nc6 d4 cxd4 Nxd4 g6
    "e2e4 c7c5 b1c3 b8c6 g2g3 g7g6",  # e4 c5 Nc3 Nc6 g3 g6
    "e2e4 e7e6 d2d4 d7d5 b1c3 g8f6",  # e4 e6 d4 d5 Nc3 Nf6
    "e2e4 e7e6 d2d4 d7d5 e4e5 c7c5",  # e4 e6 d4 d5 e5 c5
    "e2e4 c7c6 d2d4 d7d5 b1c3 d5e4 c3e4 c8f5",  # e4 c6 d4 d5 Nc3 dxe4 Nxe4 Bf5
    "e2e4 d7d5 e4d5 d8d5 b1c3 d5a5",  # e4 d5 exd5 Qxd5 Nc3 Qa5
    "e2e4 d7d6 d2d4 g8f6 b1c3 g7g6",  # e4 d6 d4 Nf6 Nc3 g6
    "e2e4 g8f6 e4e5 f6d5 d2d4 d7d6",  # e4 Nf6 e5 Nd5 d4 d6
    "e2e4 e7e5 g1f3 g8f6 f3e5 d7d6",  # e4 e5 Nf3 Nf6 Nxe5 d6
    "e2e4 e7e5 b1c3 g8f6 f2f4 d7d5",  # e4 e5 Nc3 Nf6 f4 d5
    "e2e4 e7e5 g1f3 b8c6 d2d4 e5d4 f3d4 g8f6",  # e4 e5 Nf3 Nc6 d4 exd4 Nxd4 Nf6
    "d2d4 d7d5 c2c4 e7e6 b1c3 g8f6",  # d4 d5 c4 e6 Nc3 Nf6
    "d2d4 d7d5 c2c4 c7c6 g1f3 g8f6",  # d4 d5 c4 c6 Nf3 Nf6
    "d2d4 d7d5 c2c4 d5c4 g1f3 g8f6",  # d4 d5 c4 dxc4 Nf3 Nf6
    "d2d4 g8f6 c2c4 g7g6 b1c3 f8g7 e2e4 d7d6",  # d4 Nf6 c4 g6 Nc3 Bg7 e4 d6
    "d2d4 g8f6 c2c4 e7e6 b1c3 f8b4",  # d4 Nf6 c4 e6 Nc3 Bb4
    "d2d4 g8f6 c2c4 e7e6 g1f3 b7b6",  # d4 Nf6 c4 e6 Nf3 b6
    "d2d4 g8f6 c2c4 c7c5 d4d5 e7e6",  # d4 Nf6 c4 c5 d5 e6
    "d2d4 f7f5 g2g3 g8f6 f1g2 g7g6",  # d4 f5 g3 Nf6 Bg2 g6
    "d2d4 d7d5 g1f3 g8f6 c1f4 e7e6",  # d4 d5 Nf3 Nf6 Bf4 e6
    "c2c4 e7e5 b1c3 g8f6 g1f3 b8c6",  # c4 e5 Nc3 Nf6 Nf3 Nc6
    "c2c4 c7c5 b1c3 b8c6 g2g3 g7g6",  # c4 c5 Nc3 Nc6 g3 g6
    "g1f3 d7d5 g2g3 g8f6 f1g2 e7e6",  # Nf3 d5 g3 Nf6 Bg2 e6
    "d2d4 g8f6 c2c4 g7g6 b1c3 d7d5",  # d4 Nf6 c4 g6 Nc3 d5
    "e2e4 c7c5 c2c3 g8f6 e4e5 f6d5",  # e4 c5 c3 Nf6 e5 Nd5
    "e2e4 e7e5 g1f3 b8c6 b1c3 g8f6",  # e4 e5 Nf3 Nc6 Nc3 Nf6
    "e2e4 c7c6 d2d4 d7d5 e4e5 c8f5",  # e4 c6 d4 d5 e5 Bf5
    "e2e4 e7e6 d2d4 d7d5 b1d2 c7c5",  # e4 e6 d4 d5 Nd2 c5
    "b2b3 e7e5 c1b2 b8c6 e2e3 g8f6",  # b3 e5 Bb2 Nc6 e3 Nf6
    "f2f4 d7d5 g1f3 g8f6 e2e3 g7g6",  # f4 d5 Nf3 Nf6 e3 g6
    "g2g3 d7d5 f1g2 e7e5 d2d3 g8f6",  # g3 d5 Bg2 e5 d3 Nf6
    "d2d4 e7e6 c2c4 f8b4 c1d2 b4d2",  # d4 e6 c4 Bb4+ Bd2 Bxd2+
    "e2e4 g7g6 d2d4 f8g7 b1c3 d7d6",  # e4 g6 d4 Bg7 Nc3 d6
    "d2d4 d7d5 c2c4 e7e6 b1c3 c7c5",  # d4 d5 c4 e6 Nc3 c5
    "e2e4 e7e5 g1f3 d7d6 d2d4 g8f6",  # e4 e5 Nf3 d6 d4 Nf6
    "e2e4 c7c5 g1f3 e7e6 d2d4 c5d4 f3d4 b8c6",  # e4 c5 Nf3 e6 d4 cxd4 Nxd4 Nc6
    "d2d4 g8f6 g1f3 e7e6 e2e3 c7c5",  # d4 Nf6 Nf3 e6 e3 c5
))
# fmt: on


#: Livro dos testes de comparação a partir de 2026-12-02 (decisão do Lucas): só 1.e4 c6,
#: porque a Luna joga 1.e4 de brancas e 1...c6 de pretas (``luna.player.FIRST_MOVES``) e
#: deve ficar especialista nessas linhas. São 40 linhas da Caro-Kann, de 8 a 20
#: meios-lances: Avanço (10), Clássica (5), Karpov (4), 4...Nf6 (3), Troca e Panov (6),
#: Dois Cavalos e 2.Nc3 (4), Fantasia (3) e segundas jogadas raras (5). O ``BOOK`` misto
#: fica intacto para reproduzir os treinos, catracas e réguas antigos.
# fmt: off
BOOK_CARO_KANN: tuple[tuple[str, ...], ...] = tuple(tuple(line.split()) for line in (
    "e2e4 c7c6 d2d4 d7d5 e4e5 c8f5 g1f3 e7e6 f1e2 c6c5",  # Avanço, Short (5.Be2 c5)
    "e2e4 c7c6 d2d4 d7d5 e4e5 c8f5 b1c3 e7e6 g2g4 f5g6",  # Avanço, Van der Wiel (4.Nc3 e6 5.g4)
    "e2e4 c7c6 d2d4 d7d5 e4e5 c6c5 d4c5 e7e6",  # Avanço, 3...c5
    "e2e4 c7c6 d2d4 d7d5 e4e5 c8f5 h2h4 h7h5",  # Avanço, Tal (4.h4)
    "e2e4 c7c6 d2d4 d7d5 e4e5 c8f5 c2c3 e7e6 f1e2 b8d7",  # Avanço, 4.c3
    "e2e4 c7c6 d2d4 d7d5 e4e5 c8f5 g1f3 e7e6 f1e2 b8d7 e1g1 g8e7",  # Avanço, Short, ...Nd7/...Ne7
    "e2e4 c7c6 d2d4 d7d5 e4e5 c8f5 b1d2 e7e6 d2b3 b8d7",  # Avanço, 4.Nd2
    "e2e4 c7c6 d2d4 d7d5 e4e5 c8f5 c1e3 e7e6 b1d2 b8d7",  # Avanço, 4.Be3
    "e2e4 c7c6 d2d4 d7d5 e4e5 c8f5 g1f3 e7e6 f1e2 c6c5 c1e3 c5d4",  # Avanço, Short 6.Be3 cxd4
    "e2e4 c7c6 d2d4 d7d5 e4e5 c8f5 b1c3 e7e6 g2g4 f5g6 g1e2 c6c5",  # Avanço, VdW 6.Nge2 c5
    "e2e4 c7c6 d2d4 d7d5 b1c3 d5e4 c3e4 c8f5 e4g3 f5g6 h2h4 h7h6 g1f3 b8d7",  # Clássica, 6.h4 7.Nf3
    "e2e4 c7c6 d2d4 d7d5 b1c3 d5e4 c3e4 c8f5 e4g3 f5g6 g1f3 b8d7",  # Clássica, 6.Nf3
    "e2e4 c7c6 d2d4 d7d5 b1c3 d5e4 c3e4 c8f5 e4g3 f5g6 g1e2 e7e6",  # Clássica, 6.N1e2
    # Clássica, linha principal até 10...e6
    "e2e4 c7c6 d2d4 d7d5 b1c3 d5e4 c3e4 c8f5 e4g3 f5g6 h2h4 h7h6 g1f3 b8d7 h4h5 g6h7 f1d3 h7d3 "
    "d1d3 e7e6",
    "e2e4 c7c6 d2d4 d7d5 b1d2 d5e4 d2e4 c8f5 e4g3 f5g6 h2h4 h7h6",  # Clássica via 3.Nd2
    "e2e4 c7c6 d2d4 d7d5 b1c3 d5e4 c3e4 b8d7 g1f3 g8f6 e4f6 d7f6",  # Karpov, 5.Nf3
    "e2e4 c7c6 d2d4 d7d5 b1c3 d5e4 c3e4 b8d7 e4g5 g8f6 f1d3 e7e6 g1f3 f8d6",  # Karpov, 5.Ng5
    "e2e4 c7c6 d2d4 d7d5 b1c3 d5e4 c3e4 b8d7 f1c4 g8f6 e4g5 e7e6",  # Karpov, 5.Bc4
    "e2e4 c7c6 d2d4 d7d5 b1c3 d5e4 c3e4 b8d7 f1d3 g8f6 e4g5 e7e6",  # Karpov, 5.Bd3
    "e2e4 c7c6 d2d4 d7d5 b1c3 d5e4 c3e4 g8f6 e4f6 g7f6",  # Bronstein-Larsen (5...gxf6)
    "e2e4 c7c6 d2d4 d7d5 b1c3 d5e4 c3e4 g8f6 e4f6 e7f6 f1c4 f8d6",  # 4...Nf6 5.Nxf6 exf6
    "e2e4 c7c6 d2d4 d7d5 b1c3 d5e4 c3e4 g8f6 e4g3 c6c5 g1f3 c5d4",  # 4...Nf6 5.Ng3 c5
    "e2e4 c7c6 d2d4 d7d5 e4d5 c6d5 f1d3 b8c6 c2c3 g8f6 c1f4 c8g4",  # Troca, 4.Bd3 Nc6 5.c3 Nf6
    "e2e4 c7c6 d2d4 d7d5 e4d5 c6d5 f1d3 b8c6 c2c3 d8c7 g1e2 c8g4",  # Troca, 5...Qc7
    "e2e4 c7c6 d2d4 d7d5 e4d5 c6d5 c2c4 g8f6 b1c3 e7e6 g1f3 f8b4",  # Panov, 5...e6
    "e2e4 c7c6 d2d4 d7d5 e4d5 c6d5 c2c4 g8f6 b1c3 b8c6 c1g5 e7e6",  # Panov, 5...Nc6 6.Bg5
    "e2e4 c7c6 d2d4 d7d5 e4d5 c6d5 c2c4 g8f6 b1c3 g7g6 c4d5 f8g7",  # Panov, 5...g6
    "e2e4 c7c6 d2d4 d7d5 e4d5 c6d5 c2c4 g8f6 b1c3 b8c6 g1f3 c8g4",  # Panov, 5...Nc6 6.Nf3 Bg4
    "e2e4 c7c6 b1c3 d7d5 g1f3 c8g4 h2h3 g4f3 d1f3 e7e6",  # Dois Cavalos, 3...Bg4
    "e2e4 c7c6 b1c3 d7d5 g1f3 d5e4 c3e4 g8f6 e4f6 e7f6",  # Dois Cavalos, 3...dxe4
    "e2e4 c7c6 b1c3 d7d5 g1f3 c8g4 h2h3 g4f3 d1f3 g8f6 d2d3 e7e6",  # Dois Cavalos, 6.d3
    "e2e4 c7c6 b1c3 d7d5 d1f3 d5e4 c3e4 b8d7",  # 2.Nc3 d5 3.Qf3
    "e2e4 c7c6 d2d4 d7d5 f2f3 d5e4 f3e4 e7e5 g1f3 e5d4 f1c4",  # Fantasia, 3...dxe4
    "e2e4 c7c6 d2d4 d7d5 f2f3 e7e6 b1c3 f8b4",  # Fantasia, 3...e6
    "e2e4 c7c6 d2d4 d7d5 f2f3 g7g6 b1c3 f8g7",  # Fantasia, 3...g6
    "e2e4 c7c6 g1f3 d7d5 e4e5 c8f5 d2d4 e7e6",  # 2.Nf3 d5 3.e5
    "e2e4 c7c6 d2d3 d7d5 b1d2 e7e5 g1f3 f8d6 g2g3 g8f6",  # 2.d3 (Índia do Rei invertida)
    "e2e4 c7c6 c2c4 d7d5 e4d5 c6d5 c4d5 g8f6",  # 2.c4 d5 (Panov antecipado)
    "e2e4 c7c6 c2c4 e7e5 g1f3 d7d6 d2d4 c8g4",  # 2.c4 e5
    "e2e4 c7c6 b2b3 d7d5 c1b2 d5e4 b1c3 g8f6",  # 2.b3
))
# fmt: on

#: Livros pelo nome, como aparecem nas opções ``--livro`` e nos resultados gravados.
BOOKS: dict[str, tuple[tuple[str, ...], ...]] = {"misto": BOOK, "caro-kann": BOOK_CARO_KANN}
DEFAULT_BOOK = "caro-kann"


def book_hash(name: str) -> str:
    """Hash curto do conteúdo do livro, gravado junto com o nome em cada resultado."""
    import hashlib

    text = "\n".join(" ".join(line) for line in BOOKS[name])
    return hashlib.sha256(text.encode()).hexdigest()[:12]
