# Relatório de status do projeto

**Última atualização:** 2026-12-30 (`luna-v10`: busca em C e poda por futilidade)
**Atualizado por:** agente de documentação ([.claude/agents/documentador.md](../.claude/agents/documentador.md))

Este relatório é atualizado depois de cada alteração concluída no repositório. Itens de PRs ainda em revisão aparecem como `[~]` e só passam a `[x]` quando o PR é mergeado no `main`.

**Último commit do `main` coberto:** `396afbd`

Legenda: `[x]` concluído no `main` · `[~]` em andamento ou em PR aberto · `[ ]` não iniciado

---

## Resumo

| # | Etapa | Status | Progresso |
|---|-------|--------|-----------|
| 0 | Base do projeto (repositório, documentação, frentes de trabalho) | **Concluída** | Pacote, testes e CI no `main` pelo [PR #5](https://github.com/lucas-kiozy/evolutiveChess/pull/5); falta só o lint bloqueante |
| 1 | Jogo de xadrez com regras validadas | **Concluída** | Motor mergeado no `main` pelo [PR #2](https://github.com/lucas-kiozy/evolutiveChess/pull/2) |
| 2 | Luna: IA evolutiva com algoritmo genético | **Concluída** | Luna no `main` pelo [PR #1](https://github.com/lucas-kiozy/evolutiveChess/pull/1); 21 genes desde o [PR #11](https://github.com/lucas-kiozy/evolutiveChess/pull/11); Luna oficial `luna-v5` desde o [PR #24](https://github.com/lucas-kiozy/evolutiveChess/pull/24) |
| 3 | Self-play paralelo e seleção de descendentes | **Concluída** | Laço no `main` pelo [PR #1](https://github.com/lucas-kiozy/evolutiveChess/pull/1); 7.000 partidas de treino até a geração 32; catraca de promoção e ordenação por Bradley–Terry desde o [PR #11](https://github.com/lucas-kiozy/evolutiveChess/pull/11); `treino-v5` (com lance nulo) parado na geração 18 e encerrado; a candidata `v5-g0018` perdeu a catraca contra a `luna-v5` (H0) |
| 4 | Medição de rating (meta ~1600) | **Meta atingida** | A `luna-v4` mede 1936 ± 47 (IC 90%: 1859 a 2013) em profundidade 3: o limite inferior passa de 1600. Desde o [PR #24](https://github.com/lucas-kiozy/evolutiveChess/pull/24), a oficial é a `luna-v5`, que venceu a `luna-v4` por +25 ± 10 Elo e mede 2043 ± 49 contra o Stockfish. Desde o [PR #36](https://github.com/lucas-kiozy/evolutiveChess/pull/36), a oficial é a `luna-v6`: **2237** contra o Stockfish nas condições oficiais, já no PyPy (rating oficial desde 2026-12-11; erro realista de ±60 a ±80; no CPython media 2150), e 2441 ± 49 na régua da Leela com o livro Caro-Kann (2425 ± 49 no CPython; `luna-v5`: 2345 ± 49 na mesma régua) |
| 5 | Luna jogando no Lichess | Em andamento | Bot no `main` pelo [PR #4](https://github.com/lucas-kiozy/evolutiveChess/pull/4), com orçamento de tempo de 20 s, 1.e4/1...c6, sorteio pequeno e desafio 15+5 desde o [PR #25](https://github.com/lucas-kiozy/evolutiveChess/pull/25). Novo critério (2026-11-30): a Luna entra no Lichess quando houver um caminho claro para o seu aperfeiçoamento (treino nas condições oficiais e medida de força confiável). Falta também o Lucas criar a conta BOT e o token, o [PR #14](https://github.com/lucas-kiozy/evolutiveChess/pull/14) (desistência e ritmo no Lichess) e o aprendizado online |

---

## O que já foi feito

| Data | Alteração | Etapa | Referência |
|------|-----------|-------|------------|
| 2026-10-07 | Repositório criado (vazio) | 0 | — |
| 2026-10-07 | README, relatório de status, referências e agente de documentação | 0 | Primeiro commit do `main` |
| 2026-10-07 | Motor de xadrez com todas as regras, FEN, SAN, PGN e jogo no terminal | 1 | [PR #2](https://github.com/lucas-kiozy/evolutiveChess/pull/2) |
| 2026-10-07 | Luna: genoma, avaliação, busca alfa-beta, algoritmo genético, self-play paralelo, aptidão 5/2/-1, PGN por geração, versões nomeadas | 2 e 3 | [PR #1](https://github.com/lucas-kiozy/evolutiveChess/pull/1) |
| 2026-10-07 | Estimativa de rating contra Stockfish e bot do Lichess pela Bot API oficial | 4 e 5 | [PR #4](https://github.com/lucas-kiozy/evolutiveChess/pull/4) |
| 2026-10-07 | `pyproject.toml`, CI no GitHub Actions e plano de base e integração (`plans/`) | 0 | [PR #5](https://github.com/lucas-kiozy/evolutiveChess/pull/5) |
| 2026-10-07 | Skills `luna-treino`, `validar-regras-xadrez` e `relatorio-evolucao-luna` | 0 | [PR #6](https://github.com/lucas-kiozy/evolutiveChess/pull/6) |
| 2026-10-07 | Primeira versão nomeada da Luna (`luna-v1`), ponto de comparação para os próximos treinos | 3 | [PR #7](https://github.com/lucas-kiozy/evolutiveChess/pull/7) |
| 2026-10-07 | Comparador de velocidade entre os backends | 2 | [PR #8](https://github.com/lucas-kiozy/evolutiveChess/pull/8) |
| 2026-10-07 | `chess_engine` como backend padrão da Luna; avisos do lint limpos em `luna/` | 2 | [PR #9](https://github.com/lucas-kiozy/evolutiveChess/pull/9) |
| 2026-10-07 | Menos ruído na seleção: 18 partidas por Luna, elite com resultados acumulados, partidas contra campeãs passadas | 3 | [PR #10](https://github.com/lucas-kiozy/evolutiveChess/pull/10) |
| 2026-10-08 | Busca de empate forçado mais leve, para a desistência funcionar no meio-jogo | 3 | [PR #18](https://github.com/lucas-kiozy/evolutiveChess/pull/18) |
| 2026-10-08 | Regra única de empate forçado antes de desistir, para treino, rating, Lichess e tabuleiro | 3, 4 e 5 | [PR #17](https://github.com/lucas-kiozy/evolutiveChess/pull/17) |
| 2026-10-08 | Desistência nas partidas de treino e vitória por desistência na régua (6) | 3 | [PR #16](https://github.com/lucas-kiozy/evolutiveChess/pull/16) |
| 2026-11-30 | README e este relatório com o status de 2026-11-30, a revisão de código dos especialistas e o novo critério para o Lichess | 0 | [PR #30](https://github.com/lucas-kiozy/evolutiveChess/pull/30) |
| 2026-11-29 | Documentação: `treino-v5` com a poda por lance nulo ligada | 3 | [PR #29](https://github.com/lucas-kiozy/evolutiveChess/pull/29) |
| 2026-11-29 | LMR e janelas de aspiração na busca, testadas sozinhas e desligadas (−44 e 0 Elo) | 2 | [PR #28](https://github.com/lucas-kiozy/evolutiveChess/pull/28) |
| 2026-11-29 | Régua de rating contra a Leela de 4 e 16 nós (`luna-v5` 2308 ± 36) e poda por lance nulo nas partidas oficiais (+77 Elo) | 2 e 4 | [PR #27](https://github.com/lucas-kiozy/evolutiveChess/pull/27) |
| 2026-11-28 | Revisão do AG: treino congelado, partidas pareadas, faixas maiores, elite sem ruído congelado, catraca pré-registrada, Texel e confronto controlado de genes | 2 e 3 | [PR #26](https://github.com/lucas-kiozy/evolutiveChess/pull/26) |
| 2026-11-28 | Orçamento de tempo nas partidas oficiais (teto 20 s, parada antecipada, até 5 lances por partida estendidos até 40 s), 1.e4/1...c6 fixos, sorteio de até 5 cp no Lichess e desafio 15+5 | 3, 4 e 5 | [PR #25](https://github.com/lucas-kiozy/evolutiveChess/pull/25) |
| 2026-11-20 | `luna-v5` vira a Luna oficial (venceu a `luna-v4` por +25 ± 10 Elo em 704 partidas) | 3 e 4 | [PR #24](https://github.com/lucas-kiozy/evolutiveChess/pull/24) |
| 2026-11-18 | Busca com tabela de transposição, killer moves e history; até 4 meios-lances extras nas partidas oficiais; teste sequencial da catraca corrigido | 2, 3 e 4 | [PR #23](https://github.com/lucas-kiozy/evolutiveChess/pull/23) |
| 2026-11-02 | Limite de 14 s por lance, com aprofundamento iterativo, em treino, rating, promoção e Lichess | 3, 4 e 5 | [PR #22](https://github.com/lucas-kiozy/evolutiveChess/pull/22) |
| 2026-10-31 | Profundidade de busca por lance: 2/4/5 nas partidas oficiais e 2/3/4/5 no treino | 3, 4 e 5 | [PR #21](https://github.com/lucas-kiozy/evolutiveChess/pull/21) |
| 2026-10-30 | `luna-v4` vira a Luna oficial (venceu a `luna-v3` por +69 ± 24 Elo; 1936 ± 47 contra o Stockfish) | 3 e 4 | [PR #20](https://github.com/lucas-kiozy/evolutiveChess/pull/20) |
| 2026-10-08 | A jogadora da Luna expõe `last_score`, usado pela regra de desistência | 5 | [PR #15](https://github.com/lucas-kiozy/evolutiveChess/pull/15) |
| 2026-10-08 | `luna-v3` vira a Luna oficial (venceu a `luna-v2` na catraca por +182 ± 51 Elo); `promote --candidate` aceita arquivos de fora de `luna/versions/` | 3 e 4 | [PR #13](https://github.com/lucas-kiozy/evolutiveChess/pull/13) |
| 2026-10-08 | Janela de profundidade 3 do treino nos lances 8 a 12 (2,3 vezes mais lento que só profundidade 2) | 3 | [PR #12](https://github.com/lucas-kiozy/evolutiveChess/pull/12) |
| 2026-10-08 | Catraca de promoção com teste sequencial, Luna oficial `luna-v2`, jogadora oficial para rating e Lichess, 7 genes novos de busca e de final (21 no total), ordenação por Bradley–Terry e profundidade 3 do lance 5 ao 12 no treino | 2, 3, 4 e 5 | [PR #11](https://github.com/lucas-kiozy/evolutiveChess/pull/11) |
| 2026-12-20 | Rating da `luna-v7`: 2592 ± 49 contra o Stockfish 16 (60 partidas, 25-20-15, PyPy) e 2510 ± 46 na régua da Leela de 4, 16, 128 e 800 nós; tabuleiro com as partidas novas | 4 | [PR #50](https://github.com/lucas-kiozy/evolutiveChess/pull/50) |
| 2026-12-21 | Correções da rodada de especialistas de 2026-12-21: suíte tática WAC versionada (`tools/suites/wac.epd`, `tools/suite_tatica.py`), `bench_busca --oficial D` com assinatura, invariantes da busca e testes `xfail` da quiescência em xeque, erro quando `qs_see` roda num backend sem SEE, commit e interpretador gravados nos resultados da catraca, cabeçalhos dos documentos e acessibilidade básica do tabuleiro. Fase 1 da mesma revisão: cada versão guarda a própria busca oficial (`busca_oficial` no JSON; versões antigas jogam com a busca de antes da v7), regime de teste `nos:N` que usa o orçamento inteiro de nós, e avaliação, profundidade, nós e tempo de cada lance da Luna nos comentários do PGN do rating (`[%eval]`, `[%depth]`, `[%nodes]`, `[%emt]`) | 0, 2 e 4 | [PR #51](https://github.com/lucas-kiozy/evolutiveChess/pull/51) |
| 2026-12-21 | Busca mais rápida com a árvore idêntica (fase 2 da revisão de 2026-12-21): no horizonte e antes da tabela de transposição só se confere se existe lance legal, cache da avaliação estática por posição e chaves Zobrist de 63 bits. Bancada oficial na profundidade 4 (40 posições, CPython): 13,8 mil → 19,4 mil nós/s (1,41x), mesma assinatura (mesmos lances, escores e nós) | 2 | [PR #52](https://github.com/lucas-kiozy/evolutiveChess/pull/52) |
| 2026-12-21 | Tabuleiro sem os dados mortos das gerações (983 KB → 254 KB), gráfico da evolução do Elo das versões oficiais e botões de copiar FEN e PGN | 6 | [PR #53](https://github.com/lucas-kiozy/evolutiveChess/pull/53) |
| 2026-12-21 | Fase 3 (S2.1) e fase 4 da revisão de 2026-12-21: opções `qs_evasions` (quiescência em xeque gera todas as evasões e enxerga o mate) e `qs_checks` (xeques quietos na primeira camada da quiescência), ambas desligadas na busca oficial até passarem na catraca; na WAC a 20 mil nós, 176 → 181 (só evasões) → 196 de 300 (evasões + xeques, McNemar p = 0,0003). FEN do teste do garfo corrigida (era impossível e o `xfail` passava pelo motivo errado). Suítes táticas estratificadas por tema e faixa de rating a partir do banco de problemas do Lichess (`tools/suite_puzzles.py`, `tools/suites/puzzles-dev.epd`; a parte selada fica fora do repositório) | 2 | [PR #54](https://github.com/lucas-kiozy/evolutiveChess/pull/54) |
| 2026-12-21 | Opção `order_see` (fase 3 da revisão de 2026-12-21): na busca principal, capturas que perdem na troca estática vão para depois dos killers e podem ser reduzidas pela LMR; desligada até passar na SPRT. WAC a 20 mil nós: 176 → 180 de 300 (4 a 0, McNemar p = 0,125); com `qs_evasions` e `qs_checks`, 196 → 201. Opção `time_parity`: o orçamento de tempo prevê a próxima camada pela média geométrica das duas últimas razões (as camadas pares custam ~3,0x e as ímpares ~2,1x); erro típico da previsão de 2,63x para 2,30x em 20 posições da bancada; desligada até a SPRT | 2 | [PR #55](https://github.com/lucas-kiozy/evolutiveChess/pull/55) |
| 2026-12-21 | Opção `tt_fixed` (S3.5 da revisão de 2026-12-21): tabela de transposição de tamanho fixo (2^20 índices com duas vagas, uma por profundidade e outra que sempre substitui, chave inteira e geração por busca), no lugar do `dict` esvaziado inteiro a cada 500 mil entradas. Mesmos lances e escores numa busca isolada; nós/s iguais no PyPy (89,7 mil); desligada até a SPRT | 2 | [PR #56](https://github.com/lucas-kiozy/evolutiveChess/pull/56) |
| 2026-12-21 | Calibração das suítes (fase 4): `suite_tatica` passa a usar a busca oficial de cada versão. WAC a 20 mil nós: v5 159, v6.2 163, v7 176 de 300 (v5 × v7, McNemar p = 0,002), então a WAC separa as versões. Puzzles dev do Lichess: 87% para as três, então eles servem só contra regressões (detalhes em `luna-treinos/calibracao-suites/LEIA-ME.md`) | 4 | [PR #57](https://github.com/lucas-kiozy/evolutiveChess/pull/57) |
| 2026-12-22 | Tabuleiro: operável por teclado e leitor de tela (casas como células de grade com rótulo "e4, peão branco; destino possível", setas e Enter, uma casa no Tab), campo para digitar o lance em SAN ou UCI nas abas Jogar e Estudo, e barra de vantagem no Estudo (chance de vitória pela curva do Lichess); teste de navegador `tabuleiro/tests/teclado.cjs` | 6 | [PR #58](https://github.com/lucas-kiozy/evolutiveChess/pull/58) |
| 2026-12-22 | Tabuleiro: colar um PGN no Estudo (cabeçalho `[FEN]` opcional; comentários, variantes e NAGs ignorados; avisa o primeiro lance ilegal) | 6 | [PR #59](https://github.com/lucas-kiozy/evolutiveChess/pull/59) |
| 2026-12-22 | Tabuleiro: as 80 partidas contra o Stockfish anotadas pelo Stockfish 16 a 100 mil nós por posição (`tools/anotar_partidas.py`); no replay, barra de vantagem, seta com o melhor lance do Stockfish, marcas `?!`/`?`/`??` pelos limiares do Lichess e gráfico de avaliação clicável. Nas 60 partidas da medição de rating, a Luna fez 198 imprecisões, 47 erros e 24 erros graves em 3.619 lances | 6 | [PR #60](https://github.com/lucas-kiozy/evolutiveChess/pull/60) |
| 2026-12-22 | Tabuleiro: aba "Ache a tática" com três baralhos: 77 erros da Luna contra o Stockfish (a solução é o lance do Stockfish), 389 problemas do Lichess (1 de cada 4 da suíte de desenvolvimento, com filtro por rating) e as 300 posições da WAC; lance por clique, teclado ou digitado, ver solução, tentar de novo, placar e "Abrir no Estudo" (`tools/taticas_tabuleiro.py`, teste `tabuleiro/tests/taticas.cjs`) | 6 | [PR #61](https://github.com/lucas-kiozy/evolutiveChess/pull/61) |
| 2026-12-22 | Tabuleiro: a barra de vantagem não some mais entre os lances (pedido do Lucas). Ela sempre ocupa o mesmo lugar, então o tabuleiro não muda de tamanho entre lances nem entre abas, e mantém a avaliação anterior, esmaecida, até a nova chegar | 6 | [PR #62](https://github.com/lucas-kiozy/evolutiveChess/pull/62) |
| 2026-12-24 | Tabuleiro, aba Estudo (pedido do Lucas): setas de início, voltar, avançar e fim logo abaixo do tabuleiro, com slider e lista de lances clicável, sem apagar a partida ao voltar; outro lance abre uma variante e "Voltar à partida importada" a desfaz. PGN e FEN entram pelo mesmo campo, "Importar PGN ou FEN", que reconhece o formato | 6 | [PR #63](https://github.com/lucas-kiozy/evolutiveChess/pull/63) |
| 2026-12-24 | Tabuleiro, etapa 1 da avaliação de design e UX (escolha do Lucas): a partida, o estudo, a posição no replay e as táticas ficam guardados no aparelho e voltam no mesmo ponto ao reabrir; "Rever partida" e "Abrir no Estudo" levam todos os lances; a barra de vantagem não mostra mais a avaliação de outra posição; a FEN importada mantém o en passant e o número do lance; "Tentar de novo" esconde a seta da solução; marcas `?!`/`?`/`??` com contraste de pelo menos 4,5:1; sem o texto de introdução acima do tabuleiro (pedido do Lucas) (teste `tabuleiro/tests/retomar.cjs`) | 6 | [PR #64](https://github.com/lucas-kiozy/evolutiveChess/pull/64) |
| 2026-12-24 | Tabuleiro, etapa 2 da avaliação de design e UX (aprovada pelo Lucas), tela do celular: abas no topo com nomes curtos (Estudo, Jogar, Partidas, Táticas); linha de estado e botões da aba colados no tabuleiro, na primeira tela a partir de 360x640; aviso com "Desfazer" depois de "Nova partida", trocar de lado, "Apagar os lances", importar ou abrir algo por cima do estudo; "Voltar lance" com a Luna pensando; o Estudo abre com as regras valendo e "Editar" monta a posição, com a paleta junto do tabuleiro e volta passo a passo (teste `tabuleiro/tests/tela.cjs`) | 6 | [PR #65](https://github.com/lucas-kiozy/evolutiveChess/pull/65) |
| 2026-12-24 | Tabuleiro, etapa 3 da avaliação de design e UX (aprovada pelo Lucas), aprender com os erros. Táticas: o lance errado sai sozinho do tabuleiro; "Dica" marca a peça e diz o tema; depois da resposta aparecem o tema explicado, a solução inteira para ver lance a lance e o que ela rende; o que foi errado ou resolvido com ajuda volta em 3, 7 e 21 dias, no baralho "para rever". Partidas: "Melhor era X" nos erros, com seta laranja, e botões "Erro anterior" e "Próximo erro". Baralhos refeitos com o Stockfish 16 a 1 milhão de nós por posição: lances quase tão bons quanto a solução também valem (30 das 72 posições da Luna e 52 das 300 da WAC têm algum), 5 "erros" da Luna saíram porque a análise maior não os confirmou e 6 soluções mudaram (testes `tabuleiro/tests/revisao.cjs` e `tools/tests/test_taticas_tabuleiro.py`) | 6 | [PR #66](https://github.com/lucas-kiozy/evolutiveChess/pull/66) |
| 2026-12-27 | Opções de busca da revisão de 2026-12-21 testadas em partidas contra a busca oficial da `luna-v7`, com os mesmos pesos, a 3 s por lance (SPRT [0, +10], alfa = beta = 5%). `qs_evasions`, `order_see`, `time_parity` e `tt_fixed` juntas: **+22 ± 8 Elo** em 733 pares (610 vitórias, 337 empates, 519 derrotas; H1; +18,7 com a correção da parada). `qs_evasions` sozinha parou com 405 pares sem conclusão (+4 Elo, IC 95%: −17 a +24). `qs_checks` saiu do pacote: gera e testa todos os lances quietos na entrada da quiescência, e a busca cai de 74 a 77 mil para 45 mil nós/s e perde quase 1 meio-lance de profundidade; as cinco juntas estavam em −95 Elo (IC 95%: −181 a −20) quando o teste foi parado com 28 pares. A WAC a nós fixos não enxerga esse custo. As opções seguem desligadas na busca oficial até a etapa oficial da catraca | 2 | [PR #68](https://github.com/lucas-kiozy/evolutiveChess/pull/68) |
| 2026-12-24 | Tabuleiro, etapa 4 e última da avaliação de design e UX (aprovada pelo Lucas), acabamentos: as peças deslizam e também se movem arrastando; o fim da partida aparece numa faixa que some sozinha, longe do rei em mate; lances mostrados em português (C B T D R), com o PGN copiado nas letras do padrão, e aceitos nas duas notações, digitados ou colados; coordenadas, pontos de destino e barra de vantagem mais legíveis; botões e campos com pelo menos 44 px; textos técnicos, evolução e genoma recolhidos. Defeitos corrigidos: tripla repetição travava o Estudo no meio da linha; desistir sem ter jogado contava ponto para a Luna; dois PGNs colados viravam uma partida só; nomes e resultado do PGN se perdiam; `fxg8Q`, `o-o`, `e.p.`, `½-½` e casa de origem a mais eram recusados; "profundidade ?"; ponto de erro achatado no gráfico (teste `tabuleiro/tests/acabamento.cjs`) | 6 | [PR #67](https://github.com/lucas-kiozy/evolutiveChess/pull/67) |
| 2026-12-27 | `luna-v8`: os pesos da `luna-v7` com `qs_evasions`, `order_see`, `time_parity` e `tt_fixed` na busca oficial. Etapa oficial da catraca, 20 s por lance, SPRT [−10, +15], alfa = beta = 5%: **+50 ± 20 Elo** em 204 partidas (88 vitórias, 57 empates, 59 derrotas; H1; +40 com a correção da parada). A `luna-v7` continua com a busca com que foi medida. O tabuleiro tem as mesmas quatro opções, conferidas contra o Python em 84 buscas de profundidade 4 e 5 (mesmo lance, escore e nós); a tabela dele tem 524 mil posições, contra 2 milhões no Python. O rating da `luna-v8` ainda não foi medido | 2 e 4 | [PR #69](https://github.com/lucas-kiozy/evolutiveChess/pull/69) |
| 2026-12-29 | Tabuleiro, aba Estudo: a barra de vantagem passa a ser do Stockfish 10 (WebAssembly, embutido por `tools/embutir_stockfish.py`), e a sugestão continua da Luna, com a nota do Stockfish e o lance melhor quando ela erra. Motivo: numa partida do Lucas com o rei exposto, a barra da Luna dava 8,2 às pretas onde o Stockfish 16 dá cerca de 1,8, e a Luna sugeria os dois erros decisivos (27...Rg7 e 36...e4). Nas 68 posições finais dessa partida, o erro médio da barra contra o Stockfish 16 cai de 17,8 para 6,7 pontos de chance de vitória. A fraqueza da Luna com rei exposto continua (teste `tabuleiro/tests/avaliacao.cjs`) | 6 | [PR #70](https://github.com/lucas-kiozy/evolutiveChess/pull/70) |
| 2026-12-30 | `luna-v9` (pedido do Lucas: melhorar as sugestões da Luna, de preferência também jogando). **Avaliação nova** (`luna/avaliacao_ampla.py`): ataque ao rei, xeques seguros, ameaças, mobilidade por peça, peões passados em detalhe e pesos separados para o meio-jogo e o final; 75 pesos ajustados por regressão em 112.725 posições com nota do Stockfish 16. **Resgate na raiz** (`rescue`): na partida do Lucas, a `luna-v8` jogava 22...Rxg6, que o próprio cálculo já via levar mate, porque o tempo acabava antes de comparar outro lance. Catraca contra a `luna-v8`: etapa rápida +165 ± 34 Elo (88 partidas), confirmação **+136 ± 29** (166 partidas) e etapa oficial, a 20 s, **30-7-1 em 38 partidas** (+349 ± 111, H1; o teste parou cedo, em 19 pares, então o tamanho do ganho está exagerado). Rei exposto, 600 posições de partidas humanas fora do ajuste, 60 mil nós: perda média por lance 8,76 → 5,52 (−3,24 ± 0,59) e erros graves 103 → 62. Na partida do Lucas, 4,2 → 2,4, mas a Luna ainda joga 36...e4 e exagera a vantagem com o rei exposto. Mais extensões de xeque não deram ganho (−0,04 ± 0,16) e ficaram de fora. O tabuleiro joga igual ao Python (`tabuleiro/tests/test_paridade.py`). Rating ainda não medido | 2, 4 e 6 | [PR #71](https://github.com/lucas-kiozy/evolutiveChess/pull/71) |
| 2026-12-30 | `luna-v10` (escolha do Lucas entre os caminhos dos especialistas: "busca primeiro, depois C"). **Busca:** poda por futilidade (Heinz 1998) e parada antecipada que não chama de estável um lance cuja nota despenca (`futility`, `stable_drop`): +106 ± 20 Elo em 216 partidas (112-56-48, H1), com os dois lados em C, a 1 s por lance. **Cálculo em C** (`luna/nativo/motor.c`, opção `native`): geração de lances, avaliação ampla, SEE, tabela de transposição e busca abaixo da raiz, com a árvore idêntica à do Python (mesmo lance, nota e nós em 600 posições a 20 mil nós) e de 11 a 15 vezes mais posições por segundo que no PyPy. A raiz, o tempo e o resgate continuam no Python e no JS. No tabuleiro o mesmo C roda em WebAssembly (31 KB, `tools/embutir_nativo.py`), e o JS fica de reserva. Etapa oficial contra a `luna-v9`, a 20 s: 28 vitórias, 6 empates e nenhuma derrota (+406 ± 151 Elo, exagerado pela parada cedo), em 34 partidas (H1). Em 600 posições de rei exposto, com um décimo do tempo oficial (2 s), a perda média por lance caiu de 5,19 para 2,01 pontos de chance de vitória e os erros graves, de 59 para 14. Na partida do Lucas ela já não joga 27...Rg7 nem 36...e4. Rating ainda não medido | 2, 4 e 6 | [PR #72](https://github.com/lucas-kiozy/evolutiveChess/pull/72) |

---

## Backlog por etapa

### Etapa 0 — Base do projeto

- [x] Criar o repositório `lucas-kiozy/evolutiveChess`
- [x] Documentação inicial: README, relatório de status, referências
- [x] Agente de documentação que atualiza este relatório a cada alteração concluída
- [x] Frentes de trabalho (no mínimo 3): motor de xadrez, Luna, rating e Lichess, cada uma numa conversa do projeto
- [x] Pacote Python na raiz (`pyproject.toml`, Python 3.10 ou mais novo; `pip install -e ".[dev]"`) — [PR #5](https://github.com/lucas-kiozy/evolutiveChess/pull/5)
- [x] Testes com `pytest` cobrindo os quatro pacotes — PR #5
- [x] Integração contínua no GitHub Actions: testes em Python 3.10 a 3.13 a cada PR, lint e perft profundo no `main` — PR #5
- [x] Skills do Claude para treinar a Luna, validar regras e relatar a evolução (`.claude/skills/`) — [PR #6](https://github.com/lucas-kiozy/evolutiveChess/pull/6)
- [ ] Tornar o lint (`ruff`) bloqueante: hoje ele roda mas não reprova, porque o código ainda tem avisos (o PR #9 limpa os avisos em `luna/`)

### Etapa 1 — Jogo de xadrez com regras validadas

**Critério de pronto:** um humano consegue jogar uma partida completa, e todas as regras passam em testes automatizados, incluindo contagem de nós por *perft* em posições de referência.

**Concluída em 2026-10-07** com o merge do [PR #2](https://github.com/lucas-kiozy/evolutiveChess/pull/2) (pacote `chess_engine/`, Python puro; interface descrita em `chess_engine/API.md`). No `main`, `pytest chess_engine` passa com 97 testes (7 pulados: os lentos e os que comparam com `python-chess`, que precisa estar instalado).

- [x] Representação do tabuleiro e das peças
- [x] Leitura e escrita de posições em FEN, com validação de FEN inválida (inclusive roque sem rei ou torre)
- [x] Geração de lances de todas as peças
- [x] Roque (curto e longo, com todas as restrições)
- [x] Captura *en passant*
- [x] Promoção de peão
- [x] Filtro de lances legais (não deixar o próprio rei em xeque)
- [x] Detecção de xeque, xeque-mate e afogamento
- [x] Empates: repetição tripla e quíntupla, regras dos 50 e 75 lances, material insuficiente
- [x] `play_game` com contagem de lances e de xeques por cor, usada na aptidão da Luna
- [x] Testes de *perft* em 21 posições de referência
- [x] 300 partidas aleatórias comparadas com `python-chess`, sem divergência (406 testes passando)
- [x] Notação algébrica (SAN): `san()`, `parse_san()`, `push_san()`
- [x] Exportação de partidas em PGN (`to_pgn`, `GameResult.pgn`), lida sem erros pelo `python-chess`
- [x] Contadores de `play_game` contam só a própria partida (correção da revisão de código)
- [x] Jogo no terminal: `python -m chess_engine`

### Etapa 2 — Luna: IA evolutiva com algoritmo genético

**Critério de pronto:** uma Luna joga partidas completas usando parâmetros vindos de um genoma, e uma população de Lunas pode ser criada, cruzada e mutada.

**Concluída em 2026-10-07** com o merge do [PR #1](https://github.com/lucas-kiozy/evolutiveChess/pull/1) (pacote `luna/`). Conferido no `main`: `python -m luna train --backend chess_engine` roda uma geração completa, e os testes de todos os pacotes passam (232 passaram, 7 pulados por serem lentos), com `python-chess` instalado.

- [x] Definir o genoma: 14 pesos de avaliação (`luna/genome.py`)
- [x] Função de avaliação parametrizada pelo genoma (`luna/evaluation.py`)
- [x] Busca de lances: alfa-beta com busca de quiescência (`luna/search.py`)
- [x] Inicialização da população
- [x] Operadores genéticos: seleção por torneio, cruzamento uniforme, mutação gaussiana (`luna/evolution.py`)
- [x] Elitismo (preservar os melhores entre gerações)
- [x] Salvar e carregar gerações com retomada do treino (`luna/storage.py`, pasta `luna/runs/<nome>/`)
- [x] Linha de comando: `python -m luna train` e `python -m luna show`
- [x] Versões nomeadas da Luna: `python -m luna export --name luna-v1` grava `luna/versions/luna-v1.json` (genoma, busca e origem) para ir ao git; `python -m luna versions` lista
- [x] Histórico de evolução por geração (`history.jsonl`)
- [x] Adaptador para o motor próprio (`--backend chess_engine`), testado contra `python-chess`
- [x] `chess_engine` é o backend padrão da Luna, com partidas idênticas nos dois backends — [PR #9](https://github.com/lucas-kiozy/evolutiveChess/pull/9)
- [x] Melhor Luna do treino de 600 partidas exportada como `luna-v1` (arquivo na pasta compartilhada do projeto, `luna-treinos/versoes/luna-v1.json`)
- [x] `luna-v1.json` em `luna/versions/` no repositório, como ponto de comparação — [PR #7](https://github.com/lucas-kiozy/evolutiveChess/pull/7)
- [x] Velocidade: 7 a 8 s por geração de 8 partidas com o `chess_engine` (8 Lunas, profundidade 2, 4 CPUs)
- [x] Corrigido o ruído na escolha do lance, que fazia a Luna jogar quase ao acaso (apontado na revisão de código)
- [x] `luna-v9`: avaliação ampla e resgate na raiz (PR #71)
- [x] `luna-v10`: busca em C, poda por futilidade e parada antecipada corrigida (PR #72)
- [ ] Medir o rating da `luna-v10` contra o Stockfish
- [ ] Busca: testar a extensão de xeque 6 junto com a futilidade e as janelas de aspiração, agora em C (sugestões dos especialistas de 2026-12-30)
- [ ] Rei exposto: a avaliação ainda exagera a vantagem; o terceiro passo sugerido pelos especialistas é uma rede pequena do tipo NNUE
- [ ] Treino e SPSA com a busca em C (hoje usam a do Python)
- [ ] SPSA e Texel com os pesos da avaliação ampla (hoje recusam a `luna-v9`)

### Etapa 3 — Self-play paralelo e seleção de descendentes

**Critério de pronto:** uma geração inteira joga em paralelo, a aptidão é calculada pelo critério definido e a próxima geração é gerada automaticamente, em ciclo.

- [x] Partidas Luna contra Luna em paralelo (`ProcessPoolExecutor` em `luna/evolution.py`, partida em `luna/match.py`)
- [x] Alternância de cores: cada par joga duas partidas com cores trocadas (`schedule()` em `luna/evolution.py`)
- [x] Limite de 200 meios-lances por partida, que termina em empate (`MatchConfig.max_plies`)
- [x] Cálculo de aptidão (`luna/fitness.py`):
  - [x] Régua por partida somada na geração: vitória +5, empate +2, derrota -1
  - [x] Desempates: pontos de captura, depois menos xeques nas vitórias, depois menos lances até o mate
- [x] Laço contínuo: jogar → avaliar → selecionar → reproduzir → repetir
- [x] Primeiro treino longo: 600 partidas (20 Lunas, 15 gerações, profundidade 2, motor próprio), com 78% a 95% de mates por geração. Usou a aptidão antiga, não a régua 5/2/-1
- [x] Análise da evolução, em confrontos de 40 partidas: a `luna-v1` perde para os pesos iniciais (-108 ± 58 Elo), empata com a melhor da geração 1 (-9 ± 55) e vence a da geração 8 (+98 ± 57). **Não houve evolução consistente.** Causa provável: cada Luna joga só 4 partidas por geração, e a ordem antiga favorecia o mate rápido mesmo com mais derrotas (a campeã teve 1 vitória e 2 derrotas), então a seleção ficou quase aleatória
- [x] Reduzir o ruído na seleção: 18 partidas por Luna em cada geração (`--games-per-luna`), a elite carrega os resultados das gerações anteriores (ranking pela média por partida) e cada Luna enfrenta 2 campeãs passadas (`--hall-of-fame`). Custo: cerca de 70 s por geração com 8 Lunas, profundidade 2, 4 CPUs — [PR #10](https://github.com/lucas-kiozy/evolutiveChess/pull/10)
- [x] Segundo treino, com a régua 5/2/-1: 12 gerações e 2.580 partidas (20 Lunas, 18 partidas cada, 2 campeãs passadas), partindo da população do treino de 600. Mates por geração: 86% a 93%
- [x] Análise, em confrontos de 40 partidas: a nova melhor Luna (`g0012-i10`) empata com a `luna-v1` (21/40, +17 ± 55 Elo) e com as melhores das gerações 1 e 6 (21/40 cada), e fica um pouco atrás dos pesos iniciais (17/40, -53 ± 56). **Nenhuma diferença é estatisticamente significativa: a evolução ainda não aparece com clareza**
- [x] Mais 20 gerações do mesmo treino (13 a 32, 4.400 partidas; 7.000 no total), com 81% a 91% de mates por geração
- [x] Análise: a melhor da geração 32 (`g0032-i07`) vence a `luna-v1` (25/40, +89 ± 57 Elo) e a melhor da geração 12 (23/40, +53 ± 56), empata com a da geração 22 (21/40) e segue atrás dos pesos iniciais (17/40, -53 ± 56). **Primeiro sinal de progresso no confronto direto**, mas ainda dentro de cerca de 1,6 erro-padrão
- [x] Terceiro treino, com o código dos PRs #11 e #12: 28 gerações e 6.324 partidas (cerca de 7,5 min por geração), partindo das 20 Lunas da geração 32 com uma delas trocada pelo genoma de referência novo. Melhor ao fim: `g0028-i13`, exportada como `candidata-pr11-g28` (pasta compartilhada, `luna-treinos/versoes/`)
- [x] Desistência nas partidas de treino (`luna/resign.py`): a Luna abandona com -1000 centipeões ou pior por 3 lances seguidos, desde que não haja empate forçado à vista — [PR #16](https://github.com/lucas-kiozy/evolutiveChess/pull/16)
- [x] Vitória por desistência na régua: vale 6, ou seja, os 5 da vitória mais 1 de bônus (decisão do Lucas; configurável em `train --resign-win-points`; registrada no código pelo [PR #19](https://github.com/lucas-kiozy/evolutiveChess/pull/19)). Na ordenação por Bradley–Terry, o bônus conta como 1/6 de vitória a mais — [PR #16](https://github.com/lucas-kiozy/evolutiveChess/pull/16)
- [x] Regra única de empate forçado antes de desistir (`luna/resign.py`), usada no treino, no rating, no Lichess e no tabuleiro. A Luna não desiste se o adversário não tiver material para dar mate, se uma busca de até 8 meios-lances achar empate forçado ou se essa busca passar de 20.000 nós sem conclusão. O bot do Lichess pode importar `board_sees_forced_draw` — [PR #17](https://github.com/lucas-kiozy/evolutiveChess/pull/17)
- [x] Busca de empate forçado mais leve: só o primeiro lance da Luna e a resposta do adversário são examinados por completo. Antes, no meio-jogo a busca sempre estourava o limite de 20.000 nós e a Luna nunca desistia — [PR #18](https://github.com/lucas-kiozy/evolutiveChess/pull/18)
- [x] Quarto treino (`treino-v3`), com o código dos PRs #14 a #19: 10 gerações de 20 Lunas a partir da população final do terceiro treino (cerca de 9 a 10 min por geração). Só cerca de 23% das partidas terminam em mate, porque a desistência encerra antes as partidas perdidas
- [x] Catraca de promoção da `g0005-i19` (geração 5 do quarto treino) contra a `luna-v3`, em profundidade 3: 168 partidas (93 vitórias, 15 empates, 60 derrotas, 59,8%), +69 ± 24 Elo. Promovida a `luna-v4`, que passa a ser também a versão do Tabuleiro da Luna
- [x] `luna-v4` é a Luna oficial no repositório (`luna/versions/luna-v4.json` e `oficial.txt`), com autorização do Lucas — [PR #20](https://github.com/lucas-kiozy/evolutiveChess/pull/20)
- [x] Profundidade de busca por lance da Luna, contando os lances dela (número do lance na FEN), a pedido do Lucas. Partidas oficiais (rating, promoção, Lichess): 2 meios-lances nos lances 1 a 9, 4 nos lances 10 a 16 e 5 do 17 em diante, no lugar da profundidade fixa 3. Treino: 2 nos lances 1 a 10, 3 nos 11 a 29, 4 nos 30 a 45 e 5 do 46 em diante (`train --schedule`); a janela funda antiga vem desligada. `LUNA_DEPTH` e `promote --depth` ainda fixam uma profundidade única — [PR #21](https://github.com/lucas-kiozy/evolutiveChess/pull/21)
- [x] Quinto treino (`treino-v4`), o primeiro com a profundidade por lance 2/3/4/5: 3 gerações (11 a 13) a partir da população final do quarto treino, com a `luna-v4` entre as campeãs passadas. Cada geração de 228 partidas levou de 4 h 19 min a 5 h 26 min em 4 núcleos, contra 8 a 10 min antes da escala nova. Cerca de 80% das partidas terminam por desistência. Melhor ao fim: `g0013-i09`, exportada como `candidata-v4-g13` (pasta compartilhada, `luna-treinos/versoes/`)
- [x] Catraca da `candidata-v4-g13` contra a `luna-v4`, na profundidade oficial 2/4/5: interrompida às 4 h de 02/11 pelo prazo do Lucas, sem decisão do teste sequencial, com 60,5 pontos em 128 partidas (47,3%, -19 ± 27 Elo). Pela regra combinada (promover só com o intervalo todo acima de zero), **não foi promovida**; a `luna-v4` continua oficial. Ritmo: cerca de 6,5 partidas por hora em 4 núcleos
- [x] Limite de 14 s por lance em todos os usos (treino, rating, promoção e Lichess), por decisão do Lucas. A busca aprofunda passo a passo até a profundidade da escala e, quando o tempo acaba, joga o melhor lance calculado até ali. Configurável com `--time-limit` em `train` e `promote` (0 desliga) e com `LUNA_TIME_LIMIT` na jogadora oficial. Efeito colateral: o resultado das partidas passa a depender da velocidade da máquina, e o treino deixa de ser exatamente reproduzível — [PR #22](https://github.com/lucas-kiozy/evolutiveChess/pull/22)
- [x] Quinto treino estendido até a geração 32, já com o limite de 14 s por lance
- [x] Catraca da `g0019-i00` contra a `luna-v4`: interrompida por um reinício do contêiner com 132,5 pontos em 256 partidas (+12 ± 19 Elo); o Lucas mandou encerrar como empate técnico, sem promoção
- [x] Catraca da `g0032-i01` contra a `luna-v4`: o teste sequencial decidiu por H0 (sem ganho) com 119 pontos em 256 partidas (97 vitórias, 44 empates, 115 derrotas), -24 ± 18 Elo. Não promovida; arquivos na pasta compartilhada, `luna-treinos/promocao-g32/`
- [x] Quinto treino estendido até a geração 47 (de 2,5 a 3,4 h por geração, mates em 5% a 10% das partidas). Melhor da geração 47: `g0047-i00`, exportada como `candidata-v4-g47` (pasta compartilhada, `luna-treinos/versoes/`)
- [x] Medição da `candidata-v4-g47`, já na profundidade oficial 2/4/5 com até 14 s por lance: 60 partidas contra o Stockfish 16 (23 vitórias, 14 empates, 23 derrotas, 50%), 1809 ± 46 (IC 90%: 1732 a 1885). Não dá para comparar direto com os 1936 ± 47 da `luna-v4`, medidos em profundidade fixa 3, sem limite de tempo e com código anterior. Sem catraca e sem promoção: a `luna-v4` continua oficial
- [x] Busca mais eficiente: tabela de transposição (chaves Zobrist), killer moves e history heuristic, ligadas por padrão. Nas partidas oficiais, a busca pode ir até 4 meios-lances além da escala quando sobra tempo dentro dos 14 s; o treino continua na escala 2/3/4/5. Com o mesmo genoma (`luna-v4`), a busca nova venceu a anterior por 36,5 a 9,5 em 46 partidas (+234 ± 65 Elo, teste sequencial decidiu H1). Só as heurísticas, sem a profundidade extra, não deram ganho (15,5/32) — [PR #23](https://github.com/lucas-kiozy/evolutiveChess/pull/23)
- [x] Teste sequencial da catraca corrigido: a variância ganha um pseudo-par de cada resultado e o teste exige pelo menos 16 pares, porque antes um único par podia decidir quando quase todos davam empate — [PR #23](https://github.com/lucas-kiozy/evolutiveChess/pull/23)
- [x] Pré-seleção das melhores das gerações 43 a 47 (32 partidas cada); a da geração 45 fez 20,5/32
- [x] Catraca da `g0045-i09` contra a `luna-v4`, com o teste corrigido: 704 partidas (333 vitórias, 89 empates, 282 derrotas, 53,6%), +25 ± 10 Elo, teste sequencial decidiu H1. Promovida a `luna-v5`, a Luna oficial no `main` — [PR #24](https://github.com/lucas-kiozy/evolutiveChess/pull/24)
- [x] Medição da `luna-v5` com a busca nova, nas condições oficiais (até 14 s por lance): 60 partidas contra o Stockfish 16 (29 vitórias, 19 empates, 12 derrotas), **2043 ± 49** (IC 90% de cerca de 1962 a 2124). São +144 ± 68 sobre a `luna-v4` com a busca antiga (1899 ± 47); o ganho mistura a busca nova (+234 ± 65 no confronto direto) e o genoma (+25 ± 10 na catraca). A medição foi interrompida por um reinício com 48 partidas e completada depois, com as 60 combinadas no mesmo cálculo
- [x] Medição da `luna-v5` contra a Leela Chess Zero (lc0 0.31.2 em CPU, rede oficial 394, limitada por nós). Cada nível da Leela foi calibrado em 24 partidas contra o Stockfish 16: 1 nó 2121 ± 64, 16 nós 2324 ± 68, 128 nós 2815 ± 71, 800 nós 2919 ± 72. A Luna jogou 16 partidas por nível (vitórias, empates, derrotas): 10-2-4, 2-2-12, 2-0-14 e 0-0-16. Rating pelas partidas contra a Leela: 2200 ± 77; **juntando com as 60 contra o Stockfish: 2090 ± 43**. A diferença entre as duas medidas (+157 ± 91) fica dentro de 2 erros-padrão. Scripts e dados na pasta compartilhada, `luna-treinos/leela/`
- [x] ~~Entender por que as gerações do quinto treino não superavam a `luna-v4`~~: resolvido na prática, a geração 45 a superou (+25 ± 10 Elo) depois das gerações 13, 19 e 32 terem empatado ou perdido
- [x] Velocidade da Luna medida em 2026-11-27: cerca de 19 mil nós por segundo (16 a 23 mil), em Python puro, com 4 partidas em paralelo, em 40 posições das partidas contra a Leela. Com 14 s fixos ela jogava em 6 a 7 s na mediana, porque uma camada além da escala só começava antes de 3,5 s
- [x] Orçamento de tempo nas partidas oficiais (`luna.search.TimeBudget`), pedido do Lucas: teto normal de 20 s; uma camada só começa se o tempo previsto couber; parada antecipada quando o melhor lance se repete por 3 camadas; extensão até 40 s só com busca instável (melhor lance mudou, avaliação caiu 50 cp ou mais, ou outro lance passou à frente), no máximo 5 lances por partida; lance único jogado na hora; no Lichess os tetos seguem o relógio. O treino continua com 14 s fixos — [PR #25](https://github.com/lucas-kiozy/evolutiveChess/pull/25)
- [x] Validação do orçamento, 128 partidas pareadas com a `luna-v5` dos dois lados: contra a versão de 14 s fixos, 28-11-25 (+16 Elo, IC 95% de -56 a +91); contra a Leela de 16 nós, 11-6-15 (-44, IC de -147 a +53), contra 8-3-21 (-150, IC de -333 a -24) da versão de 14 s nas mesmas aberturas (diferença pareada de +106, IC de -23 a +224). Tempo por lance: mediana de 6,2 s, p90 de 19,8 s, máximo de 39,8 s, 93% dos lances em até 20 s e **nenhuma das 96 partidas com mais de 5 lances acima de 20 s**. Dados em `luna-treinos/orcamento-tempo/` — [PR #25](https://github.com/lucas-kiozy/evolutiveChess/pull/25)
- [x] **Revisão do AG por quatro especialistas e um revisor (2026-11-28)**, aplicada a pedido do Lucas (pareceres e síntese na pasta compartilhada, `revisoes/especialistas-ag-2026-11-28/`). Diagnóstico comum: a seleção quase não enxerga força (confiabilidade do ranking de 0% a 2%) e o progresso fica perto de 0 a 1 Elo por geração. Mudanças, todas no PR da revisão do AG e só para treinos novos (os antigos continuam como rodavam):
  - limite de **nós** por lance no treino (200 mil, de ~10 a ~20 s conforme a máquina), no lugar do relógio: a aptidão deixa de depender da máquina e a mesma semente reproduz a partida (`SearchConfig.node_limit`, `train --node-limit`)
  - **treino congelado** (`frozen`): a configuração salva é lida sem migrações, cada geração grava a configuração e o SHA do código, e os ids levam o nome do treino (`treino-v5-g0001-i00`), sem colisão entre treinos
  - **partidas pareadas** no treino: mesma abertura do livro e mesma semente, cores trocadas
  - faixas de `quiescence_depth` (0 a 12) e `check_extension` (0 a 4) ampliadas, **reflexão** nos limites no lugar do recorte e **taxa de mutação de 5%** nos genes inteiros
  - **sem bônus** da vitória por desistência no ranking (vale 5, como as outras vitórias)
  - **elite sem ruído congelado**: a elite recém-eleita não leva as partidas que a elegeram. Simulação antes (`tools/simular_elite.py`, 200 repetições): resposta igual, e as cópias da elite que seguem no top-2 caem de ~29% para ~12%
  - **catraca pré-registrada** ([docs/CATRACA.md](CATRACA.md)): semente nova por desafio, confirmação com pares novos depois de um H1, Elo corrigido pela parada, desafio retomável (`--out`) e script de pré-seleção no repositório (`tools/catraca.sh`)
  - `tools/confronto_genes.py`: confronto controlado de um gene com clones, no treino e nas condições oficiais (efeito de `check_extension` e sensibilidade à profundidade). Fica para depois da régua de rating, para não disputar CPU
- [x] Treino-v5 com as condições congeladas acima, a partir da `luna-v5`, **com a poda por lance nulo ligada** (decisão do Lucas em 2026-11-29, antes da primeira geração), para os genes de busca evoluírem na mesma busca das partidas oficiais. Configuração recriada no código do PR #28 (`72315c0`), com a mesma população inicial; a anterior, sem lance nulo e nunca rodada, ficou em `luna-treinos/treino-v5-sem-nulo/`. Parado na geração 18 (decisão do Lucas em 2026-11-30) e encerrado (decisão de 2026-12-02). Catraca v5: pré-seleção das gerações 14 a 18 e desafio da `v5-g0018` contra a `luna-v5`: 252 partidas, 93-52-107, −19 ± 19 Elo, LLR −2,98, **H0: não promovida** (Elo corrigido −9). A reavaliação de 2026-12-02 mostrou que a população não melhorou nem nas condições do próprio treino (−0,1 ± 2,4 Elo por geração, confiabilidade média do ranking 0,09): a causa principal é o sinal fraco da seleção, e não a profundidade. A revisão de 2026-11-30 mostrou que, com profundidade fixa, o lance nulo só poda 16% dos nós e não mudou o lance em 30 posições, e que o `treino_v5.py` que liga o lance nulo está fora do repositório
- [ ] Confronto controlado de `check_extension` (1 contra 2 contra 3, fundos `luna-v5` e `g0047-i00`, ~343 pares cada, ~16 a 20 h), depois da régua de rating
- [x] Régua de rating contra a Leela de 4 e 16 nós (`python -m rating.regua`, decisão do Lucas em 2026-11-27): calibração de 100 partidas por nível contra o Stockfish, e a Luna em pares de cores trocadas contra cada nível, com Bradley–Terry conjunto. Primeira medição: Leela de 4 nós 2233 ± 32, de 16 nós 2355 ± 31 e **luna-v5 2308 ± 36** (96 partidas por nível: 52-7-37 e 37-15-44). O Lucas ficou com ±35 em vez de estender a calibração para chegar a ±25 — [PR #27](https://github.com/lucas-kiozy/evolutiveChess/pull/27)
- [x] Busca: poda por lance nulo (Beal 1990; Donninger 1993), com R = 2 (3 a partir de 6 meios-lances restantes), fora de xeque, sem dois lances nulos seguidos e só com peças além de peões. Testada sozinha, com a `luna-v5` e o orçamento de tempo dos dois lados: 32-14-18 em 64 partidas pareadas, **+77 Elo (IC 95%: +11 a +149)**. Ligada nas partidas oficiais e, desde 2026-11-29, no `treino-v5`. Ressalva da revisão de 2026-11-30: o resultado não sobrevive à correção para 3 testes (Holm p = 0,11) e ainda não passou pela catraca — [PR #27](https://github.com/lucas-kiozy/evolutiveChess/pull/27)
- [x] Busca: redução de lances tardios (LMR), testada sozinha: a partir de 3 meios-lances restantes, os lances quietos depois dos 4 primeiros buscam um nível a menos, com nova busca completa se passarem de alfa. Por cima do lance nulo, 19-18-27 em 64 partidas pareadas, **−44 Elo (IC 95%: −116 a +25)**. Fica desligada (`SearchConfig.lmr`); dados em `luna-treinos/lmr/`
- [x] Busca: janelas de aspiração, testadas sozinhas: janela de ±50 cp em volta da nota anterior a partir de 4 meios-lances, com nova busca de janela cheia quando a nota cai fora. Por cima do lance nulo, 23-18-23 em 64 partidas pareadas, **0 Elo (IC 95%: −43 a +43)**. Gasta cerca de 10% menos nós, mas não ganhou força; fica desligada (`SearchConfig.aspiration`); dados em `luna-treinos/aspiracao/`
- [x] Ajuste supervisionado dos pesos pelo método de Texel (`python -m luna.texel`), complementando o algoritmo genético: posições quietas de partidas salvas, alvo pelo resultado ou pela nota do Stockfish (`--stockfish`), busca local de Texel nos 17 pesos da avaliação; os genes de busca ficam com o AG. A candidata só vira oficial pela catraca — PR da revisão do AG
- [x] **Revisão de todo o código por quatro especialistas (2026-11-30)**: ciência da computação, estatística, física e bioinformática (pareceres e consolidado na pasta compartilhada, `revisoes/especialistas-codigo-2026-11-30/`). O motor está correto (366 testes e os 6 perfts profundos passam) e o treino é reprodutível (partidas do `treino-v5` refeitas saíram idênticas). Problemas, em ordem de consenso:
  1. o treino não joga como a Luna oficial: profundidade fixa de 2 a 5 e limite de nós que nunca atua (máximo medido de 49 mil a 103 mil contra 200 mil), enquanto as oficiais chegam a ~6,2 camadas; os genes de busca são selecionados na profundidade errada
  2. o `treino-v5` está definido fora do repositório (`luna-treinos/treino_v5.py`); `TRAINING_SEARCH` e `tools/confronto_genes.py` não têm lance nulo, o `PROTOCOL` da catraca não registra busca nem SHA, e `code_version` ignora `chess_engine/`
  3. a régua usa só 8 das 40 aberturas, e cerca de 60% das partidas se repetem; o ±36 está subestimado (≈ ±46 por bootstrap)
  4. o rating publicado não é da jogadora atual (de antes do lance nulo), e as escalas da Leela e do Stockfish não fecham entre si
  5. "Texel nos pesos, AG na busca" não existe no código: o AG ainda muta os 21 genes
  6. a seleção continua quase cega (confiabilidade do ranking de 0 a 0,21) e sem âncora fixa por geração
- [ ] Medir em confronto controlado se os genes de busca mudam de efeito entre profundidade 4 e 6 e, se mudarem, abrir um `treino-v6` alinhado às condições oficiais (recomendação da revisão de 2026-11-30; decisão do Lucas)
- [~] Registro (PR de registro de 2026-12-02): `code_version` inclui `chess_engine/`, e o treino grava os hashes de árvore de `luna/` e `chess_engine/` e recusa retomar um treino congelado se eles mudarem (commits só de documentação não bloqueiam); comentários do lance nulo e do limite de nós corrigidos. Falta, nos PRs seguintes: `treino_v5.py` no repositório, `TRAINING_SEARCH`, confronto de genes e `PROTOCOL` da catraca com busca e hashes
- [~] Catraca em duas etapas (protocolo `2026-12-02`, `docs/CATRACA.md`): etapa rápida SPRT [0, +15] com confirmação na busca do treino ou a ~3 s por lance, etapa oficial SPRT [−10, +15] com pares novos; livro Caro-Kann; adjudicação por material no meio-lance 200; busca por jogador (`--busca`, `--busca-candidata`) e `--elo0`; registro das buscas, do livro e dos hashes do código em cada resultado; fim da pré-seleção de 16 pares; `python -m luna catraca` e `tools/catraca.sh` novos. Medição do efeito das mutações em `tools/efeitos_mutacao.py` (ANOVA mutante × par, critérios pré-registrados). O confronto de genes passou a usar a busca do treino-v5, com lance nulo (PR da catraca de 2026-12-02)
- [x] Lance nulo por não inferioridade, SPRT [−15, +5] sem confirmação, nas condições oficiais: H1 em 152 partidas, lance nulo **+53 ± 20 Elo** (+47 corrigido); fica ligado (2026-12-04)
- [x] Medição do efeito das mutações (24 mutantes × 150 pares, busca do treino): μ = −3,7 Elo, σ_M = 7,2 Elo (IC 90% de 3,7 a 24), P(> +15) = 0,5%; pelos critérios pré-registrados, a fase 2 é o **SPSA** (2026-12-04)
- [x] SPSA nos 19 pesos contínuos (`luna/spsa.py`, `python -m luna spsa`, pré-registro em [docs/SPSA.md](SPSA.md)): 1.000 atualizações de 8 pares; controle aos 4.000 pares +17,4 ± 8,6 Elo (passou). A candidata virou a **`luna-v6`**: catraca em duas etapas contra a `luna-v5`, etapa rápida H1 +21 ± 8 (confirmação H1 +17 ± 7; juntas, cerca de +16 a +19 Elo no ritmo do treino) e etapa oficial H1 em 196 partidas (96-33-67), que confirma a direção mas não o tamanho: o teste parou em 98 pares e o intervalo de 95% vai de cerca de +2 a +90 Elo (o +52 ± 21 publicado antes estava inflado pela parada). Rating da `luna-v6` em 2026-12-09: **2150** contra o Stockfish 16 (60 partidas, 33-12-15; o cálculo padrão dá ±55, mas o erro realista fica entre ±60 e ±80; a `luna-v5` tinha 2043 ± 49, mas com 14 s fixos e sem lance nulo) e 2425 ± 49 na régua da Leela (83 partidas, contra 2345 ± 49 da `luna-v5` na mesma régua). O tabuleiro já joga com a `luna-v6`
- [ ] Testar os pesos do Texel em partidas e, se passarem, tirar esses pesos da mutação do AG (revisão de 2026-11-30)
- [x] Tabuleiro HTML/JS no repositório (`tabuleiro/tabuleiro.html`), jogando com a `luna-v6` e mostrando as partidas dela contra o Stockfish (2026-12-10)
- [ ] CMA-ES nos pesos da avaliação, para comparar com o Texel (recomendação da revisão de 2026-11-28, depois do Texel)
- [x] Abertura: a `luna-v6` tirava a dama cedo (...Qa5 nos 6 primeiros lances em 31 de 70 partidas de pretas contra o Stockfish, por exemplo 1.e4 c6 2.d4 Qa5+ 3.Bd2 Qb6). Revisão dos 4 especialistas em 2026-12-14 (`revisoes/especialistas-abertura-2026-12-14/`): sem bônus para quem tem a vez de jogar, o escore oscila de 20 a 30 cp entre profundidades pares e ímpares, e a extensão de xeque dá um meio-lance a mais só à linha do xeque. Mais treino não corrige (o treino e a catraca começam depois do livro Caro-Kann). Correção: gene fixo `turn_bonus` (bônus de vez de jogar, fora do SPSA) de 15 cp na **`luna-v6.1`**, que virou a oficial. Calibração: o lance de dama cedo some das 16 posições de abertura testadas nas profundidades 4 a 6 (a v6 o escolhia em 10 de 48). Confronto `luna-v6.1` × `luna-v6` a partir do começo da partida, busca do treino, 300 pares: −4 Elo (IC 95% de −29 a +21). Adotada sem catraca por decisão do Lucas (a catraca exige ganho de +15 Elo). A restrição rígida da dama até o 5º lance também foi testada (+4 Elo, IC de −20 a +28), mas não foi adotada porque bloqueia lances bons de dama. Tabuleiro atualizado para a `luna-v6.1` (PR #43). **Revertido em 2026-12-15:** na etapa oficial (64 pares, parada por decisão do Lucas) a `luna-v6.1` fez 42-35-51 contra a `luna-v6`, −24 Elo (IC 95% de −69 a +19, `luna-treinos/validacao-v61-oficial/`); a oficial e o tabuleiro voltaram para a `luna-v6`, e a próxima candidata aplica o bônus só nos primeiros lances **Resolvido em 2026-12-16 com a `luna-v6.2`:** bônus de 15 cp só até o lance 10 (gene fixo `turn_bonus_until`). Ritmo do treino, do começo da partida, 300 pares: +9 Elo (IC 95% de −15 a +34); etapa oficial, 64 pares: 46-33-49, −8 Elo (IC 95% de −54 a +37, `luna-treinos/validacao-v62-oficial/`). Adotada como oficial sem catraca por decisão do Lucas; tabuleiro atualizado (PR #45).
- [x] Teste de transferência fora da Caro-Kann (decisão C da revisão de 2026-12-10): `luna-v6` contra `luna-v5` com o livro `misto` (40 aberturas variadas), busca do treino, 400 pares fixos: 367 vitórias, 82 empates e 351 derrotas, **+7 ± 10 Elo** (IC 95% de −13 a +27). Na Caro-Kann o ganho foi de cerca de +16 a +19; a diferença (−10 ± 12) não é significativa. Não há sinal de que a `luna-v6` piorou fora da Caro-Kann, mas também não dá para afirmar que ela ganhou lá (`luna-treinos/transferencia-misto/`)
- [x] Acelerar o Python da Luna (decisão D da revisão de 2026-12-10). Feito: o código roda no **PyPy** sem mudanças (suíte inteira passa; job `pypy3.10` no CI) e a avaliação ganhou um caminho rápido para o motor próprio, idêntico bit a bit ao genérico. Na busca do treino, 40 posições da `luna-v6`: CPython ~16 mil nós/s, PyPy ~70 mil (4,4x), com lance, escore e nós idênticos (`tools/bench_busca.py`). Em partidas: 32 pares da catraca (64 partidas, 7.203 lances) em 214 s no PyPy contra 894 s no CPython (4,2x), com as partidas idênticas lance a lance. Decidido pelo Lucas em 2026-12-10: o PyPy vale também para as partidas com relógio (etapa oficial da catraca, rating, Lichess), o que deixa a Luna mais forte nelas por pensar mais fundo no mesmo tempo. Rating da `luna-v6` medido de novo no PyPy em 2026-12-10/11, mesmo protocolo: **2237** contra o Stockfish 16 (60 partidas, 31-13-16; cálculo padrão ±49, erro realista ±60 a ±80), contra 2150 no CPython (+87 ± 74, não significativo sozinho), e 2441 ± 49 na régua da Leela, contra 2425 ± 49 (83 partidas). O ganho é pequeno porque a busca oficial tem teto de profundidade (escala + 4): no PyPy a Luna chega ao teto mais cedo (partidas de 404 s em média, contra 525 s). Dados em `luna-treinos/rating-luna-v6-pypy/`
- [x] **SPSA-2** nos 19 pesos a partir da `luna-v6.2` (decisão do Lucas em 2026-12-16), protocolo `spsa-2026-12-05` com aberturas sorteadas entre lances bons, no PyPy, código 6ab6aca: 1.000 atualizações de 8 pares (8.000 pares, cerca de 22 h). Controle aos 4.000 pares: 516/1000 contra a `luna-v6.2`, +11 ± 10 Elo, acima do corte de +7,5. Catraca em duas etapas (protocolo `2026-12-10`), etapa rápida na busca do treino: 609-157-634 em 1.400 partidas, **−6 ± 8 Elo** (corrigido −1), LLR −3,01, **H0: não promovida**; a etapa oficial não rodou. A oficial continua a `luna-v6.2`. Confirma a revisão de 2026-12-10 (+5 a +13 Elo esperados para um segundo SPSA, abaixo dos +15 da catraca): pela regra 9 de [docs/SPSA.md](SPSA.md), o ajuste fino dos 19 pesos fica encerrado como "sem gradiente útil no ritmo do treino" (`luna-treinos/spsa2/`)
- [x] Candidatas `luna-v6.3` da investigação da dama e do rei (genes fixos `castle_rights` e `king_center`, código edb0176, fora do `main`), 300 pares cada contra a `luna-v6.2` no ritmo do treino: `luna-v6.3-rei` 246-72-282, −21 Elo (IC 95% −44 a +2); `luna-v6.3-dama` 271-52-277, −3,5 (IC −9 a +2); `luna-v6.3` 244-72-284, −23 (IC −46 a −1). Nenhuma adotada (`luna-treinos/dama-rei/`)
- [x] **Busca oficial sem o teto "escala + 4"** (opção 1 da revisão de 2026-12-17, `revisoes/especialistas-forca-2026-12-17/`, aprovada pelo Lucas). Bancada com 150 posições das partidas oficiais da `luna-v6.2`: metade dos lances parava no teto (80% na abertura, 10% no meio-jogo e 60% no final), com mediana de 3 s dos 20 s. Confronto da mesma `luna-v6.2` sem teto (`extra_depth` 40) contra a busca com teto, nas condições oficiais (PyPy, 20 s por lance, livro Caro-Kann, pares novos), SPRT [0, +25]: 45-31-20 em 96 partidas, **+93 ± 27 Elo** (corrigido +84), **H1**. `OFFICIAL_EXTRA_DEPTH` passa de 4 para 40 (rating, Lichess e etapa oficial da catraca). O tabuleiro HTML também perde o teto em 2026-12-18 (decisão do Lucas: ele acompanha a oficial) (`luna-treinos/teto-busca/`)
- [x] **LMR + PVS + tabelas mantidas e quiescência com SEE na busca oficial** (opções 2 e 3 da revisão de 2026-12-17). Mesma `luna-v6.2` dos dois lados, 3 s por lance, sem teto, SPRT [0, +10]: LMR + PVS + tabela de transposição e history mantidas entre os lances da partida, 291-131-210 em 632 partidas, **+45 ± 12 Elo** (corrigido +41), H1 (`luna-treinos/busca-lmr-pvs/`); por cima disso, a quiescência gerando só capturas, com SEE (troca estática) e poda delta de 200 cp, 522-292-430 em 1.244 partidas, **+26 ± 8 Elo** (corrigido +23), H1 (`luna-treinos/busca-qs-see/`). Bancada na profundidade 5 (40 posições): o pacote usa 0,39x os nós e escolhe o mesmo lance em 35. O SEE confere com força bruta em 53.223 casos. Etapa oficial da catraca do pacote, 20 s por lance, SPRT [−10, +15]: 43-18-19 em 80 partidas, **+108 ± 32 Elo** (corrigido +100), LLR 3,07, **H1** (`luna-treinos/catraca-busca/`). `OFFICIAL_SEARCH_FLAGS` em `luna/promotion.py` liga as quatro opções na busca oficial (rating, Lichess, catraca) e o tabuleiro reproduz a busca nova, idêntico ao Python em lance, escore e número de nós nas 40 posições. A Luna com a busca nova virou a **`luna-v7`** (nome escolhido pelo Lucas), oficial desde 2026-12-19
- [ ] Avaliar o custo do treino com a escala 2/3/4/5 (cerca de 30 vezes mais lento por geração) e decidir se mantém, encurta a escala ou usa mais núcleos
- [ ] Entender por que os pesos iniciais continuam à frente e definir os próximos ajustes do treino
- [x] Catraca de promoção (`python -m luna promote`): a candidata só vira a Luna oficial se vencer um match pareado de 40 aberturas, decidido por teste sequencial de Wald (H0 0 Elo, H1 +30 Elo) — [PR #11](https://github.com/lucas-kiozy/evolutiveChess/pull/11)
- [x] Luna oficial indicada em `luna/versions/oficial.txt`: a `luna-v2` (`g0032-i07`) — [PR #11](https://github.com/lucas-kiozy/evolutiveChess/pull/11)
- [x] Genes novos de busca e de final: avanço do peão passado, rei na borda, proximidade dos reis, rei em coluna aberta, profundidade da quiescência, contempt e extensão de xeque (21 genes no total); o genoma de referência novo venceu o antigo por +97 ± 31 Elo — [PR #11](https://github.com/lucas-kiozy/evolutiveChess/pull/11)
- [x] Ordenação das Lunas por Bradley–Terry, com encolhimento para a média; quando as duas Lunas na fronteira da elite ficam dentro do erro, jogam 8 partidas extras pareadas — [PR #11](https://github.com/lucas-kiozy/evolutiveChess/pull/11)
- [x] Profundidade no treino: 3 do lance 5 ao 12 e 2 no resto, o que deixa o treino cerca de 2,8 vezes mais lento — [PR #11](https://github.com/lucas-kiozy/evolutiveChess/pull/11)
- [x] Janela de profundidade 3 do treino reduzida para os lances 8 a 12, escolha do Lucas. Custo medido em 24 partidas com 4 CPUs: 4,8 s por partida só em profundidade 2, 11,2 s com a janela 8 a 12 (2,3 vezes) e 13,5 s com a janela 5 a 12 (2,8 vezes); uma geração de 20 Lunas leva cerca de 9 min — [PR #12](https://github.com/lucas-kiozy/evolutiveChess/pull/12)
- [x] Comparador de velocidade entre os backends (`tools/bench_backends.py`): o motor próprio ficou cerca de 1,8 vez mais rápido que o `python-chess` — [PR #8](https://github.com/lucas-kiozy/evolutiveChess/pull/8)
- [x] Registro das partidas de cada geração em PGN (`generations/gen_NNNN.pgn`, com ids das Lunas, resultado, término e xeques de cada lado)

### Etapa 4 — Medição de rating (meta ~1600)

**Critério de pronto:** o rating estimado da melhor Luna é calculado de forma reprodutível, com intervalo de confiança, contra adversários de força conhecida.

No `main` desde 2026-10-07 pelo [PR #4](https://github.com/lucas-kiozy/evolutiveChess/pull/4) (pacote `rating/`, guia em `rating/GUIA.md`). Precisa do Stockfish instalado na máquina.

- [x] Adversário de referência: Stockfish com `UCI_Elo` calibrado (piso de 1320, o mínimo do Stockfish)
- [x] Séries de partidas em paralelo contra esse adversário
- [x] Estimativa do rating por máxima verossimilhança no modelo de Elo, com intervalo de confiança de 90%
- [x] Régua com as 40 aberturas do livro (uma vez cada), livro escolhido por `--livro` (padrão `caro-kann`), erro agrupado por abertura no relatório e na parada (a medição antiga da `luna-v5` passa de ±36 para ±45 agrupado), e recusa de misturar livros na mesma medição (PR de registro de 2026-12-02). Medições com o livro Caro-Kann: `luna-v5` 2345 ± 49 (2026-12-02) e `luna-v6` 2425 ± 49 (2026-12-09). Item original: corrigir a régua para usar as 40 aberturas, remedir a `luna-v5` com lance nulo e publicar um único rating com o erro corrigido (revisão de 2026-11-30: a régua atual repete cerca de 60% das partidas, o erro real fica entre ±45 e ±68, e 2308 na Leela contra 2043 no Stockfish é uma diferença de ≈4σ)
- [x] Critério "pronta para o Lichess": limite inferior do IC 90% maior ou igual a 1600
- [x] Interface comum de jogador: `choose_move(fen, lances_uci) -> uci`
- [x] Primeira medição, da `luna-v1`: 60 partidas contra Stockfish 16 com Elo limitado (12 vitórias, 18 empates, 30 derrotas, 35% dos pontos). Estimativa de 1216 ± 47 (IC 90%: 1139 a 1293) na escala CCRL/UCI_Elo. Como o intervalo inteiro fica abaixo de 1320, o piso do Stockfish, a conclusão firme é "abaixo de ~1320". Essa escala não é a do Lichess
- [x] Segunda medição, da melhor Luna do treino com a régua nova (`g0012-i10`): 60 partidas contra Stockfish 16 (20 vitórias, 13 empates, 27 derrotas, 44% dos pontos). Estimativa de 1324 ± 45 (IC 90%: 1250 a 1399), cerca de 108 pontos acima da `luna-v1`. A diferença é de cerca de 1,7 erro-padrão: indício de melhora, não prova, e o rating fica em torno do piso de ~1320
- [x] Terceira medição, da melhor Luna da geração 32: 60 partidas contra Stockfish 16 (20 vitórias, 16 empates, 24 derrotas, 47% dos pontos). Estimativa de 1300 ± 45 (IC 90%: 1226 a 1373), igual, dentro da margem, aos 1324 ± 45 da geração 12. Na última partida da medição, a Luna jogou de pretas e deu mate no Stockfish 1320 em 20 lances (PGN na pasta compartilhada do projeto, `luna-treinos/ultima-partida-stockfish.pgn`). As partidas e o progresso podem ser vistos no [Tabuleiro da Luna](https://claude.ai/artifact/REjZhW7Y2i7Zne4w5rvb6P)
- [x] Medição da `luna-v2` em profundidade 3 (jogadora oficial): 1663 ± 48 (IC 90%: 1584 a 1742), contra +319 ± 54 Elo da mesma Luna em profundidade 2. O salto vem da busca mais funda, não de mais treino
- [x] Medição da `candidata-pr11-g28` em profundidade 3: 60 partidas contra Stockfish 16 de 1320 a 1900 (17 vitórias, 12 empates, 31 derrotas, 38% dos pontos). Estimativa de 1633 ± 49 (IC 90%: 1552 a 1713), igual à `luna-v2` dentro da margem
- [x] Catraca de promoção da `candidata-pr11-g28` contra a `luna-v2`, em profundidade 3: 52 partidas (34 vitórias, 9 empates, 9 derrotas, 74%), +182 ± 51 Elo. O teste sequencial parou cedo, com evidência suficiente. A candidata foi promovida a `luna-v3`
- [x] `luna-v3` é a Luna oficial no repositório (`luna/versions/luna-v3.json` e `oficial.txt`) — [PR #13](https://github.com/lucas-kiozy/evolutiveChess/pull/13)
- [x] `python -m luna promote --candidate` com arquivo fora de `luna/versions/` agora salva a versão promovida (antes quebrava ao gravar a nova oficial) — [PR #13](https://github.com/lucas-kiozy/evolutiveChess/pull/13)
- [x] Medições do quarto treino em profundidade 3, 60 partidas cada contra o Stockfish 16: a melhor da geração 5 (`g0005-i19`, hoje `luna-v4`) mede 1936 ± 47 (IC 90%: 1859 a 2013; 22 vitórias, 15 empates, 23 derrotas) e a da geração 10 mede 1759 ± 47 (IC 90%: 1682 a 1837). A geração 10 ficou cerca de 180 pontos abaixo da 5: a melhor da última geração nem sempre é a mais forte
- [x] **Critério do Lichess cumprido:** o limite inferior do IC 90% da `luna-v4` (1859) passa de 1600. Ressalva: o código da jogadora mudou entre a medição da `luna-v3` (1633) e esta (PRs #14 a #19), então parte da subida pode vir do código e não do treino; a `luna-v3` não foi medida de novo com o código atual
- [x] Teste contra o Stockfish 16 no máximo do `UCI_Elo` (3190), 20 partidas: 0 vitórias, 3 empates por repetição tripla e 17 derrotas. Os empates vêm de o Stockfish limitado não evitar repetições; o resultado não indica força perto de 3190 nem vira rating confiável
- [x] Medição da `luna-v4` nas condições oficiais atuais (2/4/5, até 14 s por lance, busca anterior ao PR #23): 60 partidas contra o Stockfish 16 (22 vitórias, 16 empates, 22 derrotas), 1899 ± 47 (IC 90%: 1823 a 1976). Contra os 1809 ± 46 da `candidata-v4-g47` no mesmo protocolo, a `luna-v4` fica +90 ± 66 à frente: indício, não prova
- [ ] Medir a `luna-v3` com o código atual, para separar o efeito do código do efeito do treino
- [ ] Medir a melhor Luna de cada novo treino
- [x] Jogadora única para rating e Lichess: `luna.player:official_factory`, com a Luna oficial em profundidade 3 e histórico da partida, para enxergar repetições — [PR #11](https://github.com/lucas-kiozy/evolutiveChess/pull/11)

### Etapa 5 — Luna jogando no Lichess

**Critério de pronto:** a Luna joga partidas no Lichess por uma conta BOT, uma partida por vez, e continua evoluindo com os resultados.

No `main` desde 2026-10-07 pelo [PR #4](https://github.com/lucas-kiozy/evolutiveChess/pull/4) (pacote `lichess_bot/`, guia em `lichess_bot/GUIA.md`).

- [x] Integração com a Bot API oficial do Lichess
- [x] Uma partida por vez, em sequência
- [x] Cada partida gravada em `lichess_bot/runs/`, com gancho `on_game_finished` para o aprendizado
- [ ] **Lucas:** criar a conta BOT e o token de API (o token fica fora do repositório). Desde 2026-11-30, a Luna só entra no Lichess quando houver um caminho claro para o seu aperfeiçoamento: treino nas mesmas condições das partidas oficiais e uma medida de força confiável para mostrar se cada nova versão melhorou
- [x] Ligar a Luna real ao bot: `python -m lichess_bot play --player luna.player:official_factory` usa a Luna oficial — [PR #11](https://github.com/lucas-kiozy/evolutiveChess/pull/11)
- [ ] Definir como a Luna aprende com as partidas do Lichess (ver "Decisões em aberto", item 5)
- [ ] Acompanhar o rating da Luna no Lichess ao longo do tempo
- [~] Desistência da Luna (`rating/resign.py`): abandona com avaliação de -1000 centipeões ou pior, ou mate contra, por 3 lances seguidos (o mesmo padrão do lichess-bot). No rating é opcional, com `--resign` — [PR #14](https://github.com/lucas-kiozy/evolutiveChess/pull/14)
- [~] Ritmo de lances no Lichess (`lichess_bot/pacing.py`): lances 1 a 6 em 20 s, 7 a 40 em 1 a 16 s, do 41 em diante em 16 a 90 s, sempre limitado pelo relógio. Treino e rating continuam sem espera — [PR #14](https://github.com/lucas-kiozy/evolutiveChess/pull/14)
- [~] O bot só aceita partidas rápidas ou clássicas, com base + 60 × incremento de pelo menos 1.500 s, e o desafio automático passa a ser 30+20 — [PR #14](https://github.com/lucas-kiozy/evolutiveChess/pull/14)
- [~] Vitória por desistência do adversário registrada na partida, valendo 1 ponto no rating — [PR #14](https://github.com/lucas-kiozy/evolutiveChess/pull/14)
- [x] Luna do Lichess (`luna.player:lichess_factory`): abre 1.e4 de brancas e 1...c6 de pretas a partir da posição inicial e sorteia entre lances que diferem até 5 centipeões; a jogadora do rating (`official_factory`) continua sem sorteio — [PR #25](https://github.com/lucas-kiozy/evolutiveChess/pull/25)
- [x] Desafio automático do bot em 15+5 (antes 5+3), para caber o teto de 20 s por lance; a jogadora recebe o relógio (`set_clock`) e encolhe os tetos quando ele aperta — [PR #25](https://github.com/lucas-kiozy/evolutiveChess/pull/25)
- [x] A jogadora da Luna expõe `last_score`, a avaliação do último lance escolhido, sem o ruído de treino; é o que a desistência do PR #14 usa — [PR #15](https://github.com/lucas-kiozy/evolutiveChess/pull/15)

---

## Decisões tomadas

| Data | Decisão | Por |
|------|---------|-----|
| 2026-10-07 | O primeiro commit (documentação) foi direto no `main`; o resto segue por PR | Lucas |
| 2026-10-07 | Aptidão em partidas sem mate: empate pontua pelo material capturado (peão +0,1, cavalo +0,3, bispo +0,4, torre +0,6, dama +2); cada derrota recebe -5 | Lucas |
| 2026-10-07 | Na derrota, a Luna mantém os pontos do material capturado: derrota = -5 + material | Lucas |
| 2026-10-07 | Régua de aptidão por partida, somada na geração: vitória +5, empate +2, derrota -1 (substitui o -5). Vitória vale sempre mais que empate. Entre vitórias, melhor é a com menos xeques ("ser mais objetivo no ataque"); desempates na ordem: pontos de captura, menos xeques nas vitórias, menos lances até o mate | Lucas |
| 2026-10-07 | Pontos de captura ficam só como desempate na régua 5/2/-1 (somados, um empate com muitas capturas passaria de uma vitória) | Lucas, ao mergear o PR #1 |
| 2026-10-07 | Motor de regras próprio (`chess_engine`); `python-chess` fica só como referência nos testes e como backend alternativo | Lucas, ao mergear o PR #2 |
| 2026-10-07 | Atualizações da documentação vão direto no `main`, sem PR | Lucas |
| 2026-10-07 | Próximo treino: 18 partidas por Luna por geração, pontuação acumulada da elite, partidas contra campeãs passadas, mais 12 gerações e novo teste de rating | Lucas |
| 2026-10-07 | "Rating 1600" = partidas contra Stockfish com Elo limitado; a Luna está pronta para o Lichess quando o limite inferior do intervalo de confiança de 90% chegar a 1600 | Lucas, ao mergear o PR #4 |
| 2026-10-08 | Vitória por desistência do adversário vale 6 na régua: os 5 da vitória mais 1 de bônus, que só se ganha em vitórias. Quem desiste leva a derrota normal (-1) | Lucas |
| 2026-10-31 | Profundidade de busca varia com o lance da Luna: nas partidas oficiais, 2 meios-lances nos lances 1 a 9, 4 nos 10 a 16 e 5 do 17 em diante; no treino, 2/3/4/5 nos lances 1 a 10, 11 a 29, 30 a 45 e 46 em diante | Lucas (aplicado no PR #21) |
| 2026-11-02 | Limite de 14 s por lance em todos os usos (treino, rating, promoção e Lichess) | Lucas (aplicado no PR #22) |
| 2026-11-27 | Partidas oficiais com orçamento de tempo: numa partida de 35 lances, pelo menos 30 em até 20 s e no máximo 5 acima disso. O treino segue com 14 s | Lucas (PR #25) |
| 2026-11-27 | O treino das gerações continua Luna contra Luna; o rating passa a ser medido contra a Leela de 4 e 16 nós (sem a de 1 nó), com a de 128 nós só como marco | Lucas |
| 2026-11-29 | Treino-v5 com a poda por lance nulo ligada, antes da primeira geração | Lucas |
| 2026-11-27 | Próximos ganhos de força: poda por lance nulo, LMR e janelas de aspiração, cada uma testada sozinha; a tabela de transposição fica como está | Lucas |
| 2026-11-27 | Ajuste dos pesos pelo método de Texel com as notas do Stockfish | Lucas |
| 2026-11-27 | No Lichess, a Luna abre 1.e4 de brancas e 1...c6 de pretas e depois sorteia entre lances quase iguais (até 5 cp); o rating continua sem sorteio | Lucas (PR #25) |
| 2026-11-27 | Desafio automático do Lichess em 15+5 | Lucas (PR #25) |
| 2026-11-28 | Régua da Leela com 100 partidas de calibração por nível (erro de cerca de ±35 no rating), sem estender para ±25 | Lucas |
| 2026-11-30 | A Luna passa a jogar no Lichess quando houver um caminho claro para o seu aperfeiçoamento (treino nas condições oficiais e medida de força confiável), no lugar do critério de rating ~1600 | Lucas |
| 2026-11-30 | Parar o `treino-v5` quando a geração 18 fechar | Lucas |
| 2026-12-02 | Encerrar o `treino-v5`; medir o efeito típico das mutações antes de escolher entre SPSA e um `treino-v6`; acelerar a busca em paralelo | Lucas |
| 2026-12-02 | Catraca em duas etapas: SPRT [0, +15] com confirmação no ritmo do treino (a ~3 s por lance para genes de busca) e SPRT [−10, +15] no ritmo oficial; adjudicação por material no meio-lance 200; lance nulo confirmado por não inferioridade, SPRT [−15, +5] | Lucas |
| 2026-12-02 | Rating oficial na escala do Stockfish; os resultados dos treinos também são medidos na régua da Leela | Lucas |
| 2026-12-02 | Livro dos testes de comparação (régua, triagem, catraca e treino) só com 1.e4 c6: 40 linhas da Caro-Kann, para a Luna ficar especialista em 1.e4 e na Caro-Kann | Lucas |
| 2026-12-10 | Recomendações A a G da revisão de 2026-12-10: relatar o ganho da `luna-v6` como +16 a +19 no treino com a direção confirmada no oficial; rating 2150 com erro de ±60 a ±80; medir a `luna-v6` fora da Caro-Kann (livro misto); acelerar a busca antes de qualquer segundo SPSA; arquivar o algoritmo genético sem apagar o código; fixar `quiescence_depth` 8 e `check_extension` 2; sortear as aberturas dos testes só entre lances bons | Lucas |
| 2026-12-02 | `check_bonus` continua com o AG/SPSA quando os pesos do Texel forem travados; tabuleiro entra no repositório | Lucas |
| 2026-11-28 | Aplicar as recomendações da revisão do AG: treino-v5 congelado (nós, pareamento, faixas maiores), Texel nos pesos e CMA-ES depois, AG nos genes de busca, catraca pré-registrada com confirmação, sem bônus da desistência no ranking, elite sem ruído congelado (testada antes por simulação), confronto controlado de `check_extension` e sensibilidade à profundidade antes de treinar nas condições oficiais | Lucas |
| 2026-12-14 | Corrigir a dama cedo com o bônus de vez de jogar como `luna-v6.1` (não com mais treino nem com a restrição rígida) e adotá-la como oficial pela não-inferioridade em 300 pares, sem catraca | Lucas |
| 2026-12-15 | Etapa oficial da `luna-v6.1` fixada em 64 pares; com −24 Elo (IC −69 a +19), voltar a oficial para a `luna-v6` e testar o bônus de vez de jogar só na abertura | Lucas |
| 2026-12-16 | Adotar a `luna-v6.2` (bônus só até o lance 10) como oficial, sem catraca, após +9 Elo no treino e −8 Elo no oficial (ambos inconclusivos) | Lucas |
| 2026-12-16 | Gerar a próxima candidata com um segundo SPSA a partir da `luna-v6.2` (não reabrir o algoritmo genético) e rodá-lo nesta sessão, com a thread ocupada | Lucas |
| 2026-12-17 | Próxima frente de força: a busca (tirar o teto de profundidade, LMR + PVS, quiescência com SEE), cada mudança aceita por SPRT por tempo e o pacote pela catraca; avaliação com Stockfish só depois, com novo aval | Lucas |
| 2026-12-18 | Merge do PR #46 (busca sem teto) e o tabuleiro acompanha a busca oficial (PR #47, e depois o pacote de busca) | Lucas |
| 2026-12-19 | A Luna com a busca nova (pesos da `luna-v6.2`) se chama `luna-v7` e vira a oficial | Lucas |
| 2026-12-27 | A Luna com as quatro melhorias de busca (pesos da `luna-v7`) se chama `luna-v8` e vira a oficial | Lucas |
| 2026-12-30 | A Luna com a avaliação nova e o resgate na busca se chama `luna-v9` e vira a oficial, também no tabuleiro publicado | Lucas |
| 2026-12-30 | Para a Luna não errar 27...Rg7 e 36...e4: primeiro a poda e a parada da busca, testadas em partidas, e depois o cálculo em C, com nova catraca. A rede pequena na avaliação fica para decidir depois | Lucas |
| 2026-12-30 | A Luna com a busca em C, a poda por futilidade e a parada corrigida (pesos da `luna-v9`) se chama `luna-v10` e vira a oficial, também no tabuleiro publicado | Lucas |

---

## Decisões em aberto

Pontos que precisam de decisão do Lucas ou da frente responsável antes ou durante a implementação:

1. **Como a Luna aprende com as partidas do Lichess.** No self-play há uma população inteira; no Lichess joga uma Luna por vez. Falta definir como os resultados online alimentam a evolução.
2. **Proposta de implementação de 2026-12-02** (`revisoes/especialistas-codigo-2026-11-30/reavaliacao-2026-12-02/` na pasta compartilhada: proposta corrigida, alternativas da catraca e adendo do livro Caro-Kann). As decisões do Lucas estão na tabela acima. Ordem: PR de registro (este), régua, PR da catraca (busca por jogador, protocolo novo, adjudicação, medição do efeito das mutações), lance nulo por não inferioridade, PR do treino (âncora fixa, máscara de genes, faixas com hash, livro congelado), Texel com alvo do Stockfish, tabuleiro.

---

## Histórico de atualizações deste relatório

| Data | O que mudou |
|------|-------------|
| 2026-10-07 | Criação do relatório com as etapas definidas pelo Lucas e o backlog inicial |
| 2026-10-07 | Etapas 2 e 3 em andamento com o PR #1 (Luna); decisão sobre partidas sem mate passa a ser bloqueante |
| 2026-10-07 | Etapa 1 em revisão com o PR #2 (motor de xadrez com todas as regras) |
| 2026-10-07 | Etapas 4 e 5 em revisão com o PR #4 (estimador de rating e bot do Lichess) |
| 2026-10-07 | Lucas decidiu a pontuação de empates e derrotas; seção "Decisões tomadas" criada |
| 2026-10-07 | PR #1 aplicou a nova pontuação e ganhou adaptador para o `chess_engine` |
| 2026-10-07 | Correções da revisão de código: limite de lances, alternância de cores e histórico marcados como `[~]`; FEN e SAN/PGN de volta ao backlog da etapa 1; regra para PRs em revisão explicitada |
| 2026-10-07 | PR #1 corrigiu o ruído na busca: 75% a 88% das partidas agora terminam em mate; nova decisão em aberto sobre número de mates |
| 2026-10-07 | Lucas confirmou que a derrota mantém os pontos de captura |
| 2026-10-07 | PR #2 corrigiu os achados da revisão e ganhou exportação PGN |
| 2026-10-07 | PR #1 passou a gravar as partidas de cada geração em PGN |
| 2026-10-07 | PR #1 ganhou versões nomeadas da Luna; treino de 600 partidas registrado |
| 2026-10-07 | PR #2 mergeado: etapa 1 concluída |
| 2026-10-07 | Lucas definiu a régua 5/2/-1; PR #1 aplicou; decisões em aberto renumeradas |
| 2026-10-07 | PR #1 mergeado: etapas 2 e 3 concluídas |
| 2026-10-07 | PR #4 mergeado: ferramentas das etapas 4 e 5 no `main` |
| 2026-10-07 | PR #5 mergeado: etapa 0 concluída (pacote, testes e CI) |
| 2026-10-07 | PR #6 mergeado: skills do Claude registradas |
| 2026-10-07 | Resultados do treino de 600 partidas e da primeira medição de rating (`luna-v1` abaixo de ~1320) |
| 2026-10-07 | PR #7 mergeado: versão `luna-v1` no repositório |
| 2026-10-07 | PR #9 aberto: `chess_engine` como backend padrão da Luna |
| 2026-10-07 | Plano do próximo treino registrado; PR #8 (comparador de velocidade) aberto; decisão sobre capturas encerrada |
| 2026-10-07 | PRs #8, #9 e #10 mergeados (246 testes passando no `main`) |
| 2026-10-07 | Resultado do segundo treino (régua 5/2/-1, 2.580 partidas) e segunda medição de rating (1324 ± 45) |
| 2026-10-08 | Gerações 13 a 32 do treino com a régua nova e terceira medição de rating (1300 ± 45) |
| 2026-10-08 | PR #11 aberto: catraca de promoção, Luna oficial (`luna-v2`), jogadora para rating e Lichess, 21 genes, ordenação por Bradley–Terry e profundidade 3 no meio-jogo do treino |
| 2026-10-08 | PR #11 mergeado (267 testes passando, 7 pulados): itens marcados como concluídos; Luna real ligada ao bot do Lichess |
| 2026-10-08 | PR #12 aberto: janela de profundidade 3 do treino nos lances 8 a 12 |
| 2026-10-08 | PR #12 mergeado; terceiro treino (28 gerações, 6.324 partidas) e medições em profundidade 3: `luna-v2` 1663 ± 48, candidata 1633 ± 49 |
| 2026-10-08 | Catraca de promoção: a `candidata-pr11-g28` venceu a `luna-v2` (+182 ± 51 Elo) e virou a `luna-v3`, que ainda vai entrar no `main` |
| 2026-10-08 | PR #13 mergeado (268 testes passando, 7 pulados): `luna-v3` oficial no `main` |
| 2026-10-08 | PR #14 aberto: desistência, ritmo de lances e ritmos aceitos no Lichess; nova decisão em aberto sobre o valor da vitória por desistência |
| 2026-10-08 | PR #15 mergeado: `last_score` na jogadora da Luna |
| 2026-10-08 | PR #16 mergeado: desistência no treino e vitória por desistência valendo 6 (provisório); PR #17 aberto |
| 2026-10-08 | PR #17 mergeado: regra única de empate forçado antes de desistir |
| 2026-10-08 | PR #18 mergeado: busca de empate forçado mais leve |
| 2026-10-08 | Lucas confirmou que a vitória por desistência vale 6 (PR #19); decisão saiu de "Decisões em aberto" |
| 2026-10-30 | Quarto treino, `luna-v4` promovida (+69 ± 24 Elo sobre a `luna-v3`) e medida em 1936 ± 47: critério do Lichess cumprido; etapa 4 com a meta atingida |
| 2026-10-30 | PR #20 mergeado: `luna-v4` oficial no `main` |
| 2026-10-31 | PR #21 mergeado: profundidade por lance; nova pendência de medir a `luna-v4` com a nova profundidade |
| 2026-11-01 | Quinto treino com a profundidade 2/3/4/5: 3 gerações, cerca de 5 h cada; candidata `g0013-i09` ainda sem medição |
| 2026-11-02 | Catraca da candidata do quinto treino contra a `luna-v4` interrompida sem promoção (-19 ± 27 Elo); a `luna-v4` continua oficial |
| 2026-11-02 | PR #22 mergeado: limite de 14 s por lance; gerações 14 a 19 do quinto treino em andamento |
| 2026-11-09 | Quinto treino até a geração 32; candidatas das gerações 19 (empate técnico) e 32 (-24 ± 18 Elo) não superaram a `luna-v4`, que continua oficial |
| 2026-11-16 | Quinto treino até a geração 47; candidata da geração 47 medida em 1809 ± 46 nas condições oficiais atuais; `luna-v4` continua oficial |
| 2026-11-18 | PR #23 mergeado: busca nova (+234 ± 65 Elo sobre a anterior com o mesmo genoma); `luna-v4` medida em 1899 ± 47 nas condições atuais |
| 2026-11-20 | PR #24 mergeado: `luna-v5` oficial; falta medir o rating dela contra o Stockfish |
| 2026-11-23 | Rating da `luna-v5` com a busca nova: 2043 ± 49 |
| 2026-11-26 | Rating da `luna-v5` contra a Leela Chess Zero (2200 ± 77) e combinado com o Stockfish (2090 ± 43) |
| 2026-11-29 | Poda por lance nulo: +77 Elo (IC 95%: +11 a +149), ligada nas partidas oficiais (PR #27) |
| 2026-11-29 | LMR: −44 Elo (IC 95%: −116 a +25) e janelas de aspiração: 0 Elo (IC 95%: −43 a +43); as duas ficam desligadas |
| 2026-11-28 | PR #25 mergeado; régua contra a Leela de 4 e 16 nós: luna-v5 2308 ± 36 (PR #27) |
| 2026-11-28 | PR #25 aberto: orçamento de tempo validado em 128 partidas, 1.e4/1...c6, sorteio no Lichess e 15+5; decisões de 2026-11-27 e novo backlog de busca, régua de rating e Texel |
| 2026-11-28 | PR #25 mergeado; revisão do AG por especialistas e PR da revisão aberto (treino congelado, pareamento, faixas, elite, catraca, Texel) |
| 2026-11-30 | Status geral (PRs #26 a #29 no `main`, `treino-v5` com 7 gerações), revisão de código dos especialistas, novo critério para o Lichess e decisões em aberto da revisão (PR #30) |
| 2026-12-02 | Fim do `treino-v5` (g18) e H0 da catraca v5; reavaliação dos especialistas; decisões de 2026-12-02; livro Caro-Kann, régua com 40 aberturas e erro agrupado, hashes de árvore do código e leitor do Texel (PR de registro) |
| 2026-12-05 | Lance nulo confirmado (+53 Elo), medição do efeito das mutações concluída (fase 2 = SPSA) e SPSA pré-registrado em `docs/SPSA.md` |
| 2026-12-09 | SPSA concluído e `luna-v6` promovida (cerca de +16 a +19 Elo no ritmo do treino; direção confirmada nas condições oficiais) |
| 2026-12-09 | PR #36 mergeado; rating da `luna-v6`: 2150 contra o Stockfish (±60 a ±80) e 2425 ± 49 na régua da Leela; tabuleiro atualizado para a `luna-v6` |
| 2026-12-10 | Nova revisão dos 4 especialistas (`revisoes/especialistas-codigo-2026-12-10/`); algoritmo genético arquivado, genes inteiros fixos, catraca e régua retomam com log cortado, hash do código sem `luna/versions/` e `luna/tests/` |
| 2026-12-11 | PRs #38 e #39 mergeados; PyPy também nas partidas com relógio (decisão do Lucas); rating da `luna-v6` no PyPy: 2237 contra o Stockfish (±60 a ±80; 2150 no CPython) e 2441 ± 49 na régua da Leela; tabuleiro atualizado |
| 2026-12-14 | Revisão da abertura pelos 4 especialistas; `luna-v6.1` (bônus de vez de jogar de 15 cp) vira a oficial, −4 Elo (IC −29 a +21) contra a `luna-v6` em 300 pares; tabuleiro atualizado (PR #43) |
| 2026-12-15 | Etapa oficial da `luna-v6.1`: −24 Elo (IC 95% −69 a +19) em 64 pares; oficial e tabuleiro de volta para a `luna-v6` |
| 2026-12-16 | `luna-v6.2` (bônus de vez de jogar só até o lance 10) vira a oficial: +9 Elo no treino (IC −15 a +34, 300 pares) e −8 Elo no oficial (IC −54 a +37, 64 pares); tabuleiro atualizado (PR #45) |
| 2026-12-17 | SPSA-2 a partir da `luna-v6.2`: controle +11 ± 10, catraca etapa rápida H0 (−6 ± 8 Elo em 1.400 partidas); candidatas `luna-v6.3` (rei, dama, ambas) sem ganho em 300 pares; a oficial continua a `luna-v6.2` |
| 2026-12-18 | Busca oficial sem o teto "escala + 4": +93 ± 27 Elo contra a busca com teto em 96 partidas oficiais (SPRT [0, +25] H1) |
| 2026-12-19 | LMR + PVS + tabelas mantidas (+45 ± 12 Elo) e quiescência com SEE (+26 ± 8 Elo) aceitas a 3 s por lance; pacote aprovado na etapa oficial da catraca, +108 ± 32 Elo em 80 partidas (H1); busca oficial e tabuleiro com o pacote; `luna-v7` vira a oficial |
| 2026-12-27 | Pacote de busca da `luna-v8` aprovado nas duas etapas da catraca (+22 ± 8 Elo a 3 s; +50 ± 20 Elo a 20 s, 204 partidas); busca oficial e tabuleiro com o pacote |
| 2026-12-29 | `luna-v9` aprovada nas duas etapas da catraca contra a `luna-v8` (+136 ± 29 Elo na confirmação; 30-7-1 a 20 s); vira a oficial em 2026-12-30 (PR #71) |
| 2026-12-30 | Busca em C, futilidade e parada corrigida aprovadas contra a `luna-v9` (+106 ± 20 Elo da poda, com os dois lados em C; 28-6-0 a 20 s) (PR #72) |
