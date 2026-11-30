# 0011 — Sorteio pela fronteira, fichas variadas e ameaças aproximadas

**Status:** proposta

## Contexto

Com os poderes de classe (ADR 0008) o agente de NEX alto ficou bem mais forte, e as faixas de
razão VD/NEX por NEX da ADR 0005, calibradas quando o simulador não tinha poderes, deixaram de
cobrir a fronteira de decisão: no dataset de 50 mil combates com o sorteio antigo a taxa de
TPK caiu para 0,16 no geral, de 0,34 em NEX médio até 10% a 0,06 em NEX 90-99%. Quase metade
dos encontros (48%) ficava longe da fronteira.

As 22 ameaças de VD 180 a 400 (ADR 0007) ficavam fora do treino só porque o sorteador nunca
as escolhia e as faixas por NEX tornavam impossível escolhê-las. O simulador, porém, lê a ficha
da ameaça (PV, Defesa, ataques, dano), não o VD, e as features mais fortes do modelo também.
Todo encontro com elas caía fora da região de treino e a calculadora mostrava só o Monte Carlo.

## Decisão

Tudo em `configs/encounters.yaml`; nada muda na regra do livro.

### Ameaças aproximadas entram no sorteio

`calculator_only_threats` vira `approximated_threats`: as mesmas 22 ameaças, cada uma com o
motivo (a habilidade especial que o simulador não tem ou só aproxima). Elas passam a ser
sorteadas como qualquer outra; a lista serve para a interface avisar que, para essas fichas,
o número é de uma simulação simplificada. `excluded_threats` (ADR 0003 e 0007) continua fora.

### Sorteio pela fronteira, pela física do combate

O orçamento de VD continua vindo de uma razão VD/NEX, agora numa faixa larga única,
[0,05; 1,5], para qualquer NEX. Quem decide se o encontro fica é a física: com as features de
dano esperado por rodada (com poderes e rituais),

x = log(rodadas para as ameaças derrubarem o grupo / rodadas para o grupo derrubar as ameaças).

Se |x| ≤ 1,5 o encontro sempre fica; fora disso fica com probabilidade 0,2, para o modelo ver
também as caudas. Medido no dataset de 50 mil combates com o catálogo real: 12% das linhas
estão fora da faixa, a taxa de TPK é 0,54 no geral e, por NEX médio, 0,22 (5-10%), 0,39
(15-20%), 0,49 (25-30%), 0,54 (35-40%), 0,59 (45-50%), 0,57 (55-60%), 0,61 (65-70%), 0,61
(75-80%), 0,60 (85-90%) e 0,60 (95-99%). 12,7% dos encontros têm uma ameaça de VD ≥ 180.

O P(TPK) não é 0,5 em x = 0: fica perto de 0,9 em x entre −0,75 e 0 e de 0,4 entre 0 e 0,75.
Para as ameaças de VD ≥ 180 a fronteira está ainda mais para a direita (0,94 em
|x| ≤ 0,25), e quase todo encontro com elas é TPK certo. O dano esperado médio subestima a
ameaça única e grande, que derruba um agente por vez.

### Fichas variadas (randomização de domínio)

Em 40% dos encontros do dataset de treino as fichas das ameaças sorteadas mudam: PV × U(0,6;
1,6), Defesa ± 3, bônus de ataque ± 3, dano × U(0,7; 1,5) e ataques por ação ± 1, nunca abaixo
de 1 PV, Defesa 0, bônus 0, um ataque e um dado de dano. O VD fica o impresso. Assim o mesmo VD
aparece com fichas diferentes e o modelo aprende o desfecho pela ficha, não pelo rótulo. A
variação vem da semente do encontro (reproduzível) e só existe no gerador de dataset: o
conjunto de referência Monte Carlo e o conjunto de VD alto usam as fichas impressas.

### Ocultista foca Presença

A DT dos rituais é 10 + limite de PE + Presença (livro p. 121, `configs/powers.yaml`). O
ocultista que foca um atributo (`attack_attribute_focus_probability`) passa a focar Presença
em vez de Força ou Agilidade (`focus_attribute_by_class`), com os mesmos limites de criação
(3) e de aumento (5). A ficha sugerida pela API para o ocultista também começa por Presença.

## Consequências

- Os números desta ADR (taxas de TPK, caudas, fronteira) são do simulador da ADR 0008, antes
  das reações, da surpresa e das trilhas (ADR 0009); o piloto do retreino final os confere.

- As faixas por NEX da ADR 0005 saem; o resto daquela ADR (patente, foco de ataque) segue.
- A taxa de TPK do dataset sobe de 0,16 para 0,54, e as métricas de teste não são comparáveis
  com as anteriores: o teste agora concentra encontros perto da fronteira, onde errar é mais
  fácil. A comparação justa é contra os conjuntos Monte Carlo (relatório, seção de resultados).
- Encontros com ameaças de VD 180 a 400 entram na região de treino; o aviso de "fora do treino"
  deixa de disparar só por elas. O aviso de ficha aproximada é outro, a cargo da interface.
- O dataset deixa de guardar o VD como o único sinal de dificuldade da ameaça; o modelo passa a
  ser uma função das fichas.
- Mudou o simulador, um novo piloto confere a faixa de razão e a probabilidade das caudas.
