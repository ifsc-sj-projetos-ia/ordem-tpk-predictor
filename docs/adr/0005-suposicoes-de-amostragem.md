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
