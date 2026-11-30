# 0016 — Contra-ataque sem treino, Ataque Especial dividido, Corpo Fechado e fichas equipadas

**Status:** proposta

## Contexto

Com as fichas sugeridas pela interface, um grupo de NEX 99% (combatente, combatente, ocultista,
especialista) perdia para uma única ameaça de VD 180–200 em 14% a 52% dos combates, e um grupo
de NEX 50% perdia em 71% a 87% para uma ameaça de VD 120. O preset Calamidade (Joui em NEX 99%,
Arthur, Dante e Kaiser em NEX 50–55%) perdia 100% das vezes para um Carniçal Preto da Morte.

A régua é a do livro (p. 177): "some o VD de todas as ameaças do combate e compare o resultado
com a soma do NEX de todos os personagens do grupo. Se for equivalente, o combate será
equilibrado. Se for próximo da metade do NEX do grupo, o combate será fácil". Quatro agentes de
NEX 99% somam 396, então VD 200 é fácil; quatro de NEX 50% somam 200, então VD 120 fica entre
fácil e equilibrado e VD 200 é equilibrado. O Calamidade soma 259: o Carniçal (VD 200) é um
combate entre fácil e equilibrado. O livro ainda diz que "um grupo consegue enfrentar um ou dois
combates de seu valor de desafio antes de precisar descansar" (p. 178).

Rastreando os combates golpe a golpe apareceram cinco defeitos: três no simulador e dois nas
fichas. As fichas de ameaça conferem com o livro (Carniçal Preto da Morte p. 211, Enpap-X p. 193,
Rastejador Sombrio p. 248, Viajante p. 274), inclusive os dois ataques por ação do Carniçal
("Corpo a corpo x2"), e as ameaças aproximadas só deixam habilidades de fora, nunca somam força.

## Decisão

1. **Contra-ataque exige Luta treinada também sob o softmax.** O contra-ataque (p. 88) valia 0
   para quem não treinou Luta, mas a política por softmax (ADR 0013) sorteava o empate 0 contra 0
   entre "nada" e "contra-atacar" metade das vezes. Nenhuma ficha de ameaça lista Luta, e mesmo
   assim toda ameaça revidava metade dos ataques corpo a corpo que erravam (o Carniçal, com
   4d10+20 por garra). O contra-ataque sem valor agora nem entra no sorteio.
2. **Cada +5 do Ataque Especial vai no teste ou no dano** (p. 24: "você pode aplicar cada bônus
   de +5 em ataque ou dano"). O passo ia inteiro num lado, e era escolhido antes das técnicas e
   maldições pagas. Contra Defesa 38, um combatente de NEX 50% com 4d20+10 não achava passo que
   tornasse o acerto provável, guardava o PE e, como a Energética sozinha (+5) também não acertava,
   passava a luta sem acertar. Agora toda divisão de todo passo pagável é pontuada pelo dano
   esperado já com as técnicas que o ataque compraria, e o turno paga a melhor (ADR 0008).
3. **Corpo Fechado** (p. 211): "um ser que use a ação mirar para disparar na cabeça do carniçal
   ignora sua imunidade a dano balístico". Mirar é ação de movimento e pede Pontaria treinada
   (p. 87); sem mapa, o simulador sempre tem a ação de movimento livre, então o tiro de quem é
   treinado em Pontaria sai mirado. A ficha diz quais imunidades o tiro mirado ignora
   (`aimed_shot_ignores_immunities`). Antes, nenhuma arma de fogo fazia nada ao Carniçal.
4. **Ficha sugerida completa.** A ficha que o formulário, o grupo aleatório e o preenchimento de
   presets pedem a `/api/agents/suggest` treinava só a perícia de ataque e não levava trilha,
   poder de classe, modificação nem maldição. Um combatente de NEX 99% ficava sem Fortitude e
   Reflexos treinados (sem bloqueio nem esquiva, p. 88), e o especialista batia de facão (1d6)
   numa RD 10 de corte. Agora cada classe mira uma construção (combatente aniquilador corpo a
   corpo, especialista atirador de elite com rifle, ocultista graduado), treina Fortitude e
   Reflexos e sobe os graus enquanto o aumento de grau deixa (2 + Intelecto perícias, p. 26), e
   recebe as modificações, maldições e poderes de classe que o gerador do dataset já escolhia
   (`dataset.characters.outfit`) dentro dos limites da patente.
5. **Presets equipados.** As 33 fichas dos presets tinham trilha, mas nenhum poder de classe,
   modificação ou maldição, embora os poderes venham em NEX 15, 30, 45, 50, 60, 75 e 90 e o
   agente especial leve itens amaldiçoados a partir de NEX 30 (p. 25, 29, 33, 52, 144). Cada
   ficha agora leva o que o `outfit` escolhe para ela, marcado "estimado" como o resto.

Os três primeiros mudam o simulador; o dataset, os conjuntos de Monte Carlo e os dois modelos
foram gerados de novo.

## O caso Calamidade × Carniçal Preto da Morte

Fichas impressas, antes desta ADR (300 combates, λ = 5): P(TPK) = 1,00 em 5,4 rodadas. O
Carniçal tem Defesa 38, 400 PV, RD 10 a corte, impacto e perfuração e imunidade a balístico; faz
duas garras de 4d20+25 por ação padrão, 4d10+20 de Morte cada (p. 211). Contra Defesa 12 a 23
ele nunca erra, e tira em média 92 PV de quem atacar por turno: derruba um agente por rodada
(Dante tem 43 PV, Arthur 68, Kaiser 66, Joui 156). Do outro lado:

- Arthur (rifle de caça, 5d20+10, balístico) e Kaiser (submetralhadora, 5d20+10, balístico)
  batiam na imunidade; Arthur nem alcançava Defesa 38 (precisa de 28 no dado).
- Joui (katana 1d10+5 de corte, 5d20+15) só acertava pagando Ataque Especial, e a RD 10 comia
  quase todo o dano.
- Só os rituais do Dante passavam.

O grupo tirava 30 PV do Carniçal por rodada e perdia 62. Com as cinco mudanças, o mesmo grupo
equipado tira 192 PV por rodada (a Energética converte o dano em Energia, que ignora a RD e o
Carniçal é vulnerável a Energia, p. 146 e 180) e o Carniçal cai em 2 rodadas: P(TPK) = 0,00.
Em geral um agente frágil (Arthur ou Dante) ainda cai na primeira rodada.

## Resultados

P(TPK) de 300 combates por linha, λ = 5 dos dois lados; grupos sugeridos (combatente,
combatente, ocultista, especialista):

| Grupo | Ameaça (VD) | Antes | Depois |
|---|---|---|---|
| NEX 99% | Enpap-X (180) | 0,41 | 0,00 |
| NEX 99% | Rastejador Sombrio (180) | 0,52 | 0,00 |
| NEX 99% | Carniçal Preto da Morte (200) | 0,41 | 0,00 |
| NEX 99% | Viajante (200) | 0,14 | 0,00 |
| NEX 50% | Enpap-X (180) | 1,00 | 0,99 |
| NEX 50% | Rastejador Sombrio (180) | 1,00 | 0,95 |
| NEX 50% | Carniçal Preto da Morte (200) | 1,00 | 0,83 |
| NEX 50% | Viajante (200) | 1,00 | 0,81 |
| NEX 50% | Comandante Mercenário (120) | 0,87 | 0,00 |
| NEX 50% | Enraizado (120) | 0,78 | 0,00 |
| NEX 50% | Anárquico Descontrolado (120) | 0,71 | 0,00 |
| Calamidade (preset) | Viajante (200) | 0,63 | 0,00 |
| Calamidade (preset) | Carniçal Preto da Morte (200) | 1,00 | 0,00 |

Média de P(TPK) do grupo sugerido contra cada ameaça sozinha, pela faixa do livro (VD sobre soma
de NEX: fácil 0,35–0,75, equilibrado 0,75–1,25), 100 combates por ameaça:

| NEX | Fácil antes | Fácil depois | Equilibrado antes | Equilibrado depois |
|---|---|---|---|---|
| 10% | 0,00 | 0,00 | 0,11 | 0,02 |
| 20% | 0,01 | 0,00 | 0,58 | 0,24 |
| 35% | 0,19 | 0,00 | 0,94 | 0,04 |
| 50% | 0,33 | 0,00 | 1,00 | 0,93 |
| 65% | 0,40 | 0,07 | 0,99 | 0,71 |
| 80% | 0,51 | 0,00 | 1,00 | 0,84 |
| 99% | 0,53 | 0,02 | 0,98 | 0,59 |

Modelo final (boosting, rótulo TPK) retreinado no dataset novo, contra o da ADR 0015:

| Métrica | ADR 0015 | ADR 0016 |
|---|---|---|
| ROC-AUC no teste | 0,939 | 0,936 |
| Brier no teste | 0,085 | 0,087 |
| MAE vs MC, referência | 0,078 | 0,078 |
| MAE na faixa 0,1–0,9, referência | 0,148 [0,126; 0,172] | 0,151 [0,128; 0,176] |
| MAE vs MC, VD alto como sorteado | 0,031 | 0,037 |
| MAE vs MC, VD alto perto da fronteira | 0,084 | 0,086 |
| MAE vs MC de P(morte), referência | 0,100 | 0,101 |

As diferenças cabem nos intervalos: o modelo aprende o simulador corrigido tão bem quanto
aprendia o antigo. A taxa de TPK do dataset segue em 0,26. Em 1.000 pares de preset com e sem
uma ameaça a mais, a P(TPK) do modelo novo nunca cai.

## Consequências

- Combate fácil pela régua do livro agora é fácil em todo NEX. Combate equilibrado acima de NEX
  50% continua mortal: ali só há criaturas de VD 180 para cima, que agem sozinhas com dois a
  quatro ataques de +20 ou +25 por rodada, nunca erram Defesa 20–30 e derrubam um agente por
  turno. Um grupo sugerido de NEX 50% contra o Carniçal tira 53 PV dele por rodada e perde 57;
  ele tem 400 PV e o grupo 305. As fichas conferem com o livro, e o próprio livro avisa que
  criaturas do Outro Lado serão "perigosas, mortais e, às vezes, impossíveis de vencer"
  (p. 178). Esse resto não é defeito do simulador: é a conta do livro com uma criatura sozinha
  contra quatro agentes.
- As habilidades que o simulador ainda não tem do Carniçal (Hipnose, Comando, Instinto Mortal
  com a garra extra) só o deixariam mais forte.
- O gerador do dataset segue com dois atalhos já anotados no código: no máximo uma perícia de
  resistência treinada por agente e a arma sorteada antes da trilha e dos poderes (o especialista
  nunca pega a arma tática que Ninja Urbano libera). As fichas dos presets continuam com as
  perícias estimadas de antes (Arthur sem Fortitude nem Reflexos, por exemplo).
- O ocultista conhece todos os rituais de `configs/powers.yaml` que seu círculo libera, e não os
  três de 1º círculo mais um por NEX do livro (p. 32): em NEX baixo isso o favorece.
- A impressão digital de 60 combates com λ = ∞ (`tests/rules/test_policy.py`) foi regravada: o
  Ataque Especial mudou de propósito.
- `livro/creatures.yaml` (local, ADR 0001) ganhou `aimed_shot_ignores_immunities: [ballistic]`
  no Carniçal Preto da Morte. Quem tem só a cópia antiga do arquivo continua com a imunidade
  inteira.
