# Relatório: preditor de TPK para Ordem Paranormal

Projeto da disciplina de Inteligência Artificial (IFSC).

## 1. Escopo e requisitos básicos

O usuário é o mestre de uma mesa de Ordem Paranormal RPG (1ª edição) que quer balancear um
combate antes da sessão. Os requisitos completos, com critérios de aceite,
estão em [requisitos.md](requisitos.md). Os principais:

- **RF01**: para uma party e um conjunto de ameaças, mostrar P(TPK) e P(pelo menos uma morte),
  a classificação do livro (fácil/equilibrado/difícil, p. 177) ao lado, os fatores que mais pesam
  e um botão que confirma com 1.000 simulações Monte Carlo, com IC 95% e N.
- **RF03/RF04**: parties e cenários prontos e uma demo que roda em qualquer computador:
  só CPU, offline, sem o livro e sem o catálogo real, caindo para Monte Carlo sem o modelo.
- **RF14–RF17**: avaliação contra baselines, reprodução com um comando, data card e registro
  de experimentos.
- **RNF**: resposta rápida, resultado estável (semente fixa), direitos autorais preservados
  (nenhuma ficha real no repositório, ADR 0001), honestidade estatística e split por encontro.

## 2. Abordagem

Não existe base de mesas reais com encontros e desfechos. Por isso o projeto tem duas partes:

1. **Simulador** (`src/ordem_tpk/rules`): as regras de combate do livro em Python puro (ataque,
   crítico, dano, resistência, morrendo, dano massivo), com cada número em `configs/` citando a
   página. Um sorteador gera parties legais e encontros com razão VD/NEX controlada por faixa
   de NEX. Cada combate vira uma linha com 20 features calculadas antes da luta e os rótulos
   `tpk` e `any_agent_death`. O dataset tem 50.000 combates (detalhes no
   [data card](data_card.md)).
2. **Surrogate** (`src/ordem_tpk/model`): um modelo que aprende a probabilidade que o simulador
   produziria e responde em milissegundos. O modelo final é um gradient boosting com
   restrições monotônicas (mais dano das ameaças nunca baixa o risco) e calibração isotônica;
   explicamos cada previsão com SHAP.

Avaliação: split 80/20 por encontro (linhas com o mesmo vetor de features ficam do mesmo
lado), estratificado pelo rótulo; hiperparâmetros por validação cruzada agrupada de 5 dobras.
Além das métricas no teste, comparamos cada previsão com a probabilidade estimada por 500
simulações em 300 encontros de referência nunca vistos (MAE vs Monte Carlo).

## 3. Resultados

Teste com 9.973 encontros, rótulo TPK (`reports/metrics.json`):

| Modelo | ROC-AUC | PR-AUC | Brier | MAE vs MC |
|---|---|---|---|---|
| Regra do livro (logística só na razão VD/NEX) | 0,788 | 0,649 | 0,203 | 0,372 |
| Regressão logística, todas as features | 0,970 | 0,958 | 0,067 | 0,048 |
| Random forest | 0,970 | 0,957 | 0,067 | 0,057 |
| Boosting calibrado (final) | 0,972 | 0,958 | 0,066 | 0,048 |

Para P(morte) o quadro é o mesmo: regra do livro com MAE 0,362, modelo final com 0,036.

**O modelo vence a regra do livro por larga margem**: o erro médio contra o simulador cai de
37 para 5 pontos percentuais, e a regra é mal calibrada (a curva de calibração em
`docs/figures/calibration_curves.png` mostra a regra prevendo 20–25% onde o simulador dá 1–11%).
Um encontro "equilibrado" pelo livro (razão perto de 1,0) tem 23% de TPK em NEX 5–10% e 88% em
NEX 25–30% no simulador; a regra não enxerga essa diferença.

**Achado honesto: a regressão logística é quase tão boa quanto o boosting.** A diferença em
ROC-AUC é de 0,002 e em Brier de 0,001, e o erro contra o Monte Carlo empata em TPK (0,048);
o boosting só ganha de forma visível em P(morte) (0,036 contra 0,039). O sinal está nas features engenheiradas que cruzam os dois
lados: dano esperado por rodada e rodadas que cada lado leva para derrubar o outro (PV total ÷
dano esperado por rodada), as duas primeiras no SHAP. O registro de experimentos (RF17)
confirma e mostra onde o boosting ainda ajuda:

- **Ablação** (MAE vs Monte Carlo do boosting / da logística): só a razão do livro, 0,296 /
  0,371; + PV e Defesa, 0,132 / 0,144; + dano esperado por rodada, 0,065 / 0,077; só os
  atributos crus de party e ameaças, sem nenhuma feature cruzada, 0,088 / 0,117; todas, 0,048 /
  0,048. Tirar só as duas features de rodadas quase não muda o boosting (0,052), mas piora a
  logística (0,059): o boosting recombina PV e dano sozinho, a logística precisa receber a conta
  pronta.
- **Curva de aprendizado**: com 1.000 combates a logística já tem ROC-AUC 0,968 e MAE 0,055; o
  boosting tem 0,961 e 0,071. Ele chega perto em 5.000 e empata em MAE a partir de 25.000
  (0,049 contra 0,049). Mais dados ajudam o boosting, quase não ajudam a logística.
- **Estabilidade** (3 sementes, cada uma com split, dobras e modelo novos): o boosting varia
  ±0,001 em todas as métricas (ROC-AUC 0,972, MAE 0,048); as 5 features mais importantes no SHAP
  são as mesmas e na mesma ordem nas três, com correlação de Spearman média de 0,973 entre as
  ordens completas. As explicações mostradas ao mestre não dependem da semente.

Resumo completo em [reports/experiments/summary.md](../reports/experiments/summary.md).

Mantivemos o boosting como modelo final por três motivos: erro contra o Monte Carlo igual ou
menor, as restrições monotônicas (que impedem previsões absurdas como "mais ameaças, menos
risco") e as explicações SHAP exatas por árvore. A logística fica registrada como alternativa quase
equivalente e mais simples.

## 4. Análise ética

**Viés dos dados.** Todo o dado é sintético e herda as escolhas do simulador e do sorteio. O
simulador não modela rituais, poderes de classe e trilha, Sanidade, posicionamento, cobertura,
fuga, reações defensivas nem habilidades especiais das criaturas. Sem cura e reações, o risco
para a party tende a sair **superestimado**; contra ameaças cuja força é ritual ou dano mental,
**subestimado**. O dataset cobre NEX 5% a 99%, mas os agentes simulados ficam fracos em NEX
alto (sem os poderes e rituais que fazem a força deles numa mesa), então ali o P(TPK) é
pessimista. A política de alvo é fixa (todos focam o inimigo de pé com menos PV) e pode ser menos
tática que um mestre. A versão pública usa ameaças genéricas por VD, sem imunidades nem
habilidades; dois encontros com a mesma soma de VD podem ter riscos muito diferentes.

**Limitações.** O modelo é validado contra o mesmo simulador que gerou os dados
(circularidade): as métricas mostram que ele imita o simulador, não que prevê mortes numa mesa
real, e não houve validação com mesas. O gabarito de referência usa 500 simulações por
encontro, com erro-padrão de até 2,2 pontos; parte do "erro" medido é ruído do próprio gabarito,
e 3% contra 6% podem ser a mesma coisa. Nove ameaças ficam fora do sorteio (ADR 0003) e o
modelo não vale para elas.

**Cuidados de uso.**

- O número apoia a decisão do mestre e o combinado da sessão zero sobre letalidade; não encerra
  a conversa ("a IA disse que estava equilibrado") nem substitui o improviso.
- A mesma informação serve para proteger ou para caçar a party. A ferramenta escolhe proteger:
  não existe busca por um P(TPK) alvo.
- Um P(TPK) baixo pode esconder um encontro perigoso para um único agente frágil.
- Fora da região de treino (ameaça excluída ou só da tela de previsão, razão fora da faixa), a resposta
  principal deve ser o Monte Carlo, com aviso.
- Propriedade intelectual: a licença MIT cobre só o código. Ordem Paranormal pertence à Jambô e
  ao Cellbit; as fichas reais ficam só na máquina local (ADR 0001).

## 5. Próximos passos

- Modelar as mecânicas que mais mudam o risco: reações defensivas, cura e os rituais mais
  comuns, para que o P(TPK) em NEX alto deixe de ser pessimista.
- Validar contra mesas reais: registrar encontros jogados (party, ameaças, desfecho) e medir a
  calibração fora do simulador.
- Aumentar o gabarito de referência para 5.000 simulações por encontro (RF14) e reportar
  intervalos de confiança por bootstrap.
- Risco por agente, para não esconder o jogador mais frágil atrás do agregado.
