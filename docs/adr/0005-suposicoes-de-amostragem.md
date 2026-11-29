# 0005 — Suposições do sorteio de encontros

**Status:** aceita (29/11/2026)

## Contexto

O gerador de dataset sorteia agentes e encontros, mas o livro deixa algumas escolhas ao grupo e
ao mestre. As que mudam a força do grupo ficam registradas aqui, com o valor em
`configs/encounters.yaml` (seção `sampling:`).

## Decisão

### Patente a partir do NEX

A patente limita quantos itens de cada categoria (I a IV) o agente leva por missão; categoria 0
é livre (livro p. 52, Tabela 3.1). O livro liga a patente a pontos de prestígio (PP), não ao
NEX. Supomos:

- uma missão por nível de NEX (o grupo sobe de NEX a cada missão concluída, livro p. 170);
- 10 PP por missão (caso resolvido, sem pistas extras, livro p. 52).

Assim o nível k de NEX (NEX 5% = nível 0) tem 10k PP: recruta até NEX 10%, operador a partir
de 15% (20 PP), agente especial a partir de 30% (50 PP), oficial de operações a partir de 55%
(100 PP). Agente de elite (200 PP) não é alcançado até NEX 99%. A tabela vai em
`item_limits_by_nex`, e a arma sorteada só pode ser de uma categoria com vaga na patente.

A proteção leve (categoria I) não entra na conta: toda patente da tabela libera ao menos dois
itens de categoria I, então arma e proteção sempre cabem juntas.

### Atributo de ataque primeiro

Gastar todos os pontos de atributo ao acaso gerava agentes bem mais fracos que os de jogadores
reais. Com probabilidade `attack_attribute_focus_probability` (0,8), o agente escolhe Força ou
Agilidade como atributo de ataque, leva esse atributo ao máximo de criação (3) e depois sobe
ele primeiro nos aumentos de NEX 20/50/80/95 até 5 (livro p. 13-14 e p. 26); o resto vai ao
acaso. Quem foca nunca reduz a 0 o atributo de ataque. Toda ficha continua legal.

### Faixa de razão VD/NEX por NEX

Com uma faixa única de razão (soma de VD / soma de NEX, livro p. 177) em [0,25; 2,25] e NEX até
50%, um piloto de 20 mil combates com o catálogo real deu taxa de TPK de 0,24 em NEX médio
até 10%, 0,59 em 10-20%, 0,74 em 20-30%, 0,80 em 30-40% e 0,85 em 40-50%. Na mesma razão o
encontro fica mais letal conforme o NEX sobe: o simulador não tem poderes de classe, rituais
nem reações, e os agentes ficam atrás das ameaças. A razão 1,0-1,25 ("equilibrado" no livro)
dava 25% de TPK em NEX até 10% e 100% em 40-50%.

Mantivemos NEX até 50% e trocamos a faixa única por uma faixa por degrau de NEX médio do grupo
(`challenge_ratio_by_nex`), calibrada no piloto para que cada degrau cubra a fronteira de
decisão: [0,75; 2,75] a partir de 5%, [0,3; 1,4] de 15%, [0,25; 1,1] de 25%, [0,2; 1,0] de
35% e [0,2; 0,9] de 45%. Reduzir o NEX máximo não resolveria: o desvio já aparece entre NEX
10% e 20%. Num piloto de 50 mil combates a taxa de TPK por faixa de NEX médio ficou entre 0,38
e 0,44 (0,46-0,51 com as ameaças genéricas).

Consequências:

- A razão do encontro deixa de ser independente do NEX no dataset; o modelo precisa aprender
  essa interação, e a regra do livro (só a razão) vira uma linha de base mais fraca, o que é
  justamente o que o projeto quer medir.
- Mudou o simulador ou o catálogo, a calibração precisa ser refeita com um novo piloto.
- Um orçamento de VD abaixo da ameaça mais barata agora sorteia de novo grupo e razão (até 100
  tentativas) em vez de forçar uma ameaça de VD 10, que distorcia a razão realizada.
