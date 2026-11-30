# 0015 — Features monótonas nas ameaças: mais uma ameaça nunca alivia

**Status:** proposta

## Contexto

As restrições monotônicas do boosting valem feature por feature: mais Defesa das ameaças nunca
baixa o risco, mais dano do grupo nunca sobe. Isso só garante que mais uma ameaça nunca alivia o
encontro se nenhuma feature andar para o lado seguro quando a ameaça entra. Cinco andavam:

| Feature antiga | Por que aliviava |
|---|---|
| `threat_defense_mean` | Uma ameaça de Defesa baixa puxava a média para baixo |
| `party_damage_per_round` | Média sobre os alvos: um alvo fácil subia o dano do grupo |
| `rounds_for_party_to_drop_threats` | PV totais ÷ esse dano médio: caía mesmo com mais PV |
| `party_trail_damage_per_round` | Média sobre os alvos, e o Amplo só valia com dois ou mais |
| `reaction_damage_saved_per_round` | Crescia com o número de ameaças |

Com o grupo Calamidade contra um carniçal da morte negra, somar um anárquico levava o modelo de
0,944 para 0,737. Em 600 pares sorteados (preset do grupo, 1 a 3 ameaças do catálogo e mais
uma), 556 tinham alguma feature andando contra o sinal e 6 tinham a P(TPK) caindo (4 delas mais
de 1 ponto).

## Decisão

Cada feature que olha as ameaças passa a ser tomada ameaça por ameaça, de um jeito que só pode
piorar quando entra mais uma (`src/ordem_tpk/model/features.py` e `mechanics_features.py`). O
sufixo `_min` marca o valor do grupo contra a ameaça em que ele rende menos.

| Feature nova | Definição | Por que é monótona |
|---|---|---|
| `threat_defense_max` | Maior Defesa entre as ameaças | O máximo de um conjunto maior não cai |
| `party_damage_per_round_min` | Dano esperado do grupo por rodada contra cada ameaça sozinha, o menor | O mínimo de um conjunto maior não sobe |
| `rounds_for_party_to_drop_threats` | Σ, por ameaça, PV dela ÷ dano do grupo nela; teto de 100 | Cada parcela é ≥ 0 |
| `party_trail_damage_per_round_min` | Dano das compras de trilha contra cada ameaça sozinha, o menor | Mínimo; o Amplo sai da conta |
| `reaction_damage_saved_per_round_min` | Por agente, a reação contra a ameaça que ele menos evita; soma nos agentes | Mínimo por agente; o número de ameaças não entra |

As outras features de ameaça já eram monótonas: contagem, soma e máximo de VD, PV totais, dano
das ameaças por rodada (soma sobre ameaças) e a razão VD/NEX.

O sorteio pela fronteira (ADR 0011) usa as duas features de rodadas, então o dataset também
muda: 14,8% das linhas ficam fora da faixa (eram 13,7%) e a taxa de TPK do treino vai de 0,28
para 0,26.

`tests/model/test_threat_monotonicity.py` sorteia 120 encontros do catálogo genérico com mais uma
ameaça e confere três coisas: nenhuma feature anda contra o sinal, o boosting com restrições não
baixa a P(TPK) e o Monte Carlo (60 simulações, mesma semente) não fica mais fácil além de três
erros-padrão.

## Resultados

Mesmo simulador e mesmas sementes, dataset regerado (o sorteio pela fronteira mudou junto),
boosting final, rótulo TPK:

| Métrica | Antes | Depois |
|---|---|---|
| ROC-AUC no teste | 0,943 | 0,939 |
| PR-AUC no teste | 0,871 | 0,853 |
| Brier no teste | 0,085 | 0,085 |
| MAE vs MC, referência | 0,084 | 0,078 |
| MAE na faixa 0,1–0,9, referência | 0,153 [0,125; 0,184] | 0,148 [0,126; 0,172] |
| MAE vs MC, VD alto como sorteado | 0,029 | 0,031 |
| MAE vs MC, VD alto perto da fronteira | 0,081 | 0,084 |
| MAE na faixa 0,1–0,9, VD alto perto da fronteira | 0,221 [0,197; 0,246] | 0,208 [0,184; 0,233] |
| MAE vs MC de P(morte), referência | 0,103 | 0,100 |
| MAE de TPK, referência genérica | 0,077 | 0,077 |

Pares com uma ameaça a mais (presets do grupo, 1 a 3 ameaças do catálogo real e mais uma):

| Verificação | Antes | Depois |
|---|---|---|
| Alguma feature contra o sinal | 556 de 600 | 0 de 1.000 |
| P(TPK) do modelo cai | 6 de 600 (4 acima de 1 ponto) | 0 de 1.000 |
| Monte Carlo cai além de 3 erros-padrão | 1 de 300 (n = 200) | 0 de 600 (n = 150) |

A queda do Monte Carlo (ciborgue → ciborgue + anaconda, 0,75 → 0,58) não se repetiu com 1.000
simulações em nenhum dos presets: era ruído.

## Consequências

- O vetor continua com 28 colunas, mas quatro mudaram de nome. Modelos salvos antes não servem:
  o `TpkPredictor` recusa as chaves antigas, e é preciso retreinar (`make train train-generic`).
- No SHAP para TPK, `threat_defense_max` sobe para a 4ª feature de 28 (a média era a 6ª) e
  `party_trail_damage_per_round_min` cai de 4º para 5º.
- O ganho no meio da referência está dentro do intervalo; o que esta mudança garante é o
  comportamento, não um erro menor. O PR-AUC do teste caiu dois pontos.
- Generalização fica um pouco pior: com as seis ameaças tiradas do treino (E1a), o MAE no VD alto
  perto da fronteira vai de 0,104 a 0,127 (antes, de 0,095 a 0,098); treinado só com VD ≤ 80, o
  boosting erra 0,326 ali (era 0,264).
- `party_trail_damage_per_round_min` não vê mais o Amplo, que só existe com dois alvos ou mais.
  É a parte da compra de trilha que um mínimo por ameaça não consegue representar.
- A monotonicidade vale para mais uma ameaça com o resto fixo. Trocar uma ameaça por outra mais
  forte em VD mas mais fácil de acertar ainda pode baixar o risco, e deve.
- A ADR 0017 trocou a definição das duas features de rodadas pelo turno prévio do grupo e pelo
  foco das ameaças, mantendo a monotonicidade. A tabela acima é da versão anterior.
