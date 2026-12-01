# 0021 — Vinte combates por encontro no treino

**Status:** proposta

## Contexto

Cada encontro do treino virava um combate e um rótulo 0/1. O modelo aprendia uma probabilidade a
partir de moedas jogadas uma vez cada, e o experimento E2
([generalização](../../reports/experiments/generalization.md)) mostra o preço: contra a
referência de 500 simulações, o modelo erra o mesmo que 4 ou 5 simulações novas do encontro.

Sortear o encontro custa bem mais que lutar. No catálogo genérico, com 12 processos, 20.000
encontros de um combate levaram 319 s, e 1.000 encontros de 20 combates, 37 s. Quase todo o
tempo vai no sorteio (fronteira com redraw, fichas variadas, features). Um combate a mais no
mesmo encontro sai quase de graça.

O modo `--reference` já luta o mesmo encontro várias vezes, mas com as fichas impressas
(`perturbation=None`). O treino precisa das fichas variadas da [ADR 0011](0011-sorteio-pela-fronteira-e-ameacas-aproximadas.md),
então o modo não serve como está.

## Decisão

**O gerador luta cada encontro `--simulations` vezes**, uma linha por combate, com as colunas de
sempre. O encontro é sorteado uma vez, com fronteira e fichas variadas, e os combates seguem no
mesmo gerador aleatório. Com uma simulação, a linha sai idêntica à do dataset antigo. `make data`
passa a gerar `N=20000` encontros × `SIMS=20` combates, mais ou menos no tempo que os 50.000
combates levavam.

**O treino conta combates em vez de repetir linhas.** As linhas de um encontro viram no máximo
duas por rótulo, uma com os TPKs e outra com o resto, e a coluna `combats` vira o
`sample_weight`. A log loss ponderada é a soma das log losses dos combates, então o modelo
otimiza a fração de TPK do encontro sem trocar de classificador. O boosting com restrições
monótonas, o TreeSHAP exato e o caminho na árvore da interface seguem iguais. O peso chega à log
loss da validação cruzada por metadata routing do scikit-learn; sem ele, o `GridSearchCV` pontua
sem peso. Os baselines também treinam com peso, e as métricas de teste ponderadas dão o mesmo que
os combates escritos um por linha.

**O split continua por vetor de features** ([splitting](../../src/ordem_tpk/model/splitting.py)).
Os combates de um encontro e as duas linhas contadas têm o mesmo vetor, então caem no mesmo lado
do teste e na mesma dobra da CV. O split não mudou.

**O E2 entra no relatório de todo treino.** `metrics.json` ganha `equivalent_simulations` por
rótulo e modelo, e a tabela de métricas ganha a coluna `MC sims`. O número sai da própria
referência. Para n combates, a taxa da referência faz o papel da probabilidade verdadeira, a
estimativa nova é Binomial(n, p)/n e a referência é sorteada de novo como Binomial(M, p)/M, para
carregar o mesmo ruído que o erro do modelo carrega. O n que iguala o erro do modelo sai por
interpolação em log n. Na referência real, a curva dá 0,095, 0,047, 0,034, 0,021 e 0,012 para 1,
5, 10, 30 e 100 combates, e o E2 mediu 0,100, 0,052, 0,037, 0,022 e 0,012. A curva fica um pouco
abaixo, então o número equivalente sai um pouco baixo.

## Como o k foi escolhido

Catálogo genérico, referência nova de 300 encontros × 500 simulações (semente 1), treino com a
receita completa. A máquina estava dividida com outro job, então o tempo de geração vale pela
ordem de grandeza.

Mesmo número de combates (20.000). Esta tabela foi treinada antes das linhas contadas, com uma
linha por combate, o que dá a mesma log loss; refeito com elas, 1.000 × 20 deu MAE 0,072 e 2,1
simulações.

| encontros × k | geração | MAE TPK | MC sims TPK | MC sims morte |
|---|---|---|---|---|
| 20.000 × 1 | 319 s | 0,055 | 3,8 | 3,9 |
| 4.000 × 5 | 70 s | 0,057 | 3,5 | 3,6 |
| 2.000 × 10 | 49 s | 0,069 | 2,3 | 2,7 |
| 1.000 × 20 | 37 s | 0,067 | 2,5 | 2,9 |

Mesmo tempo de geração, uns 5 min; a última linha usa o dobro:

| encontros × k | combates | geração | MAE TPK | MC sims TPK | MC sims morte |
|---|---|---|---|---|---|
| 20.000 × 1 | 20.000 | 319 s | 0,055 | 3,8 | 3,9 |
| 18.000 × 5 | 90.000 | 290 s | 0,054 | 3,9 | 4,8 |
| 13.000 × 10 | 130.000 | 305 s | 0,050 | 4,5 | 4,9 |
| 8.600 × 20 | 172.000 | 303 s | 0,050 | 4,7 | 4,8 |
| 17.200 × 20 | 344.000 | 603 s | 0,049 | 4,7 | 5,2 |

Com o mesmo número de combates, repetir não ajuda. 4.000 encontros com rótulo mais limpo valem o
mesmo que 20.000 com ruído, e abaixo disso o modelo piora. O ganho vem do custo: no mesmo tempo,
k = 10 ou 20 leva o modelo de 3,8 para 4,5 a 4,7 simulações no TPK e de 3,9 para 4,8 na morte.
k = 10 e k = 20 empatam dentro do ruído. Ficou k = 20, que dá ao rótulo de cada encontro passos
de 5% em vez de 10%. Um encontro de 20 combates custa 2,3 vezes um de um combate, e daí sai o
`N=20000`.

Com poucos encontros a conta vira. No `make reproduce-small` (referência de 100 × 200),
2.000 × 20 combates, no tempo de 5.000 × 1, deu 2,8 simulações no TPK contra 3,6. Faltam
encontros para cobrir o espaço. Por isso o `reproduce-small` ficou em 5.000 × 20, que dá 4,3 e
leva uns 3 min a mais de geração.

Eu esperava chegar perto de 30 simulações e não cheguei. Dobrar o tempo não mexeu no TPK. O erro
do modelo vem mais do que as features enxergam do que do ruído do rótulo, o mesmo que o
[relatório](../relatorio.md) já tinha visto com 200.000 combates de um rótulo cada.

## Consequências

- O dataset tem 20 vezes mais linhas (400.000 em `make data`). O treino compacta antes de
  ajustar, então o boosting vê umas duas linhas por encontro.
- `make experiments` e `make evaluation` leem uma linha por combate sem compactar. Os números
  continuam certos, só o boosting desses scripts fica mais lento. `make generalization` sorteia de
  novo cada encontro uma vez, não uma vez por combate.
- O `min_samples_leaf` do boosting conta linhas compactadas, não combates. Uma folha de 20 linhas
  cobre uns 10 encontros, contra 20 encontros antes.
- O E2 do treino precisa da coluna `simulations` na referência, que todo conjunto gerado por
  `--reference` já tem.
