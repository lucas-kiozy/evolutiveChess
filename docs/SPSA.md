# SPSA nos 19 pesos: pré-registro

**Protocolo:** `spsa-2026-12-05` (constante `PROTOCOL` em `luna/spsa.py`, gravada no `config.json` de cada rodada)
**Origem:** medição do efeito das mutações de 2026-12-04 e parecer consolidado dos quatro especialistas de 2026-12-05 (`revisoes/especialistas-codigo-2026-11-30/spsa-2026-12-05/` nos arquivos do projeto), aprovado pelo Lucas com 19 genes.

Estas regras são fixadas **antes** da primeira partida e não mudam durante a rodada. O `config.json` guarda os parâmetros, as faixas dos genes, o hash do livro e os hashes de árvore de `luna/` e `chess_engine/`. Uma retomada com qualquer um deles diferente é recusada.

## Por que SPSA

A medição dos efeitos de mutação (`tools/efeitos_mutacao.py`, 24 mutantes × 150 pares, busca do treino, livro Caro-Kann) deu:

- μ = −3,7 Elo;
- σ_M = 7,2 Elo, com IC 90% de 3,7 a 24;
- P(> +15) = 0,5%.

O critério pré-registrado para o AG era σ_M ≥ 15 e P(> +15) ≥ 0,10, e nenhum dos dois foi atingido, então a fase 2 é o SPSA. Mutações maiores jogam pior, numa relação quadrática: a luna-v5 parece estar perto de um ótimo local nos pesos. Isso explica o platô do treino-v5, porque mutar ao acaso quase nunca produz uma Luna claramente melhor.

## Desvio em relação à proposta de 2026-12-02

A proposta corrigida tinha c = 0,02 da faixa, passo inicial de 0,002, um piloto de 50 pares e lotes de 2 pares. Os quatro especialistas simularam o SPSA de forma independente, calibrado pela DFE, e esses ganhos **perdem de 24 a 130 Elo**: o passo é grande para um sinal tão pequeno, e θ se afasta do ótimo por difusão. Os ganhos foram trocados antes de qualquer partida, pelos valores abaixo. O piloto saiu porque os 3.600 pares da DFE, nas mesmas condições, já dão a escala do ruído (E|2s − 1| = 0,30).

## Regras

1. **Genes:** os 19 contínuos, normalizados pela faixa, u = (g − lo)/(hi − lo). `quiescence_depth` e `check_extension` ficam fixos nos valores da base (8 e 2). Na DFE, o único mutante que mexeu num gene inteiro custou −38 Elo.
2. **Ponto de partida:** a luna-v5.
3. **Perturbação:** c_k = 0,05 / k^0,101 (de 0,050 a 0,025 da faixa) e Δ Rademacher em {−1, +1}^19, um por par.
4. **Passo:** a_k = 0,013 / (100 + k)^0,602, θ ← proj(θ + a_k·ĝ), com projeção em [c_{k+1}, 1 − c_{k+1}]. Valores de α e γ de Spall (1998, *IEEE Trans. Aerospace and Electronic Systems* 34:817-823, citado de memória).
5. **Avaliação:** 8 pares por atualização. Em cada par, θ + c_k·Δ joga contra θ − c_k·Δ com a mesma abertura do livro Caro-Kann e os mesmos lances aleatórios, cores trocadas. Busca do treino-v5 (`treino`, com lance nulo), adjudicação por material no meio-lance 200. O gradiente é ĝ_i = média dos pares de (2s − 1)/(2·c_k·Δ_i), com s o placar de θ⁺ no par.
6. **Orçamento:** 1.000 atualizações, ou 8.000 pares.
7. **Controle de futilidade, um só:** depois de 500 atualizações (4.000 pares), θ joga 500 pares novos (semente própria) contra a luna-v5. O SPSA **para** se o Elo estimado ficar abaixo de +7,5 (erro-padrão ~7,9). Ele para em ~83% dos casos sem ganho real e em ~17% dos casos com +15. Os pares do controle não entram como evidência da catraca.
8. **Sem parada por sucesso.** O θ final é a única candidata (`candidata.json` na pasta do SPSA, fora de `luna/versions/` para não mudar o hash do código). Ela passa pela catraca em duas etapas (`docs/CATRACA.md`), com a etapa 1 na busca do treino.
9. **Se a candidata falhar na etapa rápida da catraca,** a frente "ajuste fino dos 19 pesos sobre a luna-v5" é encerrada e registrada como "sem gradiente útil no ritmo do treino".
10. **Análise secundária, sem partidas novas:** o cosseno entre o deslocamento final de θ e o dos mutantes de +29 e +17 da DFE.

## Expectativa

- A chance de sair uma candidata de +15 Elo fica entre 1/4 e 2/5.
- Sem gradiente real, θ perde de 3 a 5 Elo, e a catraca barra essa candidata.
- Custo, no ritmo medido na DFE (~300 partidas por hora com 4 CPUs):
  - ~31 h se o SPSA parar no controle;
  - ~58 h se for até o fim;
  - ~40 h esperadas, mais a catraca.

## Como rodar

```bash
# Começa ou retoma (em blocos: --horas encerra entre duas atualizações)
python -m luna spsa --out /caminho/spsa1 --horas 1.85

# Estado atual, sem jogar
python -m luna spsa --out /caminho/spsa1 --status

# Depois do fim: a candidata na catraca em duas etapas
python -m luna catraca --candidate /caminho/spsa1/candidata.json --name luna-v6 \
    --etapa1 treino --out /caminho/spsa1/catraca
```

Cada par vai para `pares.jsonl` assim que termina, e θ é refeito a partir desse log na retomada. Uma linha incompleta no fim é descartada, e o mesmo par gravado duas vezes com resultados diferentes é erro. Não faça commit em `luna/` ou `chess_engine/` durante a rodada: a retomada recusa código diferente do gravado.

## Resultado (spsa1, 2026-12-05 a 2026-12-09)

- **Controle aos 500 atualizações:** +17,4 ± 8,6 Elo contra a luna-v5, acima do corte de +7,5; o SPSA seguiu até o fim.
- **Catraca:** etapa rápida H1 (+21,4 ± 8,4, corrigido +16,6), confirmação H1 (+17,4 ± 7,1, corrigido +13,9), etapa oficial H1 em 196 partidas. Juntando os 1.340 pares da etapa rápida e da confirmação, o ganho fica em cerca de +16 a +19 Elo no ritmo do treino. A etapa oficial confirma a direção, mas parou em 98 pares: o intervalo de 95% vai de cerca de +2 a +90 Elo. A candidata virou a `luna-v6`.
- **Regra 10, análise secundária pré-registrada** (calculada na revisão de 2026-12-10, `revisoes/especialistas-codigo-2026-12-10/4-bioinformatica.md`): o cosseno entre o deslocamento final de θ e o do mutante de +29 da DFE (mut06) foi **+0,10** (P ao acaso = 0,34) e com o de +17 (mut23) foi **−0,16** (P = 0,74). Os dois "mutantes bons" não apontavam na direção que o SPSA achou, como o encolhimento de 2026-12-05 previa: eram ruído selecionado pelo máximo.
- **Leitura dos genes:** o gradiente do log não se distingue de zero (p ≈ 0,66 a 0,68) e nenhum gene se moveu mais de 1,6 σ. Só o vetor inteiro tem ganho comprovado; quase todo ele já existia na atualização 500, e a segunda metade andou para o lado (cosseno −0,12 entre os deslocamentos das metades). A revisão de 2026-12-10 estima que um segundo SPSA nos mesmos pesos renderia de +5 a +13 Elo em ~58 h, e a decisão foi acelerar a busca antes.

## Depois do spsa1 (2026-12-10)

Um próximo SPSA sorteia os lances aleatórios só entre os bons (`SPSAConfig.random_margin_cp = 50`, decisão G da revisão de 2026-12-10). Configurações gravadas antes disso (sem esse campo) continuam com o sorteio uniforme ao retomar. A decisão D da mesma revisão é acelerar a busca antes de qualquer segundo SPSA.

## Resultado (spsa2, 2026-12-16 e 2026-12-17)

Segundo SPSA, decidido pelo Lucas em 2026-12-16, com o mesmo protocolo e a base trocada para a `luna-v6.2` (`--base luna-v6.2`). Os genes fixos (`quiescence_depth`, `check_extension`, `turn_bonus`, `turn_bonus_until`) ficam com os valores da base, e os lances aleatórios são sorteados entre os que ficam até 50 cp do melhor. Rodado no PyPy, com o código do `main` em 6ab6aca, em cerca de 22 h de máquina. Os dados estão em `luna-treinos/spsa2/` na pasta compartilhada.

- **Controle aos 500 atualizações:** 516/1000 contra a luna-v6.2, +11,1 ± 9,7 Elo, acima do corte de +7,5. O SPSA seguiu até o fim.
- **Catraca** (protocolo `2026-12-10`), etapa rápida na busca do treino: 609-157-634 em 1.400 partidas, −6,2 ± 8,3 Elo (corrigido −1,3), LLR −3,01, **H0**. A candidata não foi promovida, e a etapa oficial não rodou.
- **Leitura:** o ganho visto no controle não se manteve no θ final, como a revisão de 2026-12-10 previa (+5 a +13 Elo para um segundo SPSA). Pela regra 9, a frente de ajuste fino dos 19 pesos a partir da luna-v6.x fica encerrada, registrada como "sem gradiente útil no ritmo do treino". A próxima melhora de força deve vir da busca ou de termos novos na avaliação.
