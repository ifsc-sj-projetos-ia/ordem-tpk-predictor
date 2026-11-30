# 0017 — Rituais de debuff, Embaralhar e Sangue de Ferro

**Status:** proposta

## Contexto

Depois da ADR 0016, a régua do livro (p. 177: soma de VD igual à soma de NEX é equilibrado,
metade é fácil, uma vez e meia é difícil) ainda dava combates equilibrados mortais acima de
NEX 50%. O grupo sugerido (combatente, combatente, ocultista, especialista) contra uma ameaça
sozinha na faixa equilibrada perdia em 93% dos combates em NEX 50%, 71% em NEX 65%, 84% em
NEX 80% e 59% em NEX 99%. O preset Calamidade (soma de NEX 259) contra dois Carniçais Pretos
da Morte (VD 400, difícil) perdia em 65%, com alguém morto em 93%, em 3 rodadas, e o número
não mexia com o nível de jogo do mestre (λ 1 a 20, sempre ~0,65).

A pergunta era se faltava ao simulador alguma coisa que o livro dá aos agentes. Cada item foi
conferido na página:

- **Ação de defesa total, cobertura, proteger aliado.** O livro (p. 85–88) não tem ação de
  "defender-se". As reações defensivas (bloqueio, contra-ataque, esquiva) são uma por rodada
  e pedem a perícia treinada, como o simulador já faz. Cobertura (+5 na Defesa, p. 89) pede
  posição no mapa e continua de fora. Combate Defensivo (+5 na Defesa, −1d20 nos ataques,
  p. 25) fica de fora: contra +20 a +25 no ataque, +5 na Defesa quase não muda o acerto.
- **Linha de frente, preparação e fuga.** O livro não tem regra que prenda uma criatura a
  quem está adjacente: o único efeito é Ataque de Oportunidade (poder de combatente, p. 25),
  um ataque quando o ser sai do espaço adjacente, que só existe com mapa. Conjurar buffs antes
  da iniciativa e recuar dependem do mestre, não de uma regra. Ficam de fora.
- **Morrendo.** A regra (p. 88) é a do simulador: em 0 PV o agente fica inconsciente e
  morrendo, morre ao iniciar o terceiro turno assim, e primeiros socorros (Medicina DT 20) ou
  efeito específico encerram. As ameaças não atacam quem caiu, o que favorece o grupo. TPK é
  a party toda fora da luta ao mesmo tempo.
- **Fichas.** Os PV e a Defesa das fichas sugeridas saem das fórmulas do livro (combatente
  20 + Vigor e 4 + Vigor por nível, p. 25; Defesa 10 + Agilidade + proteção, p. 36). Em NEX
  50% o grupo sugerido tem Vigor 3 em todos: 86, 86, 60 e 73 PV, Defesa 26, 26, 12 e 19.
- **Itens.** O único consumível de cura é o spray cicatrizante (2d8+2 PV por uma ação padrão,
  p. 65); contra 84 de dano por turno ele não muda a conta, e fica de fora.
- **O que faltava de verdade:** rituais que enfraquecem o inimigo, o principal ritual de
  defesa do ocultista e os poderes paranormais de Transcender.

## Decisão

1. **Rituais de debuff** (`hex_rituals` em `configs/powers.yaml`, `rules/ritual_hexes.py`).
   Espirais da Perdição (Morte 1, p. 132): sem teste, o alvo sofre −1d20 nos testes de
   ataque pela cena; discente (+2 PE, 2º círculo) −2d20. Definhar (Morte 1, p. 129):
   Fortitude parcial; quem falha fica fatigado, quem passa fica vulnerável; discente (+2 PE,
   2º círculo) deixa exausto, ou fatigado se passar. As condições são as do apêndice
   (p. 310–311): fraco −1d20 em testes de Agilidade, Força e Vigor, debilitado −2d20,
   vulnerável −2 na Defesa, fatigado = fraco + vulnerável, exausto = debilitado + lento +
   vulnerável. O simulador lê "testes de Força e Agilidade" como os de ataque (Luta e
   Pontaria rolam esses atributos) e de Fortitude e Reflexos (Vigor e Agilidade).
   Entram como opção de início de turno do ocultista, pontuadas como os buffs (ADR 0012):
   dano que a party deixa de sofrer com os ataques mais fracos do alvo, mais o dano que os
   ataques da party ganham com a Defesa menor, pesados pela chance de o alvo passar no teste,
   vezes as rodadas da cena, menos o turno do próprio ocultista. O sorteio por softmax (ADR
   0013) vale aqui também. Cada inimigo recebe cada ritual uma vez por cena; criatura imune ao
   elemento do ritual não sofre o efeito; a relação entre elementos (p. 118) mexe no teste
   como nos rituais de dano.
2. **Embaralhar** (Energia 1, p. 131), como ritual de buff no próprio ocultista: três cópias
   e +6 na Defesa; cada ataque que erra leva uma cópia e 2 de Defesa. Discente (+2 PE, 2º
   círculo) cinco cópias e +10; verdadeiro (+5 PE, 3º círculo) oito e +16 (o clarão que ofusca
   quem destrói a cópia fica de fora).
3. **Transcender para Sangue de Ferro** (p. 26, 30, 34 e 116): todo agente pode trocar um
   poder de classe por um poder paranormal, sem ganhar SAN naquele NEX. Sangue de Ferro dá
   +2 PV por NEX e não tem pré-requisito. Entra por último na prioridade de cada classe, então
   o sorteio e as fichas sugeridas só o pegam quando nenhum poder de classe serve à ficha:
   especialista e ocultista a partir de NEX 45%, combatente quando os outros poderes não
   servem à arma ou à proteção dele. Efeito novo `sanity_bonus` para a SAN perdida (3, 4 ou 5
   por classe, p. 25, 29, 33). As fichas dos presets recebem o que o `outfit` escolhe, como
   na ADR 0016: 20 das 33 ganham Sangue de Ferro.
4. **Correção.** Ao fim da surpresa, o simulador devolvia a Defesa e os Reflexos guardados
   antes do desprevenido, e apagava um debuff posto no ser surpreendido antes do primeiro turno
   dele. Agora desfaz só a penalidade.

## Fica de fora

- Contenção Fantasmagórica (p. 127): o alvo fica agarrado até gastar a ação padrão para se
  soltar, e o simulador não tem a escolha de se soltar. Zerar Entropia (p. 143) só pega
  criatura no 4º círculo. Perturbação, Enfeitiçar e Controle Mental só pegam pessoas.
- Os outros poderes paranormais: Resistir a <Elemento> (o elemento é escolhido antes de se
  conhecer a ameaça), os que pedem outro poder do elemento antes (Precognição, Escapar da
  Morte, Campo Protetor) e Aprender Ritual (não ocultistas não conjuram aqui).
- O limite de rituais conhecidos (três de 1º círculo e mais um por NEX, p. 32): o ocultista
  segue conhecendo todos os rituais configurados que o círculo libera.
- O valor de Embaralhar conta o bônus inteiro pela cena, embora os erros o gastem.

## Resultados

Média de P(TPK) do grupo sugerido contra cada ameaça sozinha, pela faixa do livro (fácil
0,35–0,75 da soma de NEX, equilibrado 0,75–1,25, difícil 1,25–1,75), 100 combates por ameaça,
λ = 5 dos dois lados; entre parênteses, quantas ameaças caem na faixa:

| NEX | Fácil antes | Fácil depois | Equilibrado antes | Equilibrado depois | Difícil antes | Difícil depois |
|---|---|---|---|---|---|---|
| 10% | 0,00 (7) | 0,00 | 0,01 (8) | 0,01 | 0,34 (2) | 0,34 |
| 20% | 0,00 (8) | 0,00 | 0,24 (4) | 0,24 | 0,54 (6) | 0,54 |
| 35% | 0,00 (7) | 0,00 | 0,03 (4) | 0,02 | 1,00 (7) | 1,00 |
| 50% | 0,00 (9) | 0,00 | 0,92 (7) | 0,82 | 1,00 (8) | 1,00 |
| 65% | 0,08 (9) | 0,07 | 0,71 (11) | 0,66 | 1,00 (9) | 1,00 |
| 80% | 0,00 (9) | 0,00 | 0,84 (15) | 0,78 | 1,00 (2) | 1,00 |
| 99% | 0,03 (11) | 0,02 | 0,60 (12) | 0,54 | — | — |

Preset Calamidade, 300 combates, λ = 5:

| Ameaças | P(TPK) antes | depois | P(alguma morte) antes | depois | Rodadas (mediana) |
|---|---|---|---|---|---|
| 1 Carniçal Preto da Morte (VD 200) | 0,00 | 0,00 | 0,06 | 0,05 | 2 |
| 2 Carniçais (VD 400, difícil) | 0,65 | 0,41 | 0,89 | 0,79 | 3 |
| 2 Carniçais, mestre λ 1 | 0,66 | 0,43 | 0,89 | 0,80 | 3 |
| 2 Carniçais, mestre λ 20 | 0,65 | 0,46 | 0,92 | 0,78 | 3 |

Separando as mudanças no caso dos dois Carniçais: sem Sangue de Ferro nas fichas, o simulador
novo dá 0,65, igual ao de antes; sem Sangue de Ferro e sem os rituais de debuff e Embaralhar,
0,65 também. Toda a queda vem dos PV de Sangue de Ferro (+22 a +40 por agente). Os rituais de
debuff e Embaralhar mudam pouco contra criaturas de VD 180+: com +20 a +25 no ataque, um dado
a menos, −2 na Defesa delas ou +6 a +16 na Defesa do ocultista quase não mudam quem acerta, e
a política (corretamente) prefere o ritual de dano. Contra ameaças de VD 40–120 eles entram: o
ocultista de NEX 20% conjura Definhar contra o Assassino e o Policial de Elite.

**Modelo.** O retreino saiu junto com as ADRs 0018 e 0019, então os números abaixo não separam o
efeito desta ADR. Com tudo regerado, a taxa de TPK do treino foi de 0,26 para 0,17 e a parte da
referência entre 0,1 e 0,9 de 29% para 22%. O boosting ficou com ROC-AUC 0,935 no teste (0,936
antes), MAE 0,060 na referência (0,078) e 0,132 [0,109; 0,158] na faixa 0,1–0,9 (0,151 [0,128;
0,176]); no VD alto perto da fronteira, 0,081 (0,086). A referência ficou mais fácil, então a
queda do MAE não quer dizer só modelo melhor.

## Consequências

- Combate equilibrado acima de NEX 50% continua mortal, menos do que antes: 54% a 82% de TPK
  contra uma ameaça sozinha. O resto é a conta do livro, não falta de opção do grupo: uma
  criatura de VD 180–240 faz dois a quatro ataques de +20 a +25 por rodada contra Defesa 12 a
  30, acerta quase sempre e tira mais PV por rodada do que o grupo tira dela; o P(TPK) quase
  não mexe com o nível de jogo do mestre, porque não há escolha que salve um agente de dois
  golpes de 4d10+20. O livro avisa que criaturas do Outro Lado podem ser "perigosas, mortais e, às vezes, impossíveis de vencer" (p. 178).
- O ocultista ganha opções de início de turno; a impressão digital de 60 combates com λ = ∞
  (`tests/rules/test_policy.py`) foi regravada.
- Nenhuma feature nova: o modelo vê Sangue de Ferro nos PV do grupo e aprende os rituais novos
  pelo NEX e pela classe. O simulador mudou, então o dataset, os conjuntos de Monte Carlo, os
  dois modelos e a região de treino precisam ser gerados de novo.
