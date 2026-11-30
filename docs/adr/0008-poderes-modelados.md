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
- **Poderes de classe com número de combate** (bloco `class_powers`, p. 25–26, 29–30, 33–34),
  com os efeitos no mesmo vocabulário das trilhas (`configs/trails.yaml`): Golpe Pesado, Tiro
  Certeiro (só arco e besta, as "armas de disparo"), Segurar o Gatilho (até três ataques extras
  de 2, 4 e 6 PE, sem parar no erro), Proteção Pesada, Reflexos Defensivos, Tanque de Guerra e
  Armamento Pesado; Balística Avançada e Ninja Urbano; Ritual Potente e Especialista em
  Elemento (+2 na DT de todos os rituais: os rituais já têm elemento, mas a DT do agente é um
  número só; atalho até a DT ser por ritual). Um
  poder a cada 15% de NEX até 90%, mais um no NEX 50% pela Versatilidade. O sorteio pega os
  poderes na ordem da config, pulando os que falham no pré-requisito ou não servem para a arma
  e a proteção do agente; a ficha lista os que quiser em `powers`.
- **Armas pesadas** (p. 57): bazuca, lança-chamas e metralhadora, só com Armamento Pesado. O
  simulador não conta foguetes, a área da bazuca e do lança-chamas nem a regra de Força 4 da
  metralhadora.
- **Itens amaldiçoados** (bloco `curses`, p. 144–147), a partir de agente especial: Energética
  (2 PE por ataque, +5 no teste, ignora RD, dano vira Energia), Vibrante (Ataque Extra, ou −1 PE
  nele), Predadora (margem dobra antes de aumentar) e Lancinante (+1d8 de Sangue que multiplica)
  na arma; Cinética e Letárgica (só o +2 de Defesa) na proteção; Defesa, Vitalidade, Destreza,
  Pujança, Disposição, Esforço Adicional e Potência num acessório de categoria I. A primeira
  maldição sobe a categoria em II, as seguintes em I, e um item não junta elementos opressores.
  O sorteio põe as maldições de arma antes das modificações e enche o acessório com o que a
  patente deixa. Antielemento (+4d8 por 2 PE contra criatura do elemento escolhido, p. 145)
  vale só na ficha: o sorteio monta a party antes das ameaças. Ficam de fora o preço em
  Sanidade de cada elemento e as maldições sem número de combate num simulador sem mapa.

## Como o simulador usa os poderes

- **PE por combate:** cada agente começa o combate com o máximo de PE da classe (inicial +
  Presença, mais por nível + Presença). Gasta no máximo uma habilidade por turno.
- **Ataque Especial:** cada +5 do passo vai no teste ou no dano, como o livro deixa (p. 24).
  O combatente compara toda divisão de todo passo que pode pagar, já contando as técnicas e
  maldições que o ataque compraria (o +5 da Energética, por exemplo), e paga a de maior dano
  esperado; se nenhuma rende mais que o ataque sem passo, guarda o PE. O passo mais barato
  sempre pode, mesmo acima do limite de PE do turno (p. 23). Até a ADR 0016 o passo ia todo
  num lado só e era escolhido sem a Energética, e um combatente de NEX 50% contra Defesa 38
  guardava o PE e nunca acertava.
- **Rituais:** com PE, o ocultista conjura o ritual de maior dano esperado no alvo (empate vai
  ao círculo maior), contando um sustentado como três golpes (a conjuração e os dois turnos que
  o alvo precisa, no mínimo, para passar dois testes seguidos). Ataca com a arma quando ela
  rende mais que qualquer ritual. Não conjura um segundo sustentado enquanto mantém um, e só
  conjura Deflagração de Energia quando não resta aliado de pé, já que não há mapa para tirar
  os aliados da área.
- **Ferver Sangue** volta a causar dano no início de cada turno do alvo enquanto o conjurador
  ativo paga 1 PE; o simulador cobra esse PE no turno do alvo, não no do conjurador, e fora do
  limite de PE do turno.
- **Perito** não entra: o livro o proíbe em Luta e Pontaria, e os agentes não fazem testes de
  resistência contra as ameaças no simulador.

## Fica de fora

- Trilhas de todas as classes.
- Os demais poderes de combatente, especialista e ocultista (Combater com Duas Armas, Mestre em
  Elemento, Ritual Predileto, Fluxo de Poder, Transcender etc.), e as habilidades Eclético e
  Engenhosidade.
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
