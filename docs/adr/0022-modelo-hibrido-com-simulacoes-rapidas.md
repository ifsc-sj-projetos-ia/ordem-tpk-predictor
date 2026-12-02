# 0022 — Modelo híbrido com simulações rápidas na hora da previsão

**Status:** rejeitada (01/12/2026)

## Contexto

O modelo puro erra o mesmo que 4 ou 5 simulações novas do encontro
([ADR 0021](0021-vinte-combates-por-encontro.md)). Rótulos com 20 combates por encontro quase
não mexeram nisso, então o erro vem do que as features médias não enxergam: quem cai primeiro,
os críticos, a ordem das quedas. Uma simulação do encontro enxerga tudo isso, só que com ruído.

A pergunta: se a previsão rodar k simulações rápidas do encontro e entregar a fração de TPK e
de morte (p̂_k) ao modelo como feature, quantas simulações de Monte Carlo o resultado vale, e
a que latência? Eu esperava que o modelo aprendesse a corrigir p̂_k pelas fichas e passasse
bem acima de k.

## Método

O script [`scripts/hybrid_experiment.py`](../../scripts/hybrid_experiment.py) reaproveita a
geração, o split por vetor de features, o booster de produção e a curva de equivalência do
treino.

- Catálogo genérico. Treino com 8.000 encontros × 20 combates (fichas variadas, semente 0),
  referência nova de 300 encontros × 500 simulações (fichas impressas, semente 1).
- Cada encontro, do treino e da referência, ganha 16 combates rápidos com sementes próprias, a
  partir de 2.000.000. Os combates do rótulo seguem no gerador do encontro, como em `make data`,
  e os da referência usam as sementes 0 a 499. p̂_k é a fração nos primeiros k rápidos, sem
  sobreposição com nenhum combate que forma rótulo ou referência.
- Booster de produção (taxa 0,025, 15 folhas, 1.200 rodadas), sem grade. Quatro candidatos por k,
  todos treinados nos mesmos 80% do treino:
  - **modelo**: só as 29 features;
  - **Monte Carlo**: p̂_k sozinho;
  - **híbrido**: as 29 features mais p̂_k de TPK e de morte, ambos com restrição monótona
    crescente;
  - **mistura**: w · modelo + (1 − w) · p̂_k, com w ajustado pelo Brier nos 20% de teste. O
    rótulo do teste vem de combates independentes de p̂_k, então esse w também é o que mais
    aproxima a probabilidade real.
- Métricas na referência: MAE geral e na faixa 0,1–0,9 da probabilidade de referência (120
  encontros no TPK), e as simulações equivalentes pela curva binomial da ADR 0021. O Brier é
  contra os combates do teste.
- Latência medida nesta máquina em um processo: k combates de um encontro já sorteado mais uma
  previsão com SHAP de um rótulo. A máquina rodava outro treino ao mesmo tempo, e o combate saiu
  a 12,5 ms, o dobro dos ~6 ms medidos antes. Os números de ms valem pela proporção.

## Resultados

TPK:

| candidato | k | MAE | MAE 0,1–0,9 | sims | sims 0,1–0,9 | Brier | ms | sims/ms |
|---|---|---|---|---|---|---|---|---|
| modelo | - | 0,081 | 0,132 | 4,0 | 7,0 | 0,090 | 9,7 | 0,42 |
| Monte Carlo | 1 | 0,160 | 0,375 | 1,0 | 1,0 | 0,144 | 12,5 | 0,08 |
| mistura | 1 | 0,074 | 0,129 | 5,0 | 7,3 | 0,087 | 22,2 | 0,22 |
| híbrido | 1 | 0,078 | 0,142 | 4,4 | 6,2 | 0,088 | 21,8 | 0,20 |
| Monte Carlo | 4 | 0,087 | 0,191 | 3,6 | 3,5 | 0,089 | 50,1 | 0,07 |
| mistura | 4 | 0,060 | 0,113 | 7,6 | 9,5 | 0,081 | 59,8 | 0,13 |
| híbrido | 4 | 0,065 | 0,133 | 6,5 | 6,9 | 0,082 | 59,0 | 0,11 |
| Monte Carlo | 8 | 0,056 | 0,118 | 8,7 | 8,5 | 0,081 | 100,2 | 0,09 |
| mistura | 8 | 0,045 | 0,085 | 13,8 | 17,1 | 0,078 | 109,8 | 0,13 |
| híbrido | 8 | 0,046 | 0,094 | 13,1 | 13,9 | 0,079 | 108,7 | 0,12 |
| Monte Carlo | 16 | 0,041 | 0,084 | 16,3 | 17,2 | 0,077 | 200,3 | 0,08 |
| mistura | 16 | 0,036 | 0,068 | 22,2 | 26,7 | 0,076 | 210,0 | 0,11 |
| híbrido | 16 | 0,041 | 0,084 | 16,5 | 17,3 | 0,077 | 208,8 | 0,08 |

k = 2 fica entre 1 e 4 em todas as colunas e saiu da tabela. A morte segue o mesmo desenho: o
modelo vale 3,9 simulações, e a mistura vale 4,9, 7,1, 12,3 e 20,1 com k = 1, 4, 8 e 16, contra
4,4, 6,5, 11,7 e 19,2 do híbrido. A tabela completa sai em `hybrid.md` no diretório `--work`.

O Monte Carlo cru bate com k em toda a tabela (3,6 para k = 4, 16,3 para k = 16), o que confirma
a curva e mostra que os combates rápidos são tão independentes quanto os da referência.

**A mistura ganha do híbrido em todo k, nos dois rótulos.** No k = 16 o híbrido só repete o p̂_k:
a árvore com 15 folhas corta p̂_k em degraus e não consegue somar o modelo a ele com a precisão
de uma média ponderada.

**O modelo vale uns 4 combates a mais, e só.** O w ajustado em cada k dá o mesmo peso em combates:
k · w / (1 − w) fica em 4,1, 3,9, 3,6, 3,7 e 3,9 no TPK. A mistura é a média de um prior que vale
4 combates com k combates observados, e a equivalência sai perto de k + 4 (5,0, 7,6, 13,8, 22,2).
Não apareceu correção pela ordem das quedas: o que p̂_k carrega a mais é a contagem binomial.

**Por milissegundo, o modelo puro saiu na frente nesta medição.** Ele entregou 0,42 simulação por
ms, contra 0,08 do Monte Carlo e 0,11 a 0,22 da mistura, com o combate médio a 12,5 ms. Num
encontro pequeno a conta vira, porque o combate custa bem menos (ver Limites). A vantagem da mistura sobre o Monte Carlo puro é
fixa, os 4 combates do prior, uns 50 ms nesta máquina carregada ou 25 ms com ela livre. Em k = 16
isso dá 22 simulações em 210 ms, onde o Monte Carlo puro gastaria uns 275 ms.

**SHAP continua funcionando no híbrido**, com a fatia de p̂_k crescendo com k: 16%, 23%, 31%, 44%
e 53% do |SHAP| médio no TPK, quase igual na morte. Com k = 16 metade da explicação vira "as
simulações disseram", que não diz nada ao mestre.

## Decisão

O híbrido de árvore fica fora do produto. Ele perde para uma média ponderada de duas linhas,
gasta metade do SHAP em p̂_k e não chega ao ganho que motivou o teste.

Se um modo "refinar" for querido, a forma certa é a mistura com prior de 4 combates,
p = (4 · modelo + k · p̂_k) / (4 + k), com o SHAP do modelo puro intacto. O k vem do erro aceito,
porque cada combate custa o mesmo e o prior não muda. k = 16 leva o erro de 0,081 para 0,036 em
uns 200 ms. Este registro não liga nada disso à API.

## Limites

- Uma semente de split, 300 encontros na referência. A diferença entre mistura e híbrido é
  pequena por linha (0,001 a 0,005 de MAE), mas tem o mesmo sinal nos 10 pares de k e rótulo.
- Treino com 8.000 encontros, não os 20.000 de `make data`. O modelo puro deu 4,0 simulações
  aqui, perto dos 4,7 do treino de 8.600 encontros da ADR 0021.
- O híbrido não teve grade própria. Mais folhas poderiam passar p̂_k com degraus mais finos, mas
  para chegar à mistura a árvore teria de reaprender uma soma que a mistura já faz exata.
- A latência foi medida com a máquina dividida.
- O custo de um combate depende do tamanho do encontro. Num núcleo, sobre 60 encontros genéricos
  sorteados com 20 combates cada, ficou em 0,8 ms no p10, 4,8 ms na mediana e 17,9 ms no p90. Num
  encontro pequeno o Monte Carlo ganha do modelo por ms, e a comparação por ms só vale para
  encontros médios e grandes.

Para repetir:

```sh
uv run python scripts/hybrid_experiment.py --n 8000 --workers 6 --work /tmp/hybrid
```
