# 0009 — Fora do treino pela distância no espaço de features

**Status:** aceita (30/11/2026)

## Contexto

"Fora do treino" era uma regra por feature: um encontro saía da região quando alguma feature
passava do percentil 0,5% ou 99,5% do dataset (`configs/training_region.yaml`), ou quando o grupo
misturava NEX mais espalhados do que o sorteador mistura. Isso responde se cada número, sozinho,
já apareceu no treino. O modelo lê o vetor inteiro: um encontro pode ter cada feature dentro da
faixa e mesmo assim ficar longe de qualquer combate simulado.

Havia também dois avisos misturados. Um diz que o modelo está extrapolando. O outro diz que o
simulador só aproxima as habilidades especiais de uma ameaça (regeneração, auras, ações extras), e
esse vale para os dois números, porque o modelo aprendeu com o mesmo simulador.

## Decisão

- Um detector não supervisionado (`model/ood.py`) é ajustado no treino e salvo dentro do
  `TpkPredictor`. Ele padroniza as features dos vetores distintos do lado de treino e mede a
  distância de um encontro ao 5º vizinho mais próximo.
- O limiar é o percentil 99 dessa distância nos encontros de teste, que não compartilham vetor com
  o treino. Assim cerca de 1% dos encontros sorteados como o treino passa do limiar. O escore
  publicado é a distância dividida pelo limiar: acima de 1, fora do treino.
- k vizinhos e não isolation forest: as divisões de uma floresta param no intervalo do treino, então
  o escore satura logo depois da borda. A distância continua crescendo com o quanto o modelo
  extrapola.
- A API manda `model.ood_score` e decide `in_training_range` pelo detector. As faixas por feature
  ficam só para um modelo salvo antes do detector.
- A interface não mostra aviso de fora do treino e não troca o número principal: o modelo continua
  sendo a resposta da tela. O único aviso novo é `simulator_approximates`, uma marca curta com os
  nomes das ameaças num tooltip, que vale para o modelo e para a simulação.

## Consequências

- `scripts/evaluate_ood.py` compara o escore com o erro do modelo contra o Monte Carlo, no conjunto
  de referência e em encontros com as ameaças de habilidades aproximadas.
- O detector guarda os vetores de treino, então o arquivo do modelo cresce alguns MB.
- Um modelo treinado antes deste detector continua funcionando, com a regra antiga.
