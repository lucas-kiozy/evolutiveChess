# Catraca de promoção: protocolo pré-registrado

**Versão do protocolo:** `2026-12-02` (constante `PROTOCOL` em `luna/promotion.py`, gravada em todo resultado)
**Origem:** reavaliação dos quatro especialistas em 2026-12-02 (proposta corrigida, alternativas da catraca e adendo do livro em `revisoes/especialistas-codigo-2026-11-30/reavaliacao-2026-12-02/` nos arquivos do projeto), com as decisões do Lucas do mesmo dia. A versão anterior, `2026-11-28`, está no fim.

Uma Luna só vira a oficial passando pelas duas etapas abaixo. As regras são fixadas **antes** de cada desafio e não mudam durante ele. Se uma regra precisar mudar, ela vale só para os desafios seguintes, com uma versão nova do protocolo.

## Por que duas etapas

No protocolo antigo, uma candidata realmente 15 Elo melhor só era promovida em ~22% dos desafios, e cada desafio levava ~4 dias, porque todas as partidas eram no ritmo oficial (~12 partidas por hora). A etapa rápida mede o ganho num ritmo até 33 vezes mais rápido; a etapa oficial só confirma que ele vai na direção certa nas condições de verdade. Simulação da Estatística (3.000 réplicas, pentanomial da luna-v5): promove +15 em ~84% e +20 em ~96%, com ~6 h por candidata nula e ~65 h por candidata de +15. Uma candidata que piora 15 Elo no oficial passa em ~2%. O custo: "promovida" passa a significar "ganho provado no ritmo rápido e direção confirmada no oficial", e uma candidata que ganha no ritmo rápido mas é neutra no oficial passa em ~27% (não piora o rating). É a mesma ideia do Fishtest, do Stockfish, que testa num controle curto e depois num longo (citado de memória).

## Regras

1. **Etapa rápida**: SPRT (Wald 1945) com H0 = 0 e H1 = +15 Elo, alfa = beta = 5%, **com confirmação** (um segundo teste com pares novos também precisa dar H1), teto de 20.000 partidas. A busca é escolhida antes do desafio:
   - `treino` (a do treino-v5: escala 2/3/4/5, 200 mil nós por lance, ruído de 5 cp e lance nulo) para candidatas que mudam pesos da avaliação;
   - `tempo:3` (a busca oficial com teto de 3 s por lance e lances estendidos até 6 s) para candidatas que mudam genes de busca, que são os mais sensíveis à profundidade.
2. **Etapa oficial** (só se a rápida promover): SPRT com H0 = −10 e H1 = +15 Elo, alfa = beta = 5%, **sem confirmação**, teto de 2.000 partidas, pares novos (`offset` de 1.000.000 e semente `...-oficial`), nas condições oficiais: escala 2/4/5 por lance como mínimo e mais fundo enquanto sobra tempo (até 40 meios-lances extras; eram 4 até 2026-12-18), orçamento de 20 s (40 s nos lances estendidos), lance nulo, sem ruído.
3. **Pares**: mesma abertura do livro e os mesmos 2 lances aleatórios nas duas partidas do par, cores trocadas. Desde o protocolo `2026-12-10` (decisão G da revisão de 2026-12-10), cada lance aleatório é sorteado só entre os que uma busca rasa e fixa (quiescência de 4 meios-lances com o genoma de referência) deixa a até 50 cp do melhor (`luna.match.random_candidates`, `PromotionConfig.random_margin_cp`). Com o sorteio uniforme de antes, ~19% das posições de teste começavam com material pendurado; com a margem, ~5% (40 linhas da Caro-Kann × 5 sementes).
4. **Livro**: `caro-kann` (`luna/openings.py`): 40 linhas que começam com 1.e4 c6, para a Luna ficar especialista em 1.e4 e na Caro-Kann (decisão do Lucas em 2026-12-02). O nome e o hash do livro ficam no resultado.
5. **Adjudicação por material**: a partida que chega a 200 meios-lances é ganha por quem tiver 3 ou mais pontos de material a mais (peão 1, cavalo e bispo 3, torre 5, dama 9) e ainda tiver alguma peça além de peões; senão é empate. Na catraca v5, 33 de 252 partidas chegaram ao limite, 11 delas com essa vantagem.
6. **Semente nova por desafio**: a semente vem dos nomes da candidata e da oficial (`challenge_seed`), para cada desafio jogar pares novos (Dwork et al. 2015, *Science* 349:636-638).
7. **Variância e parada**: pelo menos 16 pares antes de parar, variância com um pseudo-par em cada resultado possível.
8. **Elo relatado**: os dois Elo, rápido e oficial, com erro-padrão e `elo_corrigido` pelo viés da parada (Whitehead 1986, *Biometrika* 73:573-581). Cada candidata que chega à etapa oficial vira um ponto para medir quanto o ganho no ritmo rápido se transfere para o oficial; depois de ~5 candidatas, os limites da etapa oficial podem ser recalibrados (com versão nova do protocolo).
9. **Sem pré-seleção de 16 pares**: ela escolhia quase ao acaso (as 5 candidatas do treino-v5 eram indistinguíveis, Q de Cochran p = 0,98). Com várias candidatas, cada uma faz a etapa rápida, que descarta uma candidata nula em ~6 h.
10. **Registro**: cada resultado grava a configuração, as buscas efetivas de cada lado, o livro e o hash dele, os hashes de árvore de `luna/` e `chess_engine/`, e cada par grava a hora em que terminou e a duração de cada partida.
11. **Retomável**: `--out PASTA` grava cada lote (`etapa1-rapida/pares.jsonl`, `pares-confirmacao.jsonl`, `etapa2-oficial/pares.jsonl`); rodar de novo continua com as mesmas sementes. O resumo fica em `resultado-catraca.json`.

## Como rodar

```bash
# Uma candidata que muda pesos da avaliação (Texel, SPSA nos pesos)
python -m luna catraca --candidate luna/versions/candidata.json --name luna-v6 \
    --etapa1 treino --out desafios/luna-v6

# Uma candidata que muda genes de busca
python -m luna catraca --candidate cand.json --name luna-v6 --etapa1 tempo:3 --out desafios/luna-v6

# Várias candidatas, em ordem, até a primeira promovida
tools/catraca.sh desafios/v6 treino candidata-a.json candidata-b.json
```

Para comparar **buscas** com o mesmo genoma (por exemplo, o lance nulo por não inferioridade, SPRT [−15, +5] sem confirmação), use um teste só, com uma busca por jogador:

```bash
python -m luna promote --candidate luna-v5 --official luna-v5 --elo0 -15 --elo1 5 \
    --sem-confirmacao --busca "oficial,null_move=false" --busca-candidata oficial \
    --out desafios/lance-nulo
```

`--seed` fixa a semente, `--sem-confirmacao` desliga a confirmação, `--sem-adjudicacao` volta ao empate no limite e `--livro misto` usa o livro antigo; tudo fica gravado no resultado e só deve ser usado com registro do motivo.

## Versão anterior (`2026-11-28`)

Um teste só, nas condições oficiais: SPRT H0 = 0, H1 = +30 Elo, alfa = beta = 5%, com confirmação, teto de 2.000 partidas, livro misto de 40 aberturas, empate no limite de 200 meios-lances e pré-seleção de 32 partidas por candidata (a escolhida desafiava com `--offset 1000`). Foi o protocolo da catraca v4 (g45, promovida como luna-v5) e da catraca v5 (g18, H0).
