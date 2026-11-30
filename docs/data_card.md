# Data card: encontros simulados

Dataset de treino do ordem-tpk-predictor (RF16). Não existe dado de mesa real: cada linha é
um combate jogado pelo simulador de regras de `src/ordem_tpk/rules`, sorteado por
`src/ordem_tpk/dataset`. Os números abaixo vêm do dataset de 50.000 combates gerado com o
catálogo real de ameaças (`make data`, semente 0) e do conjunto de referência Monte Carlo
(`make reference`, semente 1).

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

Configuração em `configs/encounters.yaml` (seção `sampling:`), suposições na ADR 0005.

1. **Tamanho da party**: pesos 1:2:4:4:2 para 1 a 5 agentes (3-4 é a mesa comum).
2. **NEX**: um NEX comum sorteado entre 5% e 99% (a tabela inteira); cada agente tem 20% de
   chance de ficar um nível acima ou abaixo. Sem poderes de classe nem rituais, os agentes
   simulados ficam cada vez mais fracos do que seriam numa mesa conforme o NEX sobe, então o
   P(TPK) em NEX alto é pessimista (ver "Vieses conhecidos").
3. **Fichas legais**: atributos e graus pelas regras de criação (`configs/rules.yaml`), com
   80% de chance de o agente focar o atributo de ataque. Arma entre as 3 melhores para esse
   atributo; proteção leve para 80% dos combatentes e 50% dos especialistas.
4. **Patente a partir do NEX** (suposição, ADR 0005): uma missão por nível de NEX a 10 PP
   cada. Isso limita os itens por categoria que a arma pode ter.
5. **Razão VD/NEX alvo**, sorteada uniforme numa faixa que depende do NEX médio da party:

   | NEX médio a partir de | 5% | 15% | 25% | 35% | 45% | 55% | 65% | 75% | 85% |
   |---|---|---|---|---|---|---|---|---|---|
   | Faixa da razão | 0,75–2,75 | 0,3–1,4 | 0,25–1,1 | 0,2–1,0 | 0,2–0,9 | 0,15–0,8 | 0,15–0,7 | 0,12–0,65 | 0,1–0,6 |

   Uma faixa única dava quase nenhum TPK em NEX baixo e quase só TPK em NEX alto (ADR 0005).
6. **Ameaças**: sorteadas com reposição entre as que cabem no orçamento de VD restante, até
   12. Ficam de fora as 9 ameaças que um combate só de ataques não representa (imunes a quase
   todo dano, VD vindo de rituais, enxames sem ataque, confronto em sonho; ADR 0003). Sobram
   28, de VD 10 a 140.

## Tamanho e faixas

- 50.000 combates, 259 deles com vetor de features repetido. O split agrupa linhas iguais
  para não vazar (RNF09).
- Tamanho da party: 1 (7%), 2 (16%), 3 (31%), 4 (31%), 5 (16%).
- Ameaças por encontro: 1 a 12 (mediana 3). VD da maior ameaça: 10 a 140, 80% entre 20 e 100.
- Razão VD/NEX realizada: 0,05 a 2,73 (mediana 0,49).
- Rodadas por combate: 1 a 37 (mediana 4).

## Balanceamento das classes por faixa de NEX

| NEX médio | Combates | Taxa de TPK | Taxa de morte | Razão (mín.–mediana–máx.) |
|---|---|---|---|---|
| 5–10% | 4.875 | 0,45 | 0,55 | 0,40–1,50–2,73 |
| 15–20% | 5.034 | 0,39 | 0,53 | 0,15–0,80–2,73 |
| 25–30% | 4.944 | 0,39 | 0,53 | 0,13–0,63–1,37 |
| 35–40% | 4.970 | 0,41 | 0,57 | 0,12–0,56–1,09 |
| 45–50% | 4.957 | 0,44 | 0,61 | 0,11–0,50–0,98 |
| 55–60% | 4.988 | 0,42 | 0,59 | 0,08–0,46–0,88 |
| 65–70% | 5.111 | 0,40 | 0,59 | 0,08–0,41–0,79 |
| 75–80% | 5.079 | 0,39 | 0,58 | 0,07–0,37–0,69 |
| 85–90% | 5.050 | 0,35 | 0,55 | 0,05–0,33–0,64 |
| 95–99% | 4.992 | 0,39 | 0,59 | 0,05–0,33–0,60 |
| Total | 50.000 | 0,40 | 0,57 | |

O desbalanceamento foi tratado no sorteio, não com pesos: as faixas de razão por NEX foram
calibradas num piloto para que cada faixa tenha taxa de TPK perto do meio. O split treino/teste
e as dobras da validação cruzada são estratificados pelo rótulo. No conjunto de referência,
37% dos encontros têm P(TPK) ≤ 0,02, 29% têm P(TPK) ≥ 0,98 e 21% ficam entre 0,1 e 0,9: boa
parte dos encontros é claramente segura ou claramente letal, e a avaliação mais exigente está
nos 21% do meio.

## Região de treino

O modelo só viu: party de 1 a 5 agentes, NEX de 5% a 99%, de 1 a 12 ameaças das 28
sorteáveis (VD 10 a 140) e a razão VD/NEX dentro da faixa do NEX médio (tabela acima). Fora
disso (uma ameaça excluída ou só da tela de previsão, razão fora da faixa) a resposta é extrapolação,
e o aviso "fora do que o modelo viu no treino" (RF02.f) deve usar exatamente esta região.

## Vieses conhecidos

- **Mecânicas ausentes.** O simulador não tem rituais, poderes de classe e trilha,
  Sanidade, posicionamento, cobertura, fuga, reações defensivas nem habilidades especiais das
  criaturas (`deferred` em `configs/rules.yaml`). Sem cura e reações, o risco da party tende a
  sair superestimado; contra ameaças que ferem com ritual ou dano mental, subestimado.
- **Agentes fracos em NEX alto.** Na mesma razão VD/NEX o combate fica mais letal conforme o
  NEX sobe: com razão entre 1,0 e 1,25 ("equilibrado" no livro), a taxa de TPK passa de 0,23 em
  NEX 5–10% para 0,69 em 15–20% e 0,88 em 25–30%. É uma propriedade do simulador, não uma
  descoberta sobre o jogo. O dataset cobre NEX 5% a 99%, mas sem poderes de classe nem rituais
  um agente de NEX 80% simulado é muito mais fraco que o de uma mesa real: em NEX alto o P(TPK)
  é pessimista, e as faixas de razão por NEX só compensam isso no sorteio, não na ficha.
- **Política de alvo fixa.** Todos atacam o inimigo de pé com menos PV; ninguém ataca quem já
  caiu. Um mestre real pode ser mais ou menos tático.
- **Catálogo real × genérico.** O dataset local usa as fichas reais (`livro/creatures.yaml`,
  nunca versionado, ADR 0001). A versão pública e o `make reproduce-small` usam as ameaças
  genéricas por VD (ADR 0004): uma por VD, sem imunidades nem o perfil "muitos ataques fracos"
  × "um golpe enorme". As taxas mudam um pouco (piloto: 0,46–0,51 de TPK por faixa com as
  genéricas, contra 0,38–0,44 com as reais).
- **Distribuição sorteada, não observada.** As frequências de classe, arma e tamanho de
  party são escolhas do sorteio, não estatísticas de mesas reais.

## O que este dado NÃO deve ser usado para

- Afirmar quanto um encontro mata numa mesa real: o modelo imita o simulador, e não houve
  validação com mesas (circularidade, ver `docs/relatorio.md`).
- Encontros com ameaças excluídas ou que dependem de rituais.
- Ler o P(TPK) de NEX alto como o de uma mesa real: ali ele é pessimista (ver acima).
- Buscar o encontro que garante a morte da party: a ferramenta foi pensada para proteger
  (README, "Uso responsável").
- Treinar ou publicar algo que reconstrua as fichas reais: as features agregadas não
  carregam fichas, mas o dataset real fica local como o catálogo.
