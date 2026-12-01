# Data card: encontros simulados

Dataset de treino do ordem-tpk-predictor (RF16). Não existe dado de mesa real: cada linha é
um combate jogado pelo simulador de regras de `src/ordem_tpk/rules`, sorteado por
`src/ordem_tpk/dataset`. Os números abaixo vêm do dataset de 50.000 combates gerado com o
catálogo real de ameaças (`make data`, semente 0) e do conjunto de referência Monte Carlo
(`make reference`, semente 1), com o simulador completo das ADRs 0008 a 0019: poderes, trilhas,
maldições, rituais (os de debuff também), reações, surpresa, Sanidade, cura, a política de
decisão por softmax e o estilo do mestre.

Tamanhos e tempos desta rodada (12 núcleos, catálogo real):

| Conjunto | Alvo | Tamanho | Tempo |
|---|---|---|---|
| Treino | `make data` | 50.000 combates | 10 min |
| Referência | `make reference` | 300 encontros × 500 simulações | 3,5 min |
| VD alto | `make high-vd` | 200 + 1.000 encontros × 1.000 simulações | 24 min |
| Treino genérico | `make data-generic` | 50.000 combates | 13 min |
| Referência genérica | `make reference-generic` | 300 × 500 | 4,5 min |

## O que é cada linha

Um combate entre uma party de 1 a 5 agentes e de 1 a 12 ameaças, do primeiro turno até um
lado inteiro cair ou 100 rodadas passarem. O limite pegou 19 dos 50.000 combates, todos com
agentes de NEX 55% a 99% que não conseguiam derrubar a última ameaça (gravados como não TPK).
As 29 features são calculadas **antes** do combate (`src/ordem_tpk/dataset/schema.py`); nada
medido durante a luta vira feature.

| Grupo | Features |
|---|---|
| Party | `party_size`, `nex_mean`, `nex_min`, `nex_sum`, contagem por classe, PV total e mínimo, Defesa média |
| Ameaças | `threat_count`, soma e máximo de VD, PV total, maior Defesa (ADR 0015) |
| Cruzadas (engenheiradas) | dano esperado por rodada de cada lado contra a Defesa e a RD do outro (o do grupo, contra a ameaça que ele menos fere), razão VD/NEX do livro (p. 177), rodadas para cada lado derrubar o outro (o grupo com o dano dos turnos prévios de quem ainda está de pé, as ameaças derrubando primeiro o agente de menos PV, ADR 0018) |
| Nível de jogo (ADR 0013) | `party_tactics` e `gm_tactics`: o λ do softmax com que agentes e mestre escolhem, sorteado por encontro (log-uniforme em [1, 20]; 10% dos encontros com os dois em ∞, gravado como 50) |
| Estilo do mestre (ADR 0019) | `gm_mercy`: quanto o mestre poupa os agentes ao escolher o alvo, de 0 a 1. Fora das mesas em ∞, 10% dos encontros têm o mestre aleatório (`gm_tactics` = 0, piedade 0) e os outros sorteiam a piedade de uma Beta(2, 2); nas mesas em ∞ fica em 0 |

## Rótulos

- `tpk`: todos os agentes caídos (morrendo ou mortos) ao mesmo tempo. Evento 0/1 de **um**
  combate.
- `any_agent_death`: pelo menos um agente morreu (um TPK conta como morte). Também 0/1.

O modelo aprende a probabilidade a partir desses eventos 0/1, então cada rótulo isolado é
ruidoso. Para medir o erro contra a probabilidade "verdadeira" do simulador existe o conjunto
de referência: 300 encontros novos (outra semente), cada um simulado 500 vezes, com
`p_tpk_mc` e `p_any_death_mc`. O erro-padrão binomial de cada probabilidade de referência é
no máximo √(0,25/500) ≈ 0,022. O RF14 pede N ≥ 5.000 por encontro; com 500 o gabarito
ainda tem esse ruído de até ±4,4 pontos (IC 95%), e parte do "erro" medido é ruído dele.

## Como os encontros são sorteados

Configuração em `configs/encounters.yaml` (seção `sampling:`), suposições nas ADRs 0005 e 0011.

1. **Tamanho da party**: pesos 1:2:4:4:2 para 1 a 5 agentes (3-4 é a mesa comum).
2. **NEX**: um NEX comum sorteado entre 5% e 99% (a tabela inteira); cada agente tem 20% de
   chance de ficar um nível acima ou abaixo.
3. **Fichas legais**: atributos e graus pelas regras de criação (`configs/rules.yaml`), com
   80% de chance de o agente focar um atributo: Força ou Agilidade (ataque) para combatente e
   especialista, Presença (DT dos rituais) para o ocultista. Arma entre as 3 melhores para o
   atributo de ataque, com as modificações que cabem na patente; proteção (pesada para o
   combatente a partir de NEX 30%) para 80% dos combatentes e 50% dos especialistas. Ataque
   Especial e rituais (dano, formas, elementos e buffs) seguem as ADRs 0008 e 0012.
4. **Patente a partir do NEX** (suposição, ADR 0005): uma missão por nível de NEX a 11 PP
   cada, com agente de elite em NEX 99%. Isso limita os itens por categoria da arma, das
   maldições e do acessório.
5. **Trilha, perícias e itens**: a partir do NEX 10% cada agente tem uma trilha da classe,
   sorteada entre as que o simulador modela (ADR 0009). Fortitude ou Reflexos (para bloquear e
   esquivar) treinados com 100% de chance no combatente, 50% no especialista e 30% no
   ocultista; Medicina (primeiros socorros) com 10%, 40% e 20%, e sempre para a trilha que
   precisa dela. Os graus sobem no NEX 35% e 70% enquanto couberem. A partir do NEX 30% entram
   as maldições de arma e do acessório que cabem no limite de itens da patente, e os poderes de
   classe seguem uma ordem fixa de prioridade, um por escolha alcançada, sem sorteio.
6. **Orçamento de VD**: uma razão VD/NEX sorteada uniforme em [0,05; 1,5], para qualquer NEX.
7. **Ameaças**: sorteadas com reposição entre as que cabem no orçamento restante, até 12. Ficam
   de fora as 17 ameaças que um combate só de ataques não representa (`excluded_threats`, ADRs
   0003 e 0007). Sobram 50, de VD 10 a 400; 22 delas (VD 180 a 400, `approximated_threats`)
   têm habilidades especiais que o simulador só aproxima.
8. **Fichas variadas**: em 40% dos encontros as fichas das ameaças sorteadas mudam (PV ×
   U(0,6; 1,6), Defesa ± 3, bônus de ataque ± 3, dano × U(0,7; 1,5), ataques por ação ± 1; o VD
   fica o impresso). Só no dataset de treino; a referência usa as fichas impressas (ADR 0011).
9. **Sorteio pela fronteira**: com x = log(rodadas para as ameaças derrubarem o grupo ÷ rodadas
   para o grupo derrubar as ameaças), calculado com o dano esperado por rodada das features, o
   encontro fica sempre que |x| ≤ 1,5 e com probabilidade 0,2 fora disso; senão sorteia de novo
   (ADR 0011). 30% das linhas ficam fora da faixa, para o modelo ver as caudas: com as rodadas
   do turno prévio (ADR 0018) a razão ficou mais espalhada, e a faixa não mudou.
10. **Surpresa**: 5% dos encontros começam com a party surpreendida e 5% com as ameaças
    (ADR 0009). O lado surpreendido é feature (`party_surprised`, `threats_surprised`, ADR 0014).
11. **Nível de jogo**: λ dos agentes e λ do mestre sorteados separados, log-uniformes em
    [1, 20]; em 10% dos encontros os dois jogam o ótimo (λ = ∞, gravado como 50). O sorteio é
    por encontro, então o `p_tpk_mc` da referência fica condicionado aos dois valores (ADR 0013).
12. **Estilo do mestre** (ADR 0019): fora das mesas em ∞, 10% dos encontros têm o mestre
    aleatório (λ do mestre 0, piedade 0) e os outros sorteiam a piedade de uma Beta(2, 2). Na
    rodada, 9% dos encontros ficaram com o mestre aleatório e a piedade média dos outros foi
    0,50.

## Tamanho e faixas

- 50.000 combates, nenhum com vetor de features repetido. O split agrupa linhas iguais
  para não vazar (RNF09).
- Tamanho da party: 1 (7%), 2 (16%), 3 (32%), 4 (31%), 5 (15%).
- Ameaças por encontro: 1 a 12 (mediana 3). VD da maior ameaça: 10 a 400, 89% entre 20 e 200;
  12,7% dos encontros têm uma ameaça de VD ≥ 180.
- Razão VD/NEX realizada: 0,03 a 1,49 (mediana 0,95).
- Rodadas por combate: 1 a 100 (mediana 3).

## Balanceamento das classes por faixa de NEX

| NEX médio | Combates | Taxa de TPK | Taxa de morte | Razão (mín.–mediana–máx.) |
|---|---|---|---|---|
| 5–10% | 3.000 | 0,12 | 0,23 | 0,17–1,00–1,45 |
| 15–20% | 5.595 | 0,20 | 0,33 | 0,10–1,00–1,47 |
| 25–30% | 5.843 | 0,22 | 0,35 | 0,06–0,95–1,48 |
| 35–40% | 5.946 | 0,19 | 0,30 | 0,05–0,95–1,49 |
| 45–50% | 5.600 | 0,19 | 0,30 | 0,04–0,93–1,49 |
| 55–60% | 4.967 | 0,15 | 0,26 | 0,03–0,95–1,49 |
| 65–70% | 4.860 | 0,15 | 0,25 | 0,03–0,92–1,49 |
| 75–80% | 4.934 | 0,16 | 0,24 | 0,03–0,92–1,49 |
| 85–90% | 4.538 | 0,16 | 0,20 | 0,03–0,93–1,49 |
| 95–99% | 4.717 | 0,16 | 0,20 | 0,03–0,94–1,49 |
| Total | 50.000 | 0,17 | 0,27 | |

O desbalanceamento é tratado no sorteio, não com pesos: o sorteio pela fronteira mantém a
maior parte dos encontros onde o desfecho está em jogo. NEX 5–10% tem menos combates e menos
TPK porque um grupo pequeno de NEX baixo raramente tem orçamento para uma ameaça e é sorteado
de novo. O split treino/teste e as dobras da validação cruzada são estratificados pelo rótulo.
No conjunto de referência, 59% dos encontros têm P(TPK) ≤ 0,02, 4% têm P(TPK) ≥ 0,98 e 22%
ficam entre 0,1 e 0,9.

A taxa de TPK caiu de 0,54 (simulador da ADR 0008) para 0,28 com cura, reações e trilhas: os
agentes se defendem, se curam e o mestre médio erra (λ finito). Com as rodadas somadas ameaça
por ameaça (ADR 0015) o sorteio pela fronteira julga um pouco diferente, e a taxa ficou em
0,26. Ele continua mantendo uns 30% da referência no meio, onde o desfecho está em jogo.
As correções da ADR 0016 (contra-ataque, Ataque Especial e Corpo Fechado) deixaram a taxa no
mesmo 0,26, porque o sorteio pela fronteira guarda os encontros em que o desfecho está em jogo.
Sangue de Ferro (ADR 0017), as rodadas com o turno prévio (ADR 0018) e o mestre que poupa os
agentes (ADR 0019) levaram a taxa a 0,17, e o meio da referência a 22%.

## Região de treino

O modelo viu: party de 1 a 5 agentes, NEX de 5% a 99%, de 1 a 12 ameaças das 50 sorteáveis
(VD 10 a 400) e fichas variadas em torno das impressas. Um modelo treinado com o detector da
ADR 0010 decide "fora do treino" pela distância no espaço de features, e os modelos desta rodada
já vêm com ele. Os percentis 0,5% e 99,5% de cada feature em `configs/training_region.yaml`
(regenerado nesta rodada) só valem para um modelo salvo sem o detector. O λ do mestre começa em
0 (o mestre aleatório), e a piedade fica com a faixa inteira de 0 a 1, porque o sorteio a cobre
de propósito; os percentis cortariam só as pontas finas da Beta(2, 2). Uma ameaça excluída continua fora.

## Como sabemos que o simulador está certo

Cada número de regra fica em `configs/` com a página do livro ao lado (`# rulebook p. 87`), e
cada um foi conferido contra a página do PDF. A suíte tem 1.666 testes. Os de `tests/rules`
cobrem as regras uma a uma, alguns com os exemplos do próprio livro (a rolagem da p. 10, a margem
de ameaça da p. 146, a RD da p. 180).

Dois testes olham o combate inteiro. Em 1.000 pares de encontro com e sem uma ameaça a mais,
nenhuma feature anda para o lado seguro e o modelo nunca baixa a P(TPK), e em 600 desses pares o
simulador nunca ficou mais fácil além do ruído (ADR 0015). Nos 112 pares de party canônica contra
uma ou duas ameaças, comparamos o modelo com o Monte Carlo em casos que quem conhece a série
reconhece, e foi assim que apareceram os descompassos das features de rodadas (ADR 0018). Esse
segundo teste confere o modelo contra o simulador, não o simulador contra o livro.

Nenhum combate inteiro foi conferido à mão contra um exemplo do livro. Os testes checam as regras
isoladas e propriedades do todo.

Como o dado é sintético, "limpeza" aqui quer dizer validação (fichas legais, ameaças excluídas
fora do sorteio) e o filtro pela região de treino.

## Vieses conhecidos

- **Mecânicas ausentes.** O simulador tem um recorte dos poderes de classe, trilhas,
  maldições, rituais, reações, cura e Sanidade (ADRs 0008, 0009 e 0012), mas não tem
  posicionamento, cobertura, fuga nem a maior parte das habilidades especiais das criaturas
  (`deferred` em `configs/rules.yaml`). Contra ameaças cuja força está numa habilidade não
  modelada, o risco tende a sair subestimado.
- **Ameaças aproximadas.** As 22 de VD 180 a 400 entram no sorteio com as habilidades
  especiais que o simulador não tem anotadas (`approximated_threats`); para elas o número é de
  uma simulação simplificada. Quase todo encontro com elas é TPK certo no simulador.
- **Fichas variadas.** 40% das linhas de treino têm fichas que o livro não imprimiu (ADR
  0011). É de propósito: o modelo aprende pela ficha, não pelo VD.
- **Política de decisão.** Cada lado escolhe por softmax sobre as mesmas heurísticas (alvo com
  menos PV, maior dano esperado), com um λ sorteado (ADR 0013). O mestre ainda tem uma piedade
  (ADR 0019) que espalha os ataques, poupa quem está machucado e revida em quem feriu a ameaça;
  esses pesos são uma escolha do projeto, não medidos em mesas. Ninguém recua nem protege quem
  caiu.
- **Catálogo real × genérico.** O dataset local usa as fichas reais (`livro/creatures.yaml`,
  nunca versionado, ADR 0001). A versão pública e o `make reproduce-small` usam as ameaças
  genéricas por VD (ADR 0004): uma por VD, sem imunidades nem o perfil "muitos ataques fracos"
  × "um golpe enorme", e só até VD 140 (não há genérica para as ameaças aproximadas). Com o
  mesmo sorteio, a taxa de TPK é 0,18 no geral com as genéricas, contra 0,17 com as reais.
- **Distribuição sorteada, não observada.** As frequências de classe, arma e tamanho de
  party são escolhas do sorteio, não estatísticas de mesas reais.

## O que este dado NÃO deve ser usado para

- Afirmar quanto um encontro mata numa mesa real: o modelo imita o simulador, e não houve
  validação com mesas (circularidade, ver `docs/relatorio.md`).
- Encontros com ameaças excluídas ou que dependem de rituais.
- Buscar o encontro que garante a morte da party: a ferramenta foi pensada para proteger
  (README, "Uso responsável").
- Treinar ou publicar algo que reconstrua as fichas reais: as features agregadas não
  carregam fichas, mas o dataset real fica local como o catálogo.
