# 0013 — Política de decisão com nível de jogo (softmax)

**Status:** proposta

## Contexto

Até aqui toda escolha do simulador era gulosa: calculava o valor esperado de cada opção e
ficava sempre com a melhor. Isso valia para o alvo (o inimigo de pé com menos PV, igual nos dois
lados), a arma (`best_attack`), o ritual contra o ataque (`choose_ritual`), o PE do Ataque
Especial, as habilidades de trilha, a cura e os buffs (`best_option`) e as reações defensivas
(`best_reaction`). O simulador mostrava uma mesa perfeita e uniforme. Uma party que joga
perfeito subestima o TPK, ameaças que focam fogo perfeito o superestimam, e os dois vieses se
cancelam de um jeito diferente em cada encontro. Silver & Tesauro (2009) mostram que uma
política de simulação mais forte não dá estimativas melhores: o que importa é ela não ter viés
sistemático.

## Decisão

**Escolha por softmax.** As heurísticas que já existiam viram a função de valor, e cada decisão
sorteia uma opção com `P(opção) ∝ exp(λ · u(opção) / escala)` (`src/ordem_tpk/rules/policy.py`).
É a resposta quântica logit de McKelvey & Palfrey (1995), a mesma fórmula do softmax de Boltzmann
em Sutton & Barto (2018). λ é a precisão: 0 escolhe ao acaso e, quanto maior, mais perto da
melhor opção. O *quantal level-k*, que melhor previu primeiras jogadas humanas na meta-análise de
Wright & Leyton-Brown (2017), soma a isso o nível de antecipação do adversário (Camerer, Ho &
Chong 2004). Num combate sem mapa a antecipação pesa pouco, então fica só a parte quântica.

**Moeda e normalização.** Todas as opções já eram pontuadas em PV esperados (ADR 0009): dano
causado, dano evitado, o valor de manter um agente na luta. A escala de cada decisão é o maior
valor absoluto entre as opções, com piso de 1 PV:

- as opções de uma decisão ficam em [-1, 1], seja uma faca de NEX 5 ou um ritual de NEX 99, e o
  mesmo λ quer dizer o mesmo cuidado em qualquer nível;
- valores negativos funcionam. Dividir por `u_max`, como o estudo sugeria, quebra quando
  `u_max ≤ 0`; com `max |u|`, um conjunto só de opções ruins continua preferindo a menos ruim;
- o piso impede que duas opções a décimos de PV uma da outra virem uma diferença de 100%: elas
  ficam perto de cara ou coroa, como numa mesa de verdade.

Uma escala fixa em PV foi descartada: em NEX alto todas as decisões ficariam quase
determinísticas e em NEX baixo quase aleatórias.

**Onde entra.** Em cada ponto de decisão, com as mesmas pontuações de antes:

| Decisão | Opções do sorteio | Valor |
|---|---|---|
| Alvo | inimigos de pé | menos os PV restantes |
| Arma | ataques da ficha | dano esperado |
| Ritual | rituais que rendem mais que a arma, mais "atacar" | dano esperado (atacar = dano da arma) |
| Ataque Especial | "guardar o PE" e cada divisão (teste ou dano) de cada passo que dá para pagar (ADR 0016) | dano esperado, com as técnicas que o ataque compraria |
| PE de trilha, cura, buffs, Cai Dentro, Inspirar Confiança | opções de valor positivo, mais "nada" (0) | PV esperados |
| Reação defensiva | nada, esquiva, bloqueio, contra-ataque | PV salvos ou causados |

Quando uma função só pontua (as features, o valor de um aliado, a prévia de uma técnica), ela usa
a escolha ótima, sem sorteio. A política de cada ser fica em `Being.policy`, posta por
`run_combat` no início da luta, e as chamadas que escolhem de fato a repassam.

**λ = ∞ é o simulador antigo.** `OPTIMAL` (λ = ∞) não sorteia: executa o argmax de antes, com os
mesmos desempates, e não gasta nenhum dado a mais. O teste
`test_optimal_tactics_reproduce_the_greedy_simulator_exactly` compara 60 combates do catálogo
genérico com a impressão digital gravada antes da mudança.

**Um λ por lado, sorteado por encontro.** `run_combat` recebe `party_tactics` (agentes) e
`gm_tactics` (ameaças). O sorteador tira os dois por encontro, log-uniformes em [1, 20], e em 10%
dos encontros põe os dois em ∞, a jogada de antes (`tactics_sampling` em
`configs/encounters.yaml`). O sorteio é por encontro e não por simulação, para o `p_tpk_mc` do
conjunto de referência ficar condicionado aos dois valores. Os dois viram features
(`party_tactics`, `gm_tactics`). ∞ é gravado como 50: com λ = 50, uma opção que vale 10% menos
que a melhor sai menos de 1% das vezes, e um número finito serve para qualquer estimador. As
direções monotônicas dos dois ficam livres (0): o piloto abaixo mostra que ∞ não é o extremo.

**Padrões.** A API aceita os dois de 1 a 20, com padrão 5 ("atenta"). A interface mostra três
níveis, um para os dois lados: casual (λ 2), atenta (λ 5) e otimizada (λ 15). Com duas opções,
uma valendo metade da outra, a melhor sai 73% das vezes com λ 2, 92% com λ 5 e quase sempre com
λ 15. O número λ não quer dizer nada para o mestre, por isso a interface mostra os nomes.

## Piloto de sensibilidade

As tabelas abaixo são do simulador da época. O piloto foi refeito com o estilo do mestre e uma
grade de piedade; os números de hoje estão na ADR 0019.

Sem logs de mesas reais, a validação possível é a de Isaksen, Gopstein & Nealen (2015): medir
quanto o resultado muda quando a habilidade simulada muda. `make policy-sensitivity` simula 20
encontros fixos (o sorteador com a amostragem pela fronteira, fichas impressas, catálogo
genérico, NEX e VD variados) numa grade de λ dos agentes × λ do mestre, com 300 simulações por
célula (`reports/policy_sensitivity.json` e `.png`). P(TPK) média:

| λ agentes \ λ mestre | 1 | 2 | 5 | 10 | ∞ |
|---|---|---|---|---|---|
| 1 | 0,29 | 0,30 | 0,32 | 0,32 | 0,31 |
| 2 | 0,25 | 0,26 | 0,28 | 0,28 | 0,27 |
| 5 | 0,19 | 0,20 | 0,22 | 0,23 | 0,22 |
| 10 | 0,18 | 0,19 | 0,21 | 0,22 | 0,20 |
| ∞ | 0,19 | 0,19 | 0,22 | 0,22 | 0,20 |

O erro padrão de cada célula é 0,003.

- **λ dos agentes pesa muito:** de 1 a 10, a P(TPK) cai cerca de 11 pontos em qualquer λ do
  mestre. Quase todo o efeito está entre 1 e 5. Acima de 5 a curva fica quase plana.
- **λ do mestre pesa pouco, mas acima do ruído:** de 3 a 4 pontos, uns dez erros padrão. Sobe
  de 1 a 10 e cai um pouco em ∞.
- **∞ não é o extremo** em nenhum dos dois lados: o argmax puro dá um TPK um pouco diferente de
  λ = 10. Focar sempre o alvo com menos PV não é a melhor jogada em todo encontro.

Com o catálogo real (`uv run python scripts/policy_sensitivity.py --threats
livro/creatures.yaml --out reports/policy_sensitivity_real`, mesmos 20 encontros sorteados,
erro padrão 0,003):

| λ agentes \ λ mestre | 1 | 2 | 5 | 10 | ∞ |
|---|---|---|---|---|---|
| 1 | 0,27 | 0,29 | 0,32 | 0,33 | 0,31 |
| 2 | 0,21 | 0,23 | 0,27 | 0,28 | 0,25 |
| 5 | 0,09 | 0,11 | 0,13 | 0,14 | 0,12 |
| 10 | 0,08 | 0,09 | 0,11 | 0,12 | 0,11 |
| ∞ | 0,06 | 0,07 | 0,08 | 0,09 | 0,08 |

O efeito dos agentes é o dobro do genérico (21 a 24 pontos de 1 a ∞) e o do mestre fica entre 3
e 6 pontos, de novo com pico em λ = 10. Aqui o ∞ dos agentes é o extremo.

Nenhum dos dois é plano, então as duas colunas ficam. O estudo previa tirar a coluna e fixar λ = 5
se a curva fosse plana, ou se o modelo treinado desse importância desprezível a `gm_tactics`.
Não deu: no boosting do catálogo real, a média do |SHAP| para TPK põe `party_tactics` em 6º
lugar entre 22 features (0,27) e `gm_tactics` em 11º (0,17), à frente de `party_damage_per_round`
e dos PV do grupo; para pelo menos uma morte, 6º e 7º. A coluna do mestre fica. Com as 28
features da ADR 0014, ficam em 7º e 13º para TPK e em 6º e 9º para pelo menos uma morte.

## Consequências

- O dataset precisa ser gerado e o modelo treinado de novo. O modelo atual foi treinado sem as
  duas colunas e não serve para as features novas. O retreino recalculou as faixas de
  `configs/training_region.yaml`: λ de 1,016 a 50. Um λ de exatamente 1 fica fora por pouco
  nessa regra por feature, que só vale para um modelo salvo sem o detector da ADR 0010.
- Gerar fica uns 14% mais lento (de 336 para ~290 linhas por segundo num núcleo, catálogo
  genérico), por causa do `exp` e do sorteio a cada decisão. Com λ = ∞ o custo não muda.
- `party_damage_per_round` e as outras features de dano continuam supondo a jogada ótima. Com λ
  baixo elas superestimam o dano, e o λ como feature é o que permite ao modelo corrigir.
- Recuar e proteger quem caiu, quando entrarem, viram opções novas com valor próprio, sem
  mecanismo novo.
- A taxa de TPK do dataset sobe (de 22% para 25% numa amostra de 1.500 encontros), porque a mesa
  média agora erra.

## Referências

- McKelvey, R. D.; Palfrey, T. R. (1995). *Quantal Response Equilibria for Normal Form Games*.
  Games and Economic Behavior 10, 6–38.
- Sutton, R. S.; Barto, A. G. (2018). *Reinforcement Learning: An Introduction*, 2ª ed. MIT Press.
- Camerer, C. F.; Ho, T.-H.; Chong, J.-K. (2004). *A Cognitive Hierarchy Model of Games*. QJE
  119(3).
- Wright, J. R.; Leyton-Brown, K. (2017). *Predicting human behavior in unrepeated,
  simultaneous-move games*. GEB 106, 16–37. https://arxiv.org/abs/1306.0918
- Browne, C. et al. (2012). *A Survey of Monte Carlo Tree Search Methods*. IEEE TCIAIG 4(1).
- Silver, D.; Tesauro, G. (2009). *Monte-Carlo Simulation Balancing*. ICML.
  https://icml.cc/imls/conferences/2009/papers/500.pdf
- Isaksen, A.; Gopstein, D.; Nealen, A. (2015). *Exploring Game Space Using Survival Analysis*.
  FDG; e Isaksen & Nealen (2015), workshop do AIIDE.
  https://ojs.aaai.org/index.php/AIIDE/article/view/12846
- de Mesentier Silva, F.; Lee, S.; Togelius, J.; Nealen, A. (2017). *AI-based playtesting of
  contemporary board games*. FDG. https://doi.org/10.1145/3102071.3102105
- Jaffe, A. et al. (2012). *Evaluating Competitive Game Balance with Restricted Play*. AIIDE.
  https://doi.org/10.1609/aiide.v8i1.12513
- Holmgård, C.; Green, M. C.; Liapis, A.; Togelius, J. (2019). *Automated Playtesting with
  Procedural Personas through MCTS with Evolved Heuristics*. IEEE Trans. on Games 11(4).
  https://arxiv.org/abs/1802.06881
- Gudmundsson, S. F. et al. (2018). *Human-Like Playtesting with Deep Learning*. IEEE CIG.
  https://doi.org/10.1109/CIG.2018.8490442
- Shyne (2023). *Automatic Playtesting of D&D Combat Encounters*. Union College Steinmetz
  Symposium (resumo de iniciação científica, sem revisão por pares).
  https://steinmetz.union.edu/node/6383
- Ammann, K. (2019). *The Monsters Know What They're Doing*. Saga Press (suplemento não oficial
  de D&D 5e; só a descrição foi lida).
