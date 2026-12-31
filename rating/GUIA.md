# Rating offline da Luna

Este pacote responde a uma pergunta: **a Luna já está perto de 1600?**
Ele joga a Luna contra o Stockfish com força limitada (`UCI_LimitStrength` +
`UCI_Elo`) e estima o rating por máxima verossimilhança no modelo de Elo.

## Requisitos

```bash
pip install -r rating/requirements.txt
sudo apt install stockfish        # ou defina STOCKFISH_PATH
```

## Uso

```bash
# Teste da instalação com um jogador aleatório (rápido, ~segundos)
python -m rating --player rating.player:random_player_factory --games 8 --movetime 0.01

# Medição de verdade (relógio do Stockfish em 60s+0,6s, como na calibração oficial)
python -m rating --player meu_modulo:fabrica_da_luna --games 60 --parallel 4
```

Saída típica:

```
Partidas: 60 | pontos: 31 (52%)
Rating estimado: 1612 ± 48 (IC 1.64σ: 1533 a 1691), escala CCRL/UCI_Elo
Alvo 1600: ainda não atingido.
```

Cada partida fica em `rating/runs/history.jsonl` (com PGN).

## Ligando a Luna

Para a Luna oficial, use a jogadora pronta do pacote `luna`:

```bash
python -m rating --player luna.player:official_factory --games 60 --parallel 4
```

Ela joga sem sorteio, com a escala de profundidade oficial e o orçamento de tempo
(teto normal de 20 s, até 5 lances por partida estendidos até 40 s). O `rating`
não passa relógio para a Luna, então o orçamento vale inteiro. `LUNA_VERSION`,
`LUNA_DEPTH`, `LUNA_TIME_LIMIT`, `LUNA_EXTENDED_TIME`, `LUNA_EXTENSIONS`,
`LUNA_NOISE` e `LUNA_SEED` mudam a configuração (ver `luna/player.py`).

Para outro jogador: o estimador aceita qualquer objeto com
`choose_move(fen: str, legal_moves: list[str]) -> str` (lances em UCI).
Métodos opcionais: `new_game(color)` e `set_clock(ms_restantes, ms_incremento)`.
A fábrica precisa ser uma função de nível de módulo (sem argumentos), porque
cada partida roda num processo separado. Exemplo de adaptador:

```python
# luna_player.py (exemplo; os nomes da Luna podem mudar)
from luna.storage import RunStorage
from luna.search import Searcher, SearchConfig
from luna.adapters.python_chess import PythonChessGame

class LunaPlayer:
    def __init__(self, run_dir="luna/runs/padrao"):
        genome = RunStorage(run_dir).load_best()
        self.searcher = Searcher(genome, SearchConfig())

    def choose_move(self, fen, legal_moves):
        state = PythonChessGame(fen)
        return state.uci(self.searcher.choose_move(state))

def luna_factory():
    return LunaPlayer()
```

## Como a estimativa funciona

1. Começa contra o Stockfish 1320 (mínimo do Stockfish 16).
2. Joga lotes em paralelo alternando cores; depois de cada lote recalcula o
   rating e move o adversário para perto da estimativa, onde cada partida
   informa mais (a informação de Fisher por partida, `p(1-p)`, é máxima em 50%).
3. Para ao atingir `--games` ou o erro-padrão `--stderr` (padrão 40).
4. **Pronta para o Lichess** quando o limite inferior do intervalo de 90% já
   passa do alvo (`--target`, padrão 1600). Assim um lote de sorte não basta.

Quantas partidas? Perto de 50% de pontuação, o erro-padrão é cerca de
`347 / √N`: 40 partidas → ~55 pontos; 160 → ~27.

## Limitações (importante)

- **Escala:** o `UCI_Elo` do Stockfish é calibrado no ritmo 60s+0,6s e
  ancorado na lista CCRL 40/4 (documentação oficial do Stockfish). Não é a
  escala do Lichess (Glicko-2) nem a da FIDE. O número daqui serve para decidir
  quando ir ao Lichess; o rating real só aparece jogando lá.
- **Piso de 1320:** abaixo disso não há âncora calibrada; o relatório só diz
  "abaixo de ~1320".
- `--movetime` acelera os testes, mas foge do ritmo calibrado.
- **Medições até a `luna-v7`:** saíram altas por dois defeitos do medidor,
  corrigidos em 2026-12-30. O árbitro declarava empate quando existia um lance
  que repetiria a posição pela terceira vez, mesmo que quem ganhava não fosse
  jogá-lo; e o Stockfish recebia só a posição (FEN), sem ver as repetições.

## Referências

- Elo, A. E. (1978). *The Rating of Chessplayers, Past and Present*. Arco.
- Bradley, R. A.; Terry, M. E. (1952). Rank analysis of incomplete block
  designs: I. The method of paired comparisons. *Biometrika*, 39(3/4), 324–345.
- Glickman, M. E. (1999). Parameter estimation in large dynamic paired
  comparison experiments. *Journal of the Royal Statistical Society C*, 48(3),
  377–394.
- Coulom, R. (2008). Whole-History Rating: A Bayesian rating system for players
  of time-varying strength. *Computers and Games*, LNCS 5131, 113–124.
- Stockfish, opção `UCI_Elo` no README oficial:
  https://github.com/official-stockfish/Stockfish

## Régua contra a Leela de 4 e 16 nós (`python -m rating.regua`)

Decisão do Lucas em 2026-11-27: o rating da Luna passa a ser medido contra a Leela
Chess Zero limitada a 4 e 16 nós. A força da Leela por nós não depende do relógio
nem da máquina, e esses dois níveis ficam perto da força da Luna, onde cada partida
informa mais. A de 128 nós fica só como marco ocasional, e o Stockfish (acima)
continua como teste separado.

```bash
# uma vez por rede: os níveis contra o Stockfish com UCI_Elo (60+0,6)
python -m rating.regua calibrar --dir DIR --partidas 100
# a Luna em pares (mesma abertura do livro, cores trocadas) contra cada nível
python -m rating.regua medir --dir DIR --nome luna-v5 --pares 48 --erro 25
python -m rating.regua estimar --dir DIR --nome luna-v5
```

Precisa do `lc0` (`LC0_PATH`), da rede (`LEELA_WEIGHTS`, padrão: a ID394 na pasta
do projeto) e do Stockfish. As duas fases podem ser retomadas. A estimativa é um
Bradley–Terry conjunto: o Stockfish fica fixo e os níveis e a Luna são livres, então
o erro da calibração entra no erro da Luna.

Primeira medição (2026-11-28, rede ID394, 100 partidas de calibração por nível):
Leela de 4 nós 2233 ± 32, Leela de 16 nós 2355 ± 31 e **luna-v5 2308 ± 36**, com o
orçamento de tempo. Foram 96 partidas da Luna por nível (52-7-37 contra a de 4 nós e
37-15-44 contra a de 16 nós). Dados em `luna-treinos/regua/` na pasta do projeto.

**Correção de 2026-12-02.** Essa medição usou só 8 das 40 aberturas, e como a Luna e a
Leela são quase determinísticas, cerca de 60% das partidas eram cópias. O relatório
passou a trazer o erro agrupado por abertura (`erro_agrupado`), e para a medição acima
ele dá **±45**, e não ±36. A medição agora usa cada linha do livro uma vez (`--pares 40`),
para pelo erro agrupado (`--erro 50`) e recebe o livro por `--livro`. O padrão é o
`caro-kann` (só 1.e4 c6, decisão do Lucas em 2026-12-02); a calibração e a medição
antiga usaram o livro `misto`, e o script recusa misturar livros no mesmo `--nome`.
Para a próxima medição da `luna-v5`, com lance nulo:

```bash
python -m rating.regua medir --dir rating/regua --nome luna-v5-caro-kann \
    --player luna.player:official_factory --pares 40 --erro 50 --livro caro-kann
```

Ressalva: os níveis da Leela foram calibrados contra o Stockfish com o livro misto; com o
livro Caro-Kann a força relativa deles pode mudar um pouco.


### Níveis de 128 e 800 nós (2026-12-19)

`--niveis` escolhe os níveis (padrão `4,16`) em `calibrar` e `medir`, e `--embaralhar SEMENTE`
intercala os pares dos níveis em ordem aleatória fixa. Primeira medição com os quatro níveis, a
Luna v7 (pesos da `luna-v6.2` + busca do PR #48, PyPy): **2510 ± 46** em 128 partidas (16 pares
por nível). Níveis calibrados contra o Stockfish 16: 4 nós 2209 ± 34, 16 nós 2378 ± 34,
128 nós 2711 ± 48 e 800 nós 2925 ± 51 (os dois novos com 40 partidas de calibração cada).
Placar da Luna: 26-3-3, 19-5-8, 5-8-19 e 1-1-30. Dados em `luna-treinos/rating-luna-v7/` na
pasta do projeto.

```bash
python -m rating.regua calibrar --dir DIR --partidas 40 --niveis 128,800
python -m rating.regua medir --dir DIR --nome NOME --pares 16 --erro 0 \
    --niveis 4,16,128,800 --embaralhar 20261219 --livro caro-kann
```

**Correção de 2026-12-30.** As medições acima usaram o árbitro que declarava empate cedo demais
(ver Limitações). As partidas com repetição foram retomadas do ponto em que ela começou, e os
níveis de 128 e 800 nós ganharam mais partidas de calibração (100 e 80 no total). Valem agora:
4 nós 2137 ± 34, 16 nós 2298 ± 33, 128 nós 2601 ± 32 e 800 nós 2894 ± 36; a de 3.200 nós sai em 3099 ± 90, estimada só pelas partidas contra a Luna;
**luna-v7 2432 ± 44** e **luna-v10 2905 ± 57** (16 pares por nível: 27-4-1 contra
128 nós, 12-7-13 contra 800 e 5-5-22 contra 3.200). Dados em `luna-treinos/regua-corrigida/` na pasta do projeto.
