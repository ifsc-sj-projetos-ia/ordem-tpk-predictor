# 0009 — Reações, surpresa, sanidade, cura e trilhas

**Status:** proposta

## Contexto

O ADR 0008 deixou de fora as reações defensivas, a surpresa, a sanidade, a cura e as trilhas.
Sem elas, um agente nunca esquiva, ninguém salva o aliado que está morrendo e a criatura não
abala a mente de ninguém. São regras que mudam quem cai primeiro, então pesam no P(TPK).
Este ADR registra o recorte que entra na configuração. A mecânica no simulador vem depois,
a partir desses arquivos.

## Decisão

Os números ficam em configuração, cada um com a página do livro (ADR 0001):

- **`configs/rules.yaml`**:
  - surpresa (p. 83–84, 311): o lado surpreendido age só a partir da 2ª rodada, fica
    desprevenido e não bloqueia nem esquiva. Quem está surpreso é uma entrada do encontro
    (nenhum lado, agentes ou ameaças), e o padrão é nenhum, porque o simulador não tem
    Percepção contra Furtividade;
  - condições desprevenido, indefeso, inconsciente e machucado (p. 310–311);
  - reações defensivas (p. 88): bloqueio, contra-ataque e esquiva, uma por rodada, cada uma
    com a perícia treinada que exige;
  - primeiros socorros (p. 46): Medicina DT 20, +5 por estabilização anterior na cena,
    ação padrão, kit ou –5.
- **`configs/sanity.yaml`**: dano mental tira SAN; Presença Perturbadora (p. 180) no início do
  combate, com a regra de várias criaturas; perturbado, enlouquecendo e insano (p. 88).
  O agente insano sai da luta como um morto. Também ficam lá Acalmar (p. 44) e o custo em
  SAN de conjurar (p. 121).
- **`configs/powers.yaml`**: um ritual de cura por círculo (p. 126, 142). O livro não tem
  ritual de cura de 3º e 4º círculo, então esses usam a forma avançada mais forte que só
  pede o círculo (Transfusão Vital discente e verdadeira).
- **`configs/trails.yaml`**: as 15 trilhas das três classes, cada poder de NEX 10, 40, 65 e
  99% com efeitos tipados de um vocabulário curto, listado no topo do arquivo. Poder que não
  muda a conta do combate fica com `modeled: false` e uma linha dizendo por quê. Os rituais
  que as trilhas dão (Amaldiçoar Arma e os de Medo) ficam no mesmo arquivo.

## Leituras do livro que precisaram de escolha

- Cura de PV acorda o inconsciente, mas não encerra **morrendo** (p. 88). Só primeiros
  socorros ou efeito específico encerram. Seguimos o texto ao pé da letra.
- **Surpresa** tira bloqueio e esquiva (p. 85 diz que essas reações são a exceção). As outras
  reações continuam valendo.
- Reações sem limite de rodada no texto (Revidar, Duro de Matar, Abraçar a Dor) são limitadas
  só pelos PE (p. 85).
- **Dano paranormal** quer dizer os tipos dos elementos (Sangue, Morte, Conhecimento,
  Energia, Medo). O resto, inclusive mental, conta como não paranormal.
- **Presença Perturbadora** é resolvida uma vez por agente, antes da 1ª rodada. Pessoas e
  animais não a têm.
- **Ataque Furtivo** só dispara contra alvo desprevenido, porque não há flanco sem mapa.
- **Discurso Motivador** soma dado em Luta, Pontaria e nos testes de resistência, já que
  são perícias.
- **Reanimação** devolve o aliado com 1 PV (o livro não diz quanto). Não vale para quem caiu
  por dano massivo.
- **Equipe de Trauma** pode encerrar enlouquecendo, porque é uma condição negativa.
- O alcance dos poderes (curto, médio, adjacente) é ignorado: todo aliado e todo inimigo
  estão ao alcance.

## Fica de fora

- **Posicionamento, cobertura, flanco, camuflagem e terreno** (p. 89–90). Não há mapa, então
  ações de movimento extras (Estrategista, Iniciativa Aprimorada) não valem nada.
- **Manobras** (derrubar, empurrar, desarmar): Força Opressora e Disparo Impactante.
- **Poderes sociais e de investigação**: Negociador (exceto Discurso Motivador), Técnico,
  Gatuno, Sombra Fugaz, Eloquência.
- Mais rituais conhecidos (Saber Ampliado, Grimório), Anular Ritual (as ameaças não conjuram)
  e Conhecendo o Medo (as ameaças não têm SAN no simulador).
- Afinidade com elemento, e por isso Cicatrização verdadeira.
- Efeito de insanidade de perturbado, que é só interpretação.
- Itens de cura (cicatrizante) e os poderes de classe fora das trilhas, que continuam no
  recorte do ADR 0008.

## Consequências

- Esquiva e bloqueio sobem a sobrevivência de quem treinou Reflexos ou Fortitude.
  Combatentes ganham mais, e a diferença entre as classes deve crescer.
- A SAN vira uma segunda barra de vida. Criaturas de VD alto podem tirar agentes de NEX
  baixo da luta sem dano físico, e o ocultista que conjura muito arrisca a própria mente.
- Médico de Campo e os rituais de cura viram ações que competem com atacar. A política do
  simulador precisa decidir quando curar.
- As ameaças genéricas (ADR 0004) não têm Presença Perturbadora. Elas vão precisar de uma
  ajustada das fichas reais, ou o encontro genérico subestima a perda de SAN.

## Reações e surpresa no simulador

Entraram primeiro, em `rules/reactions.py`. A política é fixa: cada opção vale o dano esperado
que evita (esquiva, bloqueio) ou que causa (contra-ataque), e o alvo escolhe a maior. Antes da
rolagem ele compara esquiva, bloqueio (só contra corpo a corpo) e não reagir; não reagir vale
o contra-ataque que a reação guardada pode render se o ataque corpo a corpo errar.

- Só reage quem tem a perícia treinada. As fichas das ameaças não dizem quais perícias são
  treinadas (o bônus de Fortitude mistura grau e outras coisas, e não há Luta), então, na
  prática, só os agentes reagem.
- O bloqueio tira o bônus de Fortitude do dano já reduzido pelas resistências do alvo.
- A surpresa é entrada do encontro (`surprise` na API, padrão nenhum). O sorteio do dataset
  surpreende um dos lados em 10% dos encontros, mas o modelo ainda não tem essa coluna: ela
  entra quando o dataset for gerado de novo e o modelo retreinado.
- O sorteio de agentes agora treina Fortitude ou Reflexos (um dos dois, nunca os dois), e a
  ficha aceita grau em Reflexos.

## Sanidade, cura e reações de trilha no simulador

Entraram depois das reações defensivas. Os números vêm de `configs/sanity.yaml`, de
`first_aid` em `configs/rules.yaml`, de `healing_rituals` em `configs/powers.yaml` e dos
efeitos de `configs/trails.yaml`. O catálogo recusa um valor que o simulador não joga
(`reduces: hit_points`, `when: each_round`...) em vez de ignorá-lo.

- **SAN.** Todo agente começa com a SAN cheia da classe e do NEX. Antes da 1ª rodada, cada
  um resolve a Presença Perturbadora da criatura de maior VD, com +1d6 por criatura a mais
  que tenha presença. Mente Sã soma +5 no teste; Inabalável tira 10 do dano mental e não
  toma nada quando passa. Ataques com parte mental (dois no bestiário) tiram essa parte da
  SAN, não dos PV.
- **Enlouquecendo e insano.** Em SAN 0 o agente segue agindo; no começo do 3º turno assim
  fica insano (`Status.INSANE`) e sai da luta.
- **TPK agora conta o insano.** O rótulo `tpk` continua sendo "nenhum agente de pé", e de pé
  quer dizer ativo. Insano não é ativo, então uma party toda insana, ou parte morta e parte
  insana, é TPK. `any_agent_death` não muda: insano não é morte. Em 2000 encontros
  sorteados só 7 de cerca de 6700 agentes terminaram insanos, porque as lutas duram umas
  três rodadas e as reservas de SAN são grandes.
- **Custo de conjurar.** Todo ritual que o agente conjura (de dano, de cura, de reforço
  como os do ADR 0012, ou Amaldiçoar Arma) testa Ocultismo contra 20 + o PE total da forma
  conjurada (discente e verdadeira incluem o PE extra); falhar tira o PE em SAN, e falhar por 5 ou mais tira 1 de SAN
  máxima. O ocultista é sempre treinado em Ocultismo e Vontade (p. 33), mesmo que a ficha
  não diga. Rituais de Medo nunca são conjurados, já que as criaturas são imunes.
- **Cuidado no turno.** Antes de agir, o agente compara o ataque que planejou com cada
  opção de cuidado, todas em PV esperados, e fica com a maior (`best_option`): primeiros
  socorros num aliado morrendo, ritual de cura, Paramédico, Acalmar, Equipe de Trauma e
  Reanimação. Trazer um aliado de volta vale 3 turnos do dano esperado dele
  (`fight_worth`), vezes a chance de dar certo. Curar vale os PV que faltam, e acordar um
  agente morrendo vale os turnos que ele ainda age. Transfusão Vital só pontua quando acorda
  alguém, porque o conjurador paga os mesmos PV que o alvo recebe.
- **Cura não encerra morrendo.** Como manda a leitura acima, curar PV acorda o agente
  morrendo, que volta a agir mas segue contando turnos e morre no 3º. Só primeiros socorros
  ou Reanimação encerram morrendo. Inquebrável age morrendo do mesmo jeito. Nos dois casos o
  agente continua caído para o TPK e para os alvos das ameaças.
- **Reações de trilha.** Cai Dentro puxa o ataque de uma ameaça para quem provoca quando o
  dano evitado no aliado (contando o aliado que cairia) vale mais que o PE; quem passa no
  teste fica imune na cena. Duro de Matar e Abraçar a Dor dividem um golpe por dois.
  Inspirar Confiança faz um aliado repetir um ataque que errou. Todas pagam PE fora do turno,
  sem o limite por turno, e cada PE vale 1 PV na conta.
- **Sorteio.** O Médico de Campo sempre tem Medicina treinada (p. 31), e a ficha de um
  Médico de Campo sem Medicina vira problema de legalidade. Fora dele, Medicina sai com 10%
  (combatente), 40% (especialista) ou 20% (ocultista), sorteada depois da trilha para não
  mudar os sorteios anteriores. A ficha passou a aceitar Vontade, Medicina, Ocultismo e
  Diplomacia.

Atalhos, cada um com `shortcut:` no código:

- Só quem é treinado em Medicina carrega o kit; os outros fazem primeiros socorros com –5.
- Inspirar Confiança só repete testes de ataque, não resistências nem primeiros socorros.
- As ameaças genéricas (ADR 0004) não têm Presença Perturbadora, então o encontro genérico
  não perde SAN no começo.
- O sorteio não treina Diplomacia, então Acalmar só aparece em fichas montadas à mão.

O dataset e o modelo ainda não viram nada disso: tudo entra quando o dataset for gerado de
novo e o modelo retreinado.
