# evolutiveChess

Um jogo de xadrez em Python com uma inteligência evolutiva chamada **Luna**. A Luna aprende jogando contra outras Lunas, em várias partidas em paralelo, e começou evoluindo por algoritmo genético. Desde 2026-12-10 o algoritmo genético está arquivado, e os pesos são ajustados por SPSA (aproximação estocástica por perturbação simultânea). A Luna passa a jogar no [Lichess](https://lichess.org/), uma partida por vez, quando houver um caminho claro para o seu aperfeiçoamento: um treino que jogue nas mesmas condições das partidas oficiais e uma medida de força confiável para mostrar se cada nova versão melhorou. A meta inicial de rating (~1600) já foi superada.

> **Status atual (2026-12-10):** as etapas 1 a 3 estão no `main`: o motor de xadrez com todas as regras e a Luna evoluindo por self-play paralelo. A medição de rating e o bot do Lichess também estão no `main`.
>
> - **Luna oficial:** `luna-v11` desde 2027-01-02: a `luna-v10` com o valor de cada peça por casa reajustado e duas podas que deixam a busca ir mais fundo (abaixo). Venceu a `luna-v10` na etapa oficial da catraca, a 20 s por lance, por 35 vitórias, 23 empates e 14 derrotas (+104 ± 31 Elo; +98 com a correção da parada). A `luna-v10`, de 2026-12-30, tem os pesos da `luna-v9`, o cálculo reescrito em C e duas melhorias na busca. Venceu a `luna-v9` na etapa oficial da catraca, a 20 s por lance, por 28 vitórias, 6 empates e nenhuma derrota (+406 ± 151 Elo, exagerado pela parada cedo). A `luna-v9`, de 2026-12-30, trouxe a avaliação nova, com ataque ao rei, ameaças e pesos separados para o meio-jogo e o final, e uma correção na busca (abaixo). Venceu a `luna-v8` por 30 vitórias, 7 empates e 1 derrota na etapa oficial da catraca (+349 ± 111 Elo, exagerado pela parada cedo; na confirmação do ritmo de treino, +136 ± 29 em 166 partidas). A `luna-v8`, oficial de 2026-12-27 a 30, tem os pesos da `luna-v7` com quatro melhorias na busca (abaixo), +50 ± 20 Elo contra ela na etapa oficial da catraca. A `luna-v7`, oficial de 2026-12-19 a 27, tem os pesos da `luna-v6.2` com a busca nova de 2026-12-19, +108 ± 32 Elo contra ela. A `luna-v6.2`, oficial de 2026-12-16 a 19, é a `luna-v6` com um bônus de 15 centipeões para quem tem a vez de jogar, valendo só até o lance 10, que corrige a dama cedo na abertura (ela jogava 1.e4 c6 2.d4 Qa5+ 3.Bd2 Qb6). Força igual à da v6 dentro do ruído: +9 Elo no ritmo do treino (IC 95% de −15 a +34, 300 pares) e −8 Elo no oficial (IC 95% de −54 a +37, 64 pares); adotada sem catraca por decisão do Lucas. A `luna-v6.1`, com o bônus no jogo inteiro, ficou só dois dias como oficial (−24 Elo no teste oficial; `docs/STATUS.md`). A `luna-v6`, promovida em 2026-12-09 pela catraca em duas etapas contra a `luna-v5`: o ganho é de cerca de **+16 a +19 Elo** no ritmo do treino (1.340 pares da etapa rápida e da confirmação), e a etapa oficial confirmou a direção nas condições de jogo (96 vitórias, 33 empates e 67 derrotas em 196 partidas; intervalo de 95% de cerca de +2 a +90 Elo, porque o teste parou cedo). Nenhuma mudança isolada de gene tem apoio estatístico: só o conjunto melhorou (revisão de 2026-12-10). É o resultado do SPSA nos 19 pesos contínuos (`docs/SPSA.md`), indicada em `luna/versions/oficial.txt`. Uma candidata só substitui a oficial se vencer a catraca.
> - **Busca nas partidas oficiais:** orçamento de tempo (até 20 s na grande maioria dos lances, no máximo 5 lances por partida acima disso) e poda por lance nulo, que fez +77 Elo (IC 95%: +11 a +149) em 64 partidas pareadas. O lance nulo ainda não passou pela catraca.
> - **Busca nova (2026-12-18 e 19):** a busca oficial perdeu o teto de profundidade (+93 ± 27 Elo) e ganhou LMR + PVS com as tabelas mantidas entre os lances (+45 ± 12 Elo a 3 s por lance) e a quiescência só com capturas, SEE e poda delta (+26 ± 8 Elo). O pacote passou pela etapa oficial da catraca: +108 ± 32 Elo em 80 partidas a 20 s por lance (`luna-treinos/catraca-busca/`). As janelas de aspiração continuam desligadas (0 Elo, IC 95%: −43 a +43).
> - **Busca da `luna-v8` (2026-12-27):** a quiescência olha todas as defesas quando o rei está em xeque, as capturas que perdem material vão para o fim da ordem, a previsão de tempo compara camadas de mesma paridade e a tabela de transposição tem tamanho fixo. Juntas, com os mesmos pesos: +22 ± 8 Elo em 1.466 partidas a 3 s por lance e +50 ± 20 Elo (corrigido pela parada: +40) em 204 partidas a 20 s (`luna-treinos/catraca-busca2/`). Cada versão antiga continua jogando com a busca com que foi medida.
> - **Avaliação da `luna-v9` (2026-12-29):** `luna/avaliacao_ampla.py` soma peças atacando em volta do rei, xeques seguros, peças atacadas ou sem defesa, mobilidade por peça e peões passados em detalhe. Os 75 pesos foram ajustados em 112.725 posições avaliadas pelo Stockfish 16. Em 600 posições novas de rei exposto, de partidas humanas fora do ajuste, a perda média por lance caiu de 8,76 para 5,52 pontos de chance de vitória, e os erros graves, de 103 para 62. A busca ganhou o resgate na raiz (`rescue`): quando o tempo acaba logo depois de o melhor lance ser refutado, ela procura outro. SPSA, Texel e as ferramentas de genes ainda não ajustam esses pesos e recusam a `luna-v9`.
> - **Busca da `luna-v10` (2026-12-30):** a parte pesada da busca foi reescrita em C (`luna/nativo/motor.c`), com a mesma árvore do Python (mesmo lance, nota e número de posições em 600 posições) e de 11 a 15 vezes mais posições por segundo que no PyPy. No tabuleiro ela roda em WebAssembly. A poda por futilidade (Heinz 1998) e a parada antecipada que olha a queda da nota fizeram +106 ± 20 Elo em 216 partidas, com os dois lados em C (`luna-treinos/v10/`). Em 600 posições de rei exposto, com um décimo do tempo oficial (2 s), a perda média por lance caiu de 5,19 para 2,01 pontos de chance de vitória e os erros graves, de 59 para 14. Na partida do Lucas ela já não joga 27...Rg7 nem 36...e4.
> - **`luna-v11` (2027-01-02):** nasceu da comparação com as partidas do Carlsen, em que a `luna-v10` perdia mais nos lances 9 a 20 por buscar raso e julgar mal o valor das peças por casa. São três mudanças, cada uma aprovada sozinha na etapa rápida da catraca, a 200 mil posições por lance (Elo do teste de confirmação): correção de valor por peça e casa, ajustada às notas do Stockfish 16 (`casas_*` em `Genome.ampla`, +49 ± 15 em 366 partidas); redução logarítmica dos lances tardios (`lmr_log`, +11 ± 4 em 4.092); e corte dos lances tardios perto do fim da busca (`late_prune`, +44 ± 14 em 348). Partidas e plano em `luna-treinos/v11/`.
> - **Algoritmo genético: arquivado** (decisão de 2026-12-10). O código continua no repositório (`python -m luna train`), mas os próximos ajustes de pesos usam SPSA. Os genes inteiros ficam fixos em `quiescence_depth` 8 e `check_extension` 2.
> - **Treino:** o `treino-v5` (a partir da `luna-v5`, com lance nulo ligado) parou na geração 18 e foi encerrado. A melhor candidata perdeu a catraca contra a `luna-v5` (−19 ± 19 Elo, H0), e a população não melhorou nem nas condições do próprio treino: a seleção quase não enxerga diferenças de força. A medição do efeito das mutações (DFE) indicou o SPSA, que gerou a `luna-v6`.
> - **Aberturas dos testes:** desde 2026-12-02, a régua, a catraca e o treino usam um livro só com 1.e4 c6 (40 linhas da Caro-Kann), para a Luna ficar especialista em 1.e4 e na Caro-Kann.
> - **Rating:** o rating oficial é o do Stockfish (decisão de 2026-12-02). A `luna-v11` ainda não foi medida. **A `luna-v10` mede 2809 ± 51** contra o Stockfish 16 (60 partidas, 28 vitórias, 12 empates e 20 derrotas, medição de 2026-12-30), com erro realista de ±60 a ±80. Essa é a primeira medição com o medidor corrigido: até a `luna-v7`, o árbitro declarava empate por repetição cedo demais e o Stockfish não via o histórico da partida, então os números antigos saíram altos. Refeita do mesmo jeito, **a `luna-v7` mede 2480 ± 51** (25 vitórias, 4 empates e 31 derrotas), e não os 2592 ± 49 de antes. A `luna-v8` e a `luna-v9` não foram medidas. Na régua da Leela Chess Zero, refeita com o medidor corrigido (PR #74), a `luna-v10` mede **2905 ± 57** (27-4-1 contra a de 128 nós, 12-7-13 contra a de 800 e 5-5-22 contra a de 3.200) e a `luna-v7`, **2432 ± 44** (antes, 2510 ± 46). Os números abaixo são das versões anteriores e do medidor antigo (altos, inclusive os da régua da Leela, que usava o mesmo árbitro). Desde 2026-12-10 as partidas com relógio rodam no PyPy (decisão do Lucas), e nessas condições a `luna-v6` mede **2237**, com erro realista de **±60 a ±80**, em 60 partidas contra o Stockfish 16 (31 vitórias, 13 empates, 16 derrotas; o cálculo padrão dá ±49). No CPython ela media 2150 (33-12-15). A diferença, +87 ± 74, aponta para o PyPy, mas sozinha não é significativa. A Luna fica só um pouco mais forte porque a busca oficial tem teto de profundidade (escala + 4 meios-lances): o PyPy faz a Luna chegar ao teto mais cedo (partidas de 404 s em média, contra 525 s), em vez de pensar mais fundo. A `luna-v5` tinha 2043 ± 49, mas foi medida com 14 s fixos por lance e sem lance nulo, então a diferença não mede só os genes. A comparação limpa entre as duas é a da catraca. Na régua da Leela Chess Zero com o livro Caro-Kann, a `luna-v6` mede 2441 ± 49 no PyPy (2425 ± 49 no CPython; `luna-v5`: 2345 ± 49). As escalas da Leela e do Stockfish ainda não fecham entre si (cerca de 200 a 275 pontos de diferença).
> - **Tabuleiro:** o tabuleiro em HTML/JS para jogar contra a Luna joga com a `luna-v11`, reproduz a busca do Python lance a lance e mostra as partidas da `luna-v10` contra o Stockfish. Fica em `tabuleiro/tabuleiro.html`.
> - **Revisão de código de 2026-11-30:** quatro especialistas (ciência da computação, estatística, física e bioinformática) revisaram todo o código. O motor está correto e o treino é reprodutível. O problema principal é que o treino ainda não joga como a Luna oficial (profundidade fixa de 2 a 5 contra ~6 camadas nas oficiais), então os genes de busca são selecionados na condição errada. As próximas correções estão no backlog de [docs/STATUS.md](docs/STATUS.md).
>
> O relatório completo do que já foi feito e do que falta está em [docs/STATUS.md](docs/STATUS.md).

## Etapas do projeto

| # | Etapa | Status |
|---|-------|--------|
| 1 | Jogo de xadrez funcional com todas as regras validadas | **Concluída** ([PR #2](https://github.com/lucas-kiozy/evolutiveChess/pull/2)) |
| 2 | Luna: IA evolutiva com algoritmo genético | **Concluída** ([PR #1](https://github.com/lucas-kiozy/evolutiveChess/pull/1)) |
| 3 | Self-play paralelo: Luna contra Luna, seleção dos melhores descendentes | **Concluída** ([PR #1](https://github.com/lucas-kiozy/evolutiveChess/pull/1)); `treino-v5` encerrado na geração 18 |
| 4 | Medição de rating (meta inicial: ~1600) | **Meta atingida:** a `luna-v10` mede 2809 ± 51 contra o Stockfish e 2905 ± 57 na régua da Leela |
| 5 | Luna jogando no Lichess, partida a partida, e evoluindo | Em andamento: bot pronto e ligado à Luna oficial; a Luna entra quando houver um caminho claro de aperfeiçoamento. Falta também a conta BOT do Lucas |

O detalhamento de cada etapa, com backlog e critérios de pronto, está em [docs/STATUS.md](docs/STATUS.md).

## Critério de aptidão da Luna

Definido pelo Lucas para escolher os melhores descendentes. Cada partida dá pontos à Luna, e os pontos são somados em todas as partidas da geração:

| Resultado | Pontos |
|-----------|--------|
| Vitória (xeque-mate) | +5 |
| Vitória por desistência do adversário | +5 desde a revisão do AG de 2026-11-28 (os treinos até o `treino-v4` davam +6, com 1 de bônus) |
| Empate | +2 |
| Derrota | -1 |

Se duas Lunas empatarem na soma, os desempates são, nesta ordem:

1. **Mais pontos de captura** em empates e derrotas: peão 0,1, cavalo 0,3, bispo 0,4, torre 0,6, dama 2.
2. **Menos xeques nas vitórias:** o ideal é vencer sendo objetivo no ataque.
3. **Menos lances até o xeque-mate.**

## Como a Luna pensa

As regras, a avaliação e a busca da Luna estão em Python puro, e desde a `luna-v10` a parte pesada da busca também existe em C (`luna/nativo/`), com exatamente a mesma árvore e cerca de **800 mil posições (nós) por segundo**. O C é compilado sozinho na primeira vez, se a máquina tiver `cc`, `gcc` ou `clang`; sem compilador, a busca segue no Python, com um aviso (`LUNA_NATIVO=0` desliga o C). Depois de mudar `motor.c`, rode `python tools/embutir_nativo.py` para atualizar o tabuleiro. Em Python, a Luna analisa cerca de **16 a 19 mil posições por segundo** no CPython. No **PyPy** (`pypy3 -m luna ...`) o mesmo código analisa cerca de **70 mil nós por segundo**, com exatamente os mesmos lances, escores e nós (`tools/bench_busca.py`, medido em 2026-12-10). Para cada lance ela faz uma busca alfa-beta com aprofundamento iterativo: olha 1 meio-lance à frente, depois 2, 3 e assim por diante, reaproveitando o que aprendeu na camada anterior. Ajudam a busca a tabela de transposição, os lances killer, a heurística history, a quiescência sobre capturas, as extensões em xeque e, nas partidas oficiais e no `treino-v5`, a poda por lance nulo. A redução de lances tardios (LMR) e as janelas de aspiração estão no código, mas desligadas. A avaliação de cada posição vem dos 21 genes do genoma, que o algoritmo genético ajusta, mais o gene fixo `turn_bonus` (bônus de vez de jogar, fora do ajuste).

| Onde | Profundidade mínima (meios-lances) | Tempo por lance |
|------|-------------------------------------|-----------------|
| Partidas oficiais (rating, promoção, Lichess) | 2 nos lances 1 a 9, 4 nos 10 a 16, 5 do 17 em diante, e até 4 a mais quando sobra tempo | Orçamento: teto normal de 20 s; para cedo se o melhor lance se repete por 3 camadas; passa de 20 s (até 40 s) só se o melhor lance mudar ou a avaliação cair meio peão, e no máximo em 5 lances por partida |
| Treino (Luna contra Luna) | 2/3/4/5 nos lances 1 a 10, 11 a 29, 30 a 45 e 46 em diante | Limite de 200 mil nós por lance desde o `treino-v5`, para o treino ser igual em qualquer máquina; na prática o limite não chega a atuar (o máximo medido por lance ficou entre 49 mil e 103 mil nós), então quem manda é a profundidade fixa. Os treinos até o `treino-v4` usavam 14 s fixos |

No Lichess a Luna abre sempre 1.e4 de brancas e 1...c6 de pretas, sorteia entre lances que diferem até 5 centipeões para não repetir partidas e encolhe os tetos de tempo conforme o relógio. O desafio automático é 15+5. Nas medições de rating não há sorteio, e as partidas começam do livro de aberturas, com pares de cores trocadas.

Na validação do orçamento de tempo (128 partidas, 2026-11-28), nenhuma das 96 partidas da Luna passou de 5 lances acima de 20 s. A mediana ficou em 6,2 s por lance, e 93% dos lances levaram até 20 s. Contra a Leela de 16 nós, a Luna com orçamento fez 14 pontos em 32, contra 9,5 da versão de 14 s fixos nas mesmas aberturas. Os detalhes estão em [docs/STATUS.md](docs/STATUS.md).

## Organização do trabalho

O projeto é tocado por frentes de trabalho com focos diferentes, cada uma numa conversa própria do projeto no Claude:

| Frente | Responsabilidade |
|--------|------------------|
| Motor de xadrez | Tabuleiro, geração de lances legais, validação de todas as regras, testes |
| Luna | Genoma, função de avaliação, busca, operadores genéticos, self-play paralelo |
| Rating e Lichess | Medição de rating contra adversários calibrados, integração com a API de bots do Lichess |
| Documentação | Este README e o relatório em `docs/`, atualizados a cada alteração concluída |

Por enquanto só a frente de documentação tem um agente definido no repositório, em [.claude/agents/documentador.md](.claude/agents/documentador.md).

O repositório também traz três skills do Claude, em `.claude/skills/`, que usam o código do projeto:

| Skill | Para que serve |
|-------|----------------|
| `luna-treino` | Treinar a Luna: rodar ou retomar gerações e resumir o treino |
| `validar-regras-xadrez` | Conferir se um lance ou uma posição é legal no `chess_engine` e explicar o motivo |
| `relatorio-evolucao-luna` | Relatório de evolução da Luna: tendência de mates, genes que mudaram, gráfico e Elo entre gerações |

## Estrutura do repositório

```
.
├── README.md                   # visão geral (este arquivo)
├── chess_engine/               # motor de xadrez em Python puro (etapa 1)
│   ├── API.md                  # interface pública do motor
│   └── tests/                  # regras, perft e comparação com python-chess
├── luna/                       # IA evolutiva: genoma, busca, algoritmo genético (etapas 2 e 3)
│   └── versions/               # versões nomeadas da Luna
├── rating/                     # estimativa de rating contra o Stockfish (etapa 4; guia em GUIA.md)
├── lichess_bot/                # bot do Lichess, uma partida por vez (etapa 5; guia em GUIA.md)
├── docs/
│   ├── STATUS.md               # relatório: o que foi feito e backlog
│   └── REFERENCIAS.md          # base científica e técnica do projeto
├── tools/                      # utilitários, como o comparador de velocidade dos backends
├── plans/                      # planos de implementação
├── pyproject.toml              # pacote e dependências (pip install -e ".[dev]")
├── .github/workflows/ci.yml    # testes e lint a cada PR
└── .claude/
    ├── agents/documentador.md  # agente que mantém a documentação
    └── skills/                 # skills de treino, validação de regras e relatório da Luna
```

## Como executar

Requer Python 3.10 ou mais novo. O motor não tem dependências. A Luna usa o motor próprio por padrão; `python-chess` só é necessário no backend alternativo e nos testes de comparação.

```bash
# instalar com as dependências de desenvolvimento e de todos os pacotes
pip install -e ".[dev]"
```

```bash
# jogar no terminal (você contra você)
python -m chess_engine

# jogar contra lances aleatórios, de pretas
python -m chess_engine --aleatorio --pretas

# começar de uma posição FEN
python -m chess_engine --fen "r1bqkbnr/pppp1ppp/2n5/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R w KQkq - 2 3"

# treinar a Luna: 10 gerações de 8 Lunas, 18 partidas por Luna e 2 campeãs passadas
python -m luna train --run-dir treinos/meu-treino --generations 10 --population 8 --games-per-luna 18 --hall-of-fame 2

# ver o histórico e a melhor Luna do treino
python -m luna show --run-dir treinos/meu-treino

# salvar a melhor Luna como versão nomeada (vai para luna/versions/) e listar as versões
python -m luna export --run-dir treinos/meu-treino --name luna-v1
python -m luna versions

# match de promoção: a candidata só vira a Luna oficial se vencer a atual (docs/CATRACA.md)
python -m luna promote --run-dir treinos/meu-treino --name luna-v6 --out desafios/luna-v6

# várias candidatas: pré-seleção de 32 partidas e desafio da melhor, retomável
tools/catraca.sh desafios/v6 candidata-a.json candidata-b.json

# ajustar os pesos da avaliação pelo método de Texel (gera uma candidata para a catraca)
python -m luna.texel --partidas treinos/meu-treino --base luna-v5 --saida candidata-texel.json

# efeito controlado de um gene, com clones, no treino e nas condições oficiais
python tools/confronto_genes.py --base luna-v5 --gene check_extension --valores 1 2 3 \
    --condicoes treino oficial --pares 343 --out confrontos/check-extension

# testes de todos os pacotes
python -m pytest
```

Rodar `python -m luna train` de novo com o mesmo `--run-dir` continua o treino de onde parou. Desde a revisão do AG de 2026-11-28, um treino novo é **congelado**: a configuração salva é lida como está, cada geração grava a configuração e o SHA do código, e mudar busca, limite ou avaliação exige um treino novo. Os treinos antigos continuam rodando como antes.

Para medir o rating da Luna oficial contra o Stockfish e para colocá-la no Lichess, use `--player luna.player:official_factory` (rating) ou `--player luna.player:lichess_factory` (Lichess, com 1.e4 / 1...c6 fixos e um ruído pequeno para não repetir partidas) e siga [rating/GUIA.md](rating/GUIA.md) e [lichess_bot/GUIA.md](lichess_bot/GUIA.md).

## Referências

A base científica das escolhas do projeto (algoritmos genéticos aplicados a xadrez, sistemas de rating) está em [docs/REFERENCIAS.md](docs/REFERENCIAS.md).
