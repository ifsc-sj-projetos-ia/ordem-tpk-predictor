# Data card: encontros simulados

Dataset de treino do ordem-tpk-predictor (RF16). Não existe dado de mesa real: cada linha é
um combate jogado pelo simulador de regras de `src/ordem_tpk/rules`, sorteado por
`src/ordem_tpk/dataset`. Os números abaixo vêm do dataset de 50.000 combates gerado com o
catálogo real de ameaças (`make data`, semente 0) e do conjunto de referência Monte Carlo
(`make reference`, semente 1).

**Versão do simulador destes números.** Vêm da rodada feita com o simulador da ADR 0008
(poderes de classe, modificações de item e rituais de dano), antes das reações, da surpresa e
das trilhas (ADR 0009) e do detector de fora do treino (ADR 0010). Não são os finais: o
simulador segue mudando, e o retreino final refaz tudo com `make data reference high-vd train
evaluation experiments generalization` (e os alvos `-generic`).

## O que é cada linha

Um combate entre uma party de 1 a 5 agentes e de 1 a 12 ameaças, do primeiro turno até um
lado inteiro cair (ou 100 rodadas, o que nunca aconteceu: 0 empates por limite). As 20
features são calculadas **antes** do combate (`src/ordem_tpk/dataset/schema.py`); nada
medido durante a luta vira feature.

| Grupo | Features |
|---|---|
| Party | `party_size`, `nex_mean`, `nex_min`, `nex_sum`, contagem por classe, PV total e mínimo, Defesa média |
| Ameaças | `threat_count`, soma e máximo de VD, PV total, Defesa média |
| Cruzadas (engenheiradas) | dano esperado por rodada de cada lado contra a Defesa e a RD do outro, razão VD/NEX do livro (p. 177), rodadas para cada lado derrubar o outro (PV total ÷ dano esperado por rodada) |
| Nível de jogo (ADR 0013) | `party_tactics` e `gm_tactics`: o λ do softmax com que agentes e mestre escolhem, sorteado por encontro (log-uniforme em [1, 20]; 10% dos encontros com os dois em ∞, gravado como 50) |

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
   combatente a partir de NEX 30%) para 80% dos combatentes e 50% dos especialistas. Poderes,
   Ataque Especial e rituais de dano seguem a ADR 0008.
4. **Patente a partir do NEX** (suposição, ADR 0005): uma missão por nível de NEX a 11 PP
   cada, com agente de elite em NEX 99%. Isso limita os itens por categoria da arma, das
   maldições e do acessório.
5. **Orçamento de VD**: uma razão VD/NEX sorteada uniforme em [0,05; 1,5], para qualquer NEX.
6. **Ameaças**: sorteadas com reposição entre as que cabem no orçamento restante, até 12. Ficam
   de fora as 17 ameaças que um combate só de ataques não representa (`excluded_threats`, ADRs
   0003 e 0007). Sobram 50, de VD 10 a 400; 22 delas (VD 180 a 400, `approximated_threats`)
   têm habilidades especiais que o simulador só aproxima.
7. **Fichas variadas**: em 40% dos encontros as fichas das ameaças sorteadas mudam (PV ×
   U(0,6; 1,6), Defesa ± 3, bônus de ataque ± 3, dano × U(0,7; 1,5), ataques por ação ± 1; o VD
   fica o impresso). Só no dataset de treino; a referência usa as fichas impressas (ADR 0011).
8. **Sorteio pela fronteira**: com x = log(rodadas para as ameaças derrubarem o grupo ÷ rodadas
   para o grupo derrubar as ameaças), calculado com o dano esperado por rodada das features, o
   encontro fica sempre que |x| ≤ 1,5 e com probabilidade 0,2 fora disso; senão sorteia de novo
   (ADR 0011). 12% das linhas ficam fora da faixa, para o modelo ver as caudas.

## Tamanho e faixas

- 50.000 combates, 17 deles com vetor de features repetido. O split agrupa linhas iguais
  para não vazar (RNF09).
- Tamanho da party: 1 (6%), 2 (15%), 3 (31%), 4 (32%), 5 (16%).
- Ameaças por encontro: 1 a 12 (mediana 4). VD da maior ameaça: 10 a 400, 80% entre 20 e 180;
  12,7% dos encontros têm uma ameaça de VD ≥ 180.
- Razão VD/NEX realizada: 0,03 a 1,49 (mediana 0,88).
- Rodadas por combate: 1 a 37 (mediana 4).

## Balanceamento das classes por faixa de NEX

| NEX médio | Combates | Taxa de TPK | Taxa de morte | Razão (mín.–mediana–máx.) |
|---|---|---|---|---|
| 5–10% | 2.329 | 0,22 | 0,34 | 0,18–1,00–1,45 |
| 15–20% | 4.660 | 0,39 | 0,55 | 0,10–1,00–1,47 |
| 25–30% | 5.000 | 0,49 | 0,63 | 0,06–0,95–1,48 |
| 35–40% | 5.316 | 0,54 | 0,69 | 0,05–0,94–1,49 |
| 45–50% | 5.541 | 0,59 | 0,74 | 0,04–0,89–1,49 |
| 55–60% | 5.507 | 0,57 | 0,72 | 0,03–0,87–1,49 |
| 65–70% | 5.568 | 0,61 | 0,75 | 0,03–0,85–1,49 |
| 75–80% | 5.543 | 0,61 | 0,75 | 0,03–0,81–1,49 |
| 85–90% | 5.372 | 0,60 | 0,74 | 0,03–0,79–1,49 |
| 95–99% | 5.164 | 0,60 | 0,74 | 0,04–0,78–1,49 |
| Total | 50.000 | 0,54 | 0,69 | |

O desbalanceamento é tratado no sorteio, não com pesos: o sorteio pela fronteira mantém a
maior parte dos encontros onde o desfecho está em jogo. NEX 5–10% tem menos combates e menos
TPK porque um grupo pequeno de NEX baixo raramente tem orçamento para uma ameaça e é sorteado
de novo. O split treino/teste e as dobras da validação cruzada são estratificados pelo rótulo.
No conjunto de referência, 23% dos encontros têm P(TPK) ≤ 0,02, 38% têm P(TPK) ≥ 0,98 e 26%
ficam entre 0,1 e 0,9.

Com o sorteio antigo (faixas de razão por NEX, ADR 0005) e o simulador com poderes, a taxa de
TPK tinha caído para 0,16, de 0,34 em NEX até 10% a 0,06 em NEX 90–99%: as faixas, calibradas
sem poderes, ficaram fáceis demais.

## Região de treino

O modelo viu: party de 1 a 5 agentes, NEX de 5% a 99%, de 1 a 12 ameaças das 50 sorteáveis
(VD 10 a 400) e fichas variadas em torno das impressas. Um modelo treinado com o detector da
ADR 0010 decide "fora do treino" pela distância no espaço de features; os modelos desta rodada
foram treinados antes dele e usam a regra antiga, os percentis 0,5% e 99,5% de cada feature em
`configs/training_region.yaml` (regenerado nesta rodada). Uma ameaça excluída continua fora.

## Vieses conhecidos

- **Mecânicas ausentes.** O simulador tem um recorte dos poderes de classe, das modificações de
  item e um ritual de dano por círculo (ADR 0008), mas não tem trilhas, cura, Sanidade,
  posicionamento, cobertura, fuga, reações defensivas nem a maior parte das habilidades
  especiais das criaturas (`deferred` em `configs/rules.yaml`). Sem cura e reações, o risco da
  party tende a sair superestimado; contra ameaças que ferem com dano mental ou habilidades não
  modeladas, subestimado.
- **Ameaças aproximadas.** As 22 de VD 180 a 400 entram no sorteio com as habilidades
  especiais que o simulador não tem anotadas (`approximated_threats`); para elas o número é de
  uma simulação simplificada. Quase todo encontro com elas é TPK certo no simulador.
- **Fichas variadas.** 40% das linhas de treino têm fichas que o livro não imprimiu (ADR
  0011). É de propósito: o modelo aprende pela ficha, não pelo VD.
- **Política de alvo fixa.** Todos atacam o inimigo de pé com menos PV; ninguém ataca quem já
  caiu. Um mestre real pode ser mais ou menos tático.
- **Catálogo real × genérico.** O dataset local usa as fichas reais (`livro/creatures.yaml`,
  nunca versionado, ADR 0001). A versão pública e o `make reproduce-small` usam as ameaças
  genéricas por VD (ADR 0004): uma por VD, sem imunidades nem o perfil "muitos ataques fracos"
  × "um golpe enorme", e só até VD 140 (não há genérica para as ameaças aproximadas). Com o
  mesmo sorteio, a taxa de TPK é 0,60 no geral com as genéricas (0,24 a 0,66 por faixa de NEX),
  contra 0,54 com as reais.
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
