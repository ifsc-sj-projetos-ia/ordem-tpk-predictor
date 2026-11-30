# 0014 — Features de mecânica: trilhas, cura, reações e surpresa

**Status:** proposta

## Contexto

O simulador ganhou trilhas com orçamento de PE, maldições, poderes de classe, formas e buffs de
ritual, reações defensivas, surpresa, Sanidade, cura e a política por softmax (ADRs 0008, 0009,
0012 e 0013). As 22 features continuavam descrevendo o encontro quase só por PV, Defesa, dano
esperado da ação principal e VD. No retreino com o simulador completo, o boosting errava 0,101
de MAE contra o Monte Carlo (era 0,068 no simulador da ADR 0008) e 0,173 na faixa 0,1–0,9 da
referência, contra um piso de ruído de 0,061; o E2 dizia que o modelo valia uma ou duas
simulações.

## Decisão

Seis features novas, todas calculadas da ficha antes da luta, sem rolar dado, com as funções de
pontuação que o próprio simulador usa (`src/ordem_tpk/model/mechanics_features.py`). As regras
de reação e de cuidado do catálogo e o lado surpreendido chegam por `TableRules`.

| Feature | O que resume | Direção no risco |
|---|---|---|
| `party_trail_damage_per_round` | Dano que as compras de trilha somam depois da ação principal (técnicas pagas, ataques e ações extras, ritual livre, buffs de ritual), compradas pela melhor razão dano/PE dentro do limite de PE que sobra | −1 |
| `party_healing_per_scene` | PV que o melhor ritual de cura ou o Paramédico de cada agente devolve em 3 rodadas, quantas vezes o PE pagar | −1 |
| `party_first_aid_chance` | Chance do melhor socorrista do grupo passar nos primeiros socorros na DT base | −1 |
| `reaction_damage_saved_per_round` | Dano que esquiva e bloqueio tiram por rodada: uma reação por agente, contra o melhor ataque de cada ameaça (`guard_scores`) | −1 |
| `party_surprised` | 1 se o grupo começa surpreendido | +1 |
| `threats_surprised` | 1 se as ameaças começam surpreendidas | −1 |

A surpresa era a pendência da ADR 0009: entrada do encontro na API, mas fora do modelo, que via
a média. Agora a API passa o `surprise` do pedido para as features.

**Testadas e descartadas** (ablação de uma feature por vez no catálogo real, mesmo split):

- `party_effort_points_total` (PE iniciais do grupo): tirar melhorava ou empatava todas as
  métricas. O PE que importa já entra pelo dano da ação principal e pelas compras de trilha.
- `presence_sanity_fraction` (parte da SAN que a Presença Perturbadora leva antes da 1ª rodada):
  tirar melhorava ROC-AUC, Brier e o MAE da referência. A presença anda junto com o VD, que o
  modelo já vê.

## Resultados

Mesmo dataset e mesmos rótulos (o simulador não mudou; só as colunas), boosting final, rótulo
TPK:

| Métrica | 22 features | 28 features |
|---|---|---|
| ROC-AUC no teste | 0,933 | 0,943 |
| Brier no teste | 0,092 | 0,085 |
| MAE vs MC, referência | 0,101 | 0,084 |
| MAE na faixa 0,1–0,9, referência | 0,173 [0,144; 0,202] | 0,153 [0,125; 0,184] |
| MAE vs MC, VD alto como sorteado | 0,040 | 0,029 |
| MAE na faixa 0,1–0,9, VD alto como sorteado | 0,190 | 0,140 |
| MAE vs MC, VD alto perto da fronteira | 0,091 | 0,081 |
| MAE na faixa 0,1–0,9, VD alto perto da fronteira | 0,215 [0,190; 0,241] | 0,221 [0,197; 0,246] |
| MAE vs MC de P(morte), referência | 0,121 | 0,103 |

- O ganho está em todo lugar menos no meio do VD alto perto da fronteira, que não mudou
  (os intervalos se sobrepõem). Ali o que falta é o que o simulador só aproxima das ameaças.
- Na ablação do registro de experimentos, tirar as seis features leva o MAE de 0,083 a 0,100.
- No SHAP para TPK, `party_trail_damage_per_round` é a 4ª feature de 28,
  `reaction_damage_saved_per_round` a 10ª, `party_surprised` a 11ª, `threats_surprised` a 14ª,
  `party_first_aid_chance` a 18ª e `party_healing_per_scene` a 21ª.
- E2: o modelo erra 0,084, entre 1 simulação nova (0,114) e 5 (0,057). Vale umas duas
  simulações, não mais uma: o piso de ruído do gabarito (0,061) segue longe.
- O catálogo genérico melhora do mesmo jeito: MAE de TPK de 0,099 para 0,077 na referência genérica.

## Consequências

- O vetor de features passa de 22 para 28 colunas. Modelos salvos antes desta mudança não servem
  mais: o `TpkPredictor` recusa um vetor com chaves diferentes, e é preciso retreinar.
- `party_trail_damage_per_round` resume `rules.effort_budget` sem rodar o turno: não vê Cai
  Dentro, Amaldiçoar Arma nem o alvo diferente do Amplo. Se a diferença aparecer, o caminho é
  trocar o resumo por uma prévia do turno inteiro.
- O detector de fora do treino (ADR 0010) mede distância também nas duas colunas de surpresa.
  Na referência ele passa a marcar 1,7% dos encontros (era 1,0%).
- O modelo de produção precisa ser copiado ou treinado de novo em cada máquina (`make train
  train-generic`): os arquivos em `models/` não vão para o repositório.
- A ADR 0015 trocou `party_trail_damage_per_round` e `reaction_damage_saved_per_round` por
  versões tomadas ameaça por ameaça (sufixo `_min`), para que mais uma ameaça nunca alivie o
  encontro. Os números acima são da versão antiga.
