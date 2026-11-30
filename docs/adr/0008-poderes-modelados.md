# 0008 — Poderes modelados

**Status:** proposta

## Contexto

Com PV, PE e SAN por NEX e o ataque especial, o simulador já fazia o agente crescer, mas só
em números de ficha. O ocultista não tinha nenhum ataque que fosse dele, e o especialista não
tinha poder nenhum. Para o NEX pesar no combate como pesa na mesa, o simulador precisa de um
recorte dos poderes de classe, dos itens modificados e dos rituais. O livro tem dezenas de
poderes, e quase todos dependem de escolha do jogador, de mapa ou de cena fora do combate.

## Decisão

`configs/powers.yaml` guarda só números e ids, cada um com a página do livro (ADR 0001). Ele
modela:

- **Limite de PE por turno** (p. 23): de 1 em NEX 5% a 20 em NEX 99%. Uma habilidade no custo
  mínimo sempre pode ser usada, mesmo acima do limite.
- **Perito**, do especialista (p. 28–29): 2 PE por +1d6 até 5 PE por +1d12. O livro proíbe Luta
  e Pontaria como perícias do Perito, então ele **não** entra em teste de ataque. Fica a tabela,
  com `excluded_skills`, para testes de resistência.
- **Proteção Pesada**, poder do combatente (p. 25): proficiência em proteção pesada a partir
  de NEX 30%.
- **Modificações de arma** (p. 60–61), só as que mexem em ataque, dano ou crítico: certeira,
  cruel, perigosa, alongada, calibre grosso, mira laser e as munições dum dum e explosiva.
- **Modificações de proteção** (p. 62): reforçada (+2 Defesa) e blindada (RD 5, só pesada).
- **Rituais do ocultista**: o círculo que cada NEX libera (p. 32–33), o custo em PE por círculo
  (p. 119), a DT (10 + limite de PE + Presença, p. 78 e 121) e um ritual de dano direto por
  círculo, na forma básica:
  - 1º Eletrocussão (3d6, curto, p. 131);
  - 2º Descarnar (6d8, toque, p. 129);
  - 3º Ferver Sangue (4d8 ao conjurar e a cada turno do alvo, sustentado, p. 132);
  - 4º Deflagração de Energia (3d10 × 10 em área, atinge aliados, ação completa, p. 129).

  Ritual de dano não tem teste de ataque: acerta, e o alvo faz Fortitude para sofrer metade.

## Fica de fora

- Trilhas de todas as classes.
- Os demais poderes de combatente, especialista e ocultista, inclusive os que dariam bônus em
  combate (Reflexos Defensivos, Golpe Pesado, Tiro Certeiro, Especialista em Elemento etc.), e
  as habilidades Eclético e Engenhosidade.
- Poderes paranormais e afinidade.
- Formas discente e verdadeira dos rituais, os outros rituais e os efeitos secundários dos
  escolhidos (vulnerável, hemorragia, fraco, itens quebrados).
- O custo em Sanidade de conjurar (teste de Ocultismo) e a concentração com proteção vestida;
  o simulador desconta só PE.
- Relação entre elementos (bônus no teste de resistência da criatura).
- Modificações sem efeito em ataque, dano ou Defesa (discreta, tática, compensador, ferrolho
  automático, mira telescópica, silenciador, visão de calor, antibombas).
- Origens que alteram o limite de PE.

## Consequências

- O ocultista passa a ter dano próprio, e o especialista continua sem poder de ataque, como no
  livro. Isso deve abrir diferença entre as classes no dataset.
- Deflagração de Energia atinge a própria party. Um ocultista de NEX 85%+ que a use sem
  critério pode causar TPK sozinho, então a política de uso do simulador precisa de regra.
- Ferver Sangue rende muito mais que o dano de uma conjuração se o simulador modelar o custo
  de sustentar. Se não modelar, o 3º círculo fica mais fraco que o 2º.
