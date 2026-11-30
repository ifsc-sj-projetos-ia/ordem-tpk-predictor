# 0018 — Rodadas para derrubar com o turno inteiro e o foco das ameaças

**Status:** proposta

## Contexto

Com o preset Calamidade contra um Carniçal Preto da Morte, o modelo dava P(TPK) = 0,24 e o
Monte Carlo 0,00: o grupo derruba o Carniçal em 2 rodadas. Em 112 pares de preset canônico com
uma ou duas ameaças o erro médio era baixo (0,040), mas 9 pares erravam mais de 20 pontos, para
os dois lados (Sinais do Outro Lado contra a Afogada: modelo 0,47, Monte Carlo 0,99).

Medindo o dano de cada agente na primeira rodada da simulação contra o que as features diziam,
apareceram três descompassos, todos nas duas features de rodadas:

| Caso | Simulação (1ª rodada) | Feature | Por quê |
|---|---|---|---|
| Joui (combatente NEX 99%) no Carniçal | 227 de dano | 43 da ação principal + 56 das trilhas | Ataque Especial, Energética, técnicas e Ataque Extra em cada ataque; a feature somava cada compra contra o ataque cru, sem Energética passando a RD |
| Dante (ocultista, 43 PV) no Carniçal | 0 | 48 | O Carniçal age antes e derruba o agente de menos PV antes do turno dele |
| Ocultistas de Sinais (25 PV) na Afogada | 14 | 37 a 39 | O mesmo: caem antes de conjurar |
| Carniçal no grupo | 54 a 61 | 92 | Um golpe que derruba o agente desperdiça o resto do dano; a reação tira mais um pouco |

`rounds_for_party_to_drop_threats` dividia os PV das ameaças pelo dano só da ação principal,
com o grupo inteiro de pé o combate todo. `rounds_for_threats_to_drop_party` dividia os PV do
grupo pelo dano médio das ameaças, como se o dano passasse de um agente caído para o próximo.

## Decisão

As duas features de rodadas passam a seguir a luta como o simulador a joga, ainda sem rolar
dado (`src/ordem_tpk/model/drop_times.py` e `turn_preview.py`):

- **Turno prévio.** Cada agente joga seus primeiros 6 turnos contra cada ameaça sozinha com o
  próprio código do simulador (`start_turn`, `plan_turn`, `play_plan`), em cópias dos seres.
  Só os dados mudam: cada golpe e cada ritual soma o dano esperado em vez de rolar
  (`ExpectedStrikes`, que entra no lugar das reações do combate). O turno compra o que compraria
  na luta: ação extra, Ataque Extra, técnicas e maldições em cada ataque, buffs de ritual, e o
  PE acaba quando acabaria. Para isso o ritual passou a ser conjurado por um método das reações
  do combate (`CombatReactions.cast`), a única mudança em `rules/`.
- **Pressão e foco das ameaças.** A pressão num agente é o dano por rodada de todas as ameaças
  nele, menos a reação que mais salva. Cada agente leva PV ÷ pressão rodadas para cair, nunca
  menos de um turno de ameaça (1 ÷ número de ameaças): um golpe derruba no máximo um agente.
  `rounds_for_threats_to_drop_party` é a soma disso no grupo.
- **Quem cai deixa de bater.** As ameaças derrubam primeiro o agente de menos PV. Cada agente
  para de causar dano quando cai, menos o turno que perde quando a ameaça mais rápida age antes
  (a chance vem dos testes de Iniciativa). O de mais PV nunca cai na conta: o relógio continua
  finito e graduado depois de um TPK. `rounds_for_party_to_drop_threats` é o tempo até esse
  dano encolhendo tirar os PV de cada ameaça, a de menos PV primeiro.

As duas continuam monótonas (ADR 0015): mais uma ameaça soma PV a tirar e pressão em todo
agente, e não faz ninguém cair mais tarde. Um turno gasto em buff conta como o melhor turno
seguinte, para que o dano do grupo só caia com o tempo. A iniciativa usa a ameaça mais
rápida, embora o simulador role a mais lenta (p. 83): com a mais lenta, uma ameaça lenta a
mais aliviaria a feature.

## Resultados

Os números do modelo entram com o retreino completo. Uma medida local, com o dataset e o
modelo regerados só nesta mudança (o simulador é o mesmo), pontuada nos mesmos encontros de
Monte Carlo de antes (os sorteios refeitos com as features antigas, conferidos linha a linha):

| Conjunto | MAE antes | MAE depois | Meio 0,1–0,9 antes | Meio 0,1–0,9 depois |
|---|---|---|---|---|
| Referência (300) | 0,078 | 0,074 | 0,151 [0,128; 0,176] | 0,134 [0,109; 0,159] |
| VD alto perto da fronteira (1.000) | 0,086 | 0,099 | 0,208 [0,185; 0,234] | 0,203 [0,181; 0,226] |

Nos 112 pares de preset canônico com uma ou duas ameaças (300 combates cada), os erros acima de
20 pontos vão de 9 para 7 e o Calamidade contra o Carniçal sai da lista; o MAE vai de 0,040 a
0,044, com o modelo novo otimista em presets de NEX baixo (Segredo na Floresta contra o
Anárquico: Monte Carlo 0,48, modelo 0,14).

**Retreino completo, junto com as ADRs 0017 e 0019.** O dataset, os três conjuntos de Monte Carlo e
o modelo foram regerados com o simulador novo. Para isolar estas features, um segundo modelo foi
treinado nos **mesmos** encontros e rótulos, só trocando as duas colunas de rodadas pelas
fórmulas de antes (refeitas a partir da semente de cada encontro, conferidas linha a linha). Os
encontros vieram do sorteio pela fronteira com as features novas, o que favorece um pouco as
novas. Diferença pareada do erro absoluto por encontro, com IC 95% por bootstrap:

| Conjunto | MAE novas | MAE antigas | Novas − antigas [IC 95%] | Faixa 0,1–0,9 novas | antigas |
|---|---|---|---|---|---|
| Referência (300) | 0,060 | 0,058 | +0,002 [−0,006; +0,009] | 0,132 (67) | 0,118 |
| VD alto, como sorteados (200) | 0,057 | 0,048 | +0,009 [+0,001; +0,018] | 0,238 (15) | 0,169 |
| VD alto perto da fronteira (1.000) | 0,081 | 0,077 | +0,004 [−0,001; +0,009] | 0,220 (154) | 0,213 |

ROC-AUC no teste: 0,935 com as novas, 0,936 com as antigas. Nos mesmos 112 pares de preset
canônico, com o Monte Carlo refeito no simulador novo e o mestre equilibrado da API: MAE 0,039 com
as novas e 0,033 com as antigas, 6 erros acima de 20 pontos nos dois. O Calamidade contra um
Carniçal, o caso que abriu esta ADR, dá 0,01 com as novas e 0,05 com as antigas, contra 0,00 do
Monte Carlo: o retreino resolveu esse caso com qualquer uma das duas. Nos 1.000 pares de
ameaça a mais, nenhum dos dois modelos baixa a P(TPK).

**As features novas não melhoraram o modelo.** Empatam na referência e no VD alto perto da
fronteira e pioram um pouco no VD alto como sorteado, o único intervalo que não cruza o zero.
Custam uns 45 ms por encontro, contra quase nada das antigas.

## Consequências

- As features continuam 28 e com os mesmos nomes, mas mudaram de definição: modelos salvos antes
  aceitam o vetor e erram. É preciso regerar dataset e Monte Carlo (o sorteio pela fronteira usa
  as duas) e retreinar.
- A razão entre as duas fica mais espalhada: com a mesma banda de 1,5 no log, 29% dos sorteios
  caem fora da banda (eram 15%), e a taxa de TPK do treino vai de 0,26 para 0,23. A banda não
  mudou; ajustá-la é outra decisão.
- No VD alto perto da fronteira o meio ficou igual e o MAE subiu: o erro cresceu nos encontros
  saturados. Suspeita não confirmada: o agente de mais PV, que nunca cai na conta, deixa o relógio do grupo finito
  em lutas que o Monte Carlo perde sempre.
- A pressão das ameaças ainda passa do que a simulação mostra (Carniçal: 92 contra 54 a 61 de
  PV tirados por rodada); o piso de um turno por agente só cobre parte do dano desperdiçado.
- Calcular as features leva uns 45 ms por encontro (seis turnos prévios por agente e por
  ameaça); o dataset de 50.000 linhas leva uns 11 minutos em 12 núcleos.
- O turno prévio não paga SAN, não cura, não lança rituais de debuff (ADR 0017, pedem dado para
  o teste do alvo) e conta todo golpe como acerto para o PE do Gladiador.
