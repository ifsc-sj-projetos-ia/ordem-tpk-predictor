# 0012 — Formas de ritual, relação entre elementos e rituais de buff

**Status:** proposta

## Contexto

A ADR 0008 deu ao ocultista um ritual de dano por círculo, todos de Fortitude e só na forma
básica. Ameaças de VD 300+ têm Fortitude de 4 a 5d20+25 e passam na DT 35 de um ocultista de
NEX 99% quase sempre; na Vontade (3d20+15) falham perto de 86% das vezes. Contra Kerberos, o
ocultista de NEX 99% causava ~6 de dano por rodada, quando o livro permite ~100 com Inexistir
discente. As formas avançadas, a relação entre elementos e os rituais de buff estavam fora.

## Decisão

Tudo em `configs/powers.yaml`, com página do livro em cada número.

- **Formas.** Cada ritual pode listar `forms` (discente, verdadeiro): o custo é o da forma
  básica mais o PE extra, o NEX é o do círculo que a forma pede, e a forma muda só os campos
  que lista (p. 121). O parser vira cada forma num ritual à parte, e a escolha do ritual
  continua a mesma: o de maior dano esperado no alvo. Forma avançada só entra se o custo
  inteiro couber no limite de PE que sobra no turno; a forma básica segue liberada como
  primeiro gasto (p. 23).
- **Rituais novos de dano:** Decadência, Hemofagia, Invadir Mente (rajada mental), Paradoxo e
  Inexistir (p. 129–137). Resistência `none` (formas discentes sem teste) e `partial` com
  dano fixo menor para quem passa (Inexistir: 2d12) entram no vocabulário.
- **Elementos.** Cada ritual tem elemento e a ficha da criatura já tinha o dela. Ritual do
  elemento opressor tira 2 dados do teste de resistência da criatura; do mesmo elemento, dá
  2 (p. 118). Medo é neutro. Pessoas e ameaças genéricas não têm elemento.
- **Rituais de buff:** Arma Atroz, Aprimorar Físico, Armadura de Sangue e Ódio Incontrolável,
  formas básica e discente (p. 125, 136). Entram como opção de início de turno, pontuados
  como os buffs de cena das trilhas: dano esperado que o melhor ataque do alvo do buff ganha,
  mais o dano que a Defesa ou a RD extra evita (dividido pela party), vezes as rodadas da
  cena, menos o turno do próprio ocultista, já que custa a ação padrão. Cada membro recebe
  cada buff uma vez por cena. Ódio não vai em quem conjura rituais; o ataque extra da forma
  discente reaproveita o `extra_attack` das trilhas.

## Fica de fora

- Formas que exigem afinidade (Inexistir e Ferver Sangue verdadeiros, Arma Atroz, Aprimorar
  Físico, Armadura de Sangue e Ódio verdadeiros), porque afinidade não é modelada (ADR 0008).
- Efeitos secundários: condições (vulnerável, atordoado, debilitado), hemorragia, a cura de
  Hemofagia, o ataque corpo a corpo embutido nas formas discentes de Decadência e Hemofagia.
  Cada ritual fica como limite inferior do que o livro dá.
- Rituais que dependem de posição ou de duração longa: Eco Espiral, Fim Inevitável, Convocar
  o Algoz, Miasma Entrópico, Tentáculos de Lodo, Purgatório, a esfera móvel de Paradoxo
  discente. Distorção Temporal fica de fora porque as 3 rodadas não afetam ninguém e o valor
  dela está em preparar outros rituais.
- Áreas sem mapa: a linha de Eletrocussão discente e a esfera de Paradoxo miram só o alvo;
  as formas de "alvos escolhidos" atingem todos os inimigos sem atingir aliados.
- Arma Atroz é sustentada (1 PE por turno, um sustentado por vez, p. 120); o simulador a
  mantém pela cena sem custo.

## Consequências

- Ocultista de NEX 99% contra Kerberos: de ~6 para ~100 de dano por rodada (teste semeado em
  `tests/rules/test_high_nex_rituals.py`).
- Em 2000 encontros sorteados (semente 0), o P(TPK) cai de 0,421 para 0,405 com os rituais de
  dano e para 0,387 com os buffs. As faixas de VD/NEX da ADR 0011 e o modelo foram
  calibrados antes disso; o dataset precisa ser gerado de novo e o modelo retreinado.
- Cada turno do ocultista agora pontua os buffs: o tempo de simulação dos combates sobe ~40%.
