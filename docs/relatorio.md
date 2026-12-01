# Relatório: preditor de TPK para Ordem Paranormal

Projeto da disciplina de Inteligência Artificial (IFSC).

## 1. Escopo e requisitos básicos

O usuário é o mestre de uma mesa de Ordem Paranormal RPG (1ª edição) que quer balancear um
combate antes da sessão. Os requisitos completos, com critérios de aceite, estão em
[requisitos.md](requisitos.md). Os funcionais básicos:

1. **RF01**: dada uma party e um conjunto de ameaças, mostrar P(TPK) e P(pelo menos uma morte),
   a classificação do livro (fácil/equilibrado/difícil, p. 177) ao lado e os fatores que mais
   pesam.
2. **RF01**: um botão que confirma o número com 1.000 simulações Monte Carlo, com IC 95% e N.
3. **RF03**: parties e cenários prontos para começar sem montar fichas.
4. **RF04**: uma demo que roda em qualquer computador: só CPU, offline, sem o livro e sem o
   catálogo real, caindo para Monte Carlo quando falta o modelo.
5. **RF14–RF17**: avaliação contra baselines, reprodução com um comando, data card e registro
   de experimentos.

Os não funcionais pedem resposta rápida, resultado estável (semente fixa), nenhuma ficha real
no repositório (ADR 0001), honestidade estatística e split por encontro.

## 2. Abordagem

Não existe base de mesas reais com encontros e desfechos, então o projeto gera a sua.

1. **Simulador** (`src/ordem_tpk/rules`): as regras de combate do livro em Python puro, com
   cada número em `configs/` citando a página, mais um recorte de poderes, trilhas, rituais,
   reações, surpresa, Sanidade e cura (ADRs 0008, 0009 e 0012). Cada lado escolhe por softmax
   com um nível de jogo λ sorteado por encontro (ADR 0013), e o mestre tem um estilo: ao acaso,
   equilibrado ou focando o agente de menos PV (ADR 0019).
2. **Dataset**: um sorteador gera parties legais e encontros perto da fronteira de decisão
   (ADR 0011). Cada combate vira uma linha com 29 features calculadas antes da luta e os rótulos
   `tpk` e `any_agent_death`. São 50.000 combates; o [data card](data_card.md) conta como.
3. **Modelo** (`src/ordem_tpk/model`): um `HistGradientBoostingClassifier` com restrições
   monotônicas (mais dano das ameaças nunca baixa o risco, mais uma ameaça nunca alivia o
   encontro, ADR 0015), que explica cada previsão por SHAP. A calibração isotônica saiu: cru e calibrado empatavam em Brier e MAE,
   e sem ela o SHAP decompõe exatamente a probabilidade mostrada, limitada a [0,005; 0,995].

Os baselines são a regra do livro (uma logística só na razão VD/NEX) e uma regressão logística
com todas as features; a random forest entra como alternativa de árvores.

O split é 80/20 por encontro (linhas com o mesmo vetor de features ficam do mesmo lado),
estratificado pelo rótulo. Os hiperparâmetros saem de uma busca em grade com validação cruzada
agrupada de 5 dobras, pontuada por log loss, sobre `learning_rate` ∈ {0,05; 0,1},
`max_leaf_nodes` ∈ {15; 31} e `max_iter` ∈ {100; 300}. Para os dois rótulos ganhou 0,05 / 31 /
300 (`reports/metrics.json`): o canto da grade com mais capacidade. Não ampliamos a grade porque
a curva de aprendizado já está plana (MAE de 0,060 com 25.000 linhas, 0,059 com 40.000), então
mais capacidade teria pouco o que buscar.

Além do teste, cada previsão é comparada com a probabilidade estimada por 500 simulações em 300
encontros de referência nunca vistos (MAE vs Monte Carlo) e por 1.000 simulações em dois
conjuntos com ameaças de VD 180 a 400: 200 encontros como o sorteio os tira e 1.000 mantidos
perto da fronteira.

## 3. Resultados

Usamos métricas de probabilidade (Brier, log loss, MAE contra o Monte Carlo) e não acurácia ou
F1 porque o produto é um número entre 0 e 1: um modelo pode acertar o lado do 0,5 e ainda dizer
30% onde o certo é 70%.

Teste com 10.000 encontros, rótulo TPK (`reports/metrics.json`):

| Modelo | ROC-AUC | PR-AUC | Brier | MAE vs MC |
|---|---|---|---|---|
| Regra do livro (logística só na razão VD/NEX) | 0,764 | 0,358 | 0,125 | 0,189 |
| Regressão logística, todas as features | 0,909 | 0,709 | 0,083 | 0,087 |
| Random forest | 0,931 | 0,766 | 0,076 | 0,077 |
| Boosting (final) | 0,935 | 0,778 | 0,072 | 0,060 |

Para P(morte), a regra do livro erra 0,234 contra o Monte Carlo e o modelo final 0,092. A
versão atual do simulador é mais difícil de prever que as primeiras (mais acaso com cura,
reações e o λ finito; a taxa de TPK do treino foi de 0,54 a 0,17 ao longo das versões), então
estes números não se comparam com os das ADRs antigas.

Erro por regime (`reports/experiments/evaluation.md`), com IC 95% por bootstrap na faixa do meio:

| Conjunto Monte Carlo | n | MAE | Saturados (p ≤ 0,02 ou ≥ 0,98) | Faixa 0,1–0,9 [IC 95%] (n) |
|---|---|---|---|---|
| Referência | 300 | 0,060 | 0,025 (189) | 0,132 [0,109; 0,158] (67) |
| VD 180–400, como sorteados | 200 | 0,057 | 0,030 (173) | 0,238 [0,155; 0,338] (15) |
| VD 180–400 perto da fronteira | 1.000 | 0,081 | 0,043 (758) | 0,220 [0,193; 0,249] (154) |

O erro está no meio. Nos encontros saturados o modelo erra 2 a 4 pontos; na faixa 0,1–0,9, 13
pontos na referência e 22 a 24 no VD alto. O gabarito tem erro-padrão de no máximo 2,2 pontos,
então quase todo esse erro é do modelo. As features resumem o encontro em médias (dano
esperado, rodadas para derrubar), e o meio depende do que elas não veem: quem cai primeiro, quem
cura quem, um crítico na hora certa. No VD alto pesa também o que o simulador só aproxima das
ameaças.

O piso de ruído do Brier na referência (média de p(1−p)) é 0,048, e o Brier excedente, o que o
modelo ainda pode tirar, é 0,013. No teste o boosting tem Brier 0,072 e log loss 0,233.

Na média do |SHAP| para TPK, as duas features de rodadas para derrubar lideram; o nível de jogo
também pesa (`party_tactics` é a 7ª de 29, `gm_mercy` a 11ª, `gm_tactics` a 14ª). Em 3 sementes o
boosting varia ±0,002 no ROC-AUC, e as cinco features mais importantes são as mesmas.

O boosting é o melhor onde há dados, e a logística é a mais segura onde não há: treinada só com
VD ≤ 80, ela quase não piora no VD alto perto da fronteira (MAE 0,097 → 0,099), enquanto o
boosting vai a 0,263, porque árvores repetem a última folha fora do que viram. Ficamos com o
boosting pelo menor erro na região de treino (que cobre o VD alto), pelas restrições monotônicas
e pelo SHAP exato.

Os estudos mais longos ficam nos relatórios:

- generalização para ameaças nunca vistas e sem as features de VD:
  `reports/experiments/generalization.md`;
- quantas simulações o modelo vale (E2, cerca de quatro): fim do mesmo arquivo;
- curva de aprendizado, ablação e estabilidade: `reports/experiments/summary.md`;
- detector de fora do treino: ADR 0010 e `reports/figures/ood_vs_error.png`;
- mais uma ameaça nunca alivia o encontro, com os 1.000 pares de teste: ADR 0015;
- sensibilidade ao nível de jogo e ao estilo do mestre: ADR 0019 e
  `reports/policy_sensitivity_real.json`.

## 4. Análise ética e limitações

**Viés dos dados.** Todo o dado é sintético e herda as escolhas do simulador e do sorteio. O
simulador não modela posicionamento, cobertura, fuga nem a maior parte das habilidades
especiais das criaturas. Contra uma ameaça cuja força está numa habilidade não modelada, o risco
sai **subestimado**. As 22 ameaças de VD 180 a 400 entram com essas habilidades só aproximadas,
e 40% das fichas do treino são variações que o livro não imprimiu, de propósito (ADR 0011). O
estilo de mestre equilibrado é uma utilidade inventada aqui, não medida em mesas. A versão
pública usa ameaças genéricas por VD, sem imunidades nem habilidades.

**Limitações.** O modelo é validado contra o mesmo simulador que gerou os dados: as métricas
mostram que ele imita o simulador, não que prevê mortes numa mesa real, e não houve validação
com mesas. O gabarito usa 500 simulações por encontro, então 3% contra 6% podem ser a mesma
coisa. Dezessete ameaças ficam fora do sorteio (ADRs 0003 e 0007) e o modelo não vale para elas.

**Privacidade.** O dataset é sintético e o projeto não coleta dado pessoal de ninguém. A API
responde a cada pedido e não guarda estado: não há banco, sessão nem registro das parties
enviadas. As fichas reais do livro ficam só na máquina de quem as tem (ADR 0001).

**Cuidados de uso.**

- O número apoia a decisão do mestre e o combinado da sessão zero sobre letalidade; não encerra
  a conversa ("a IA disse que estava equilibrado").
- A mesma informação serve para proteger ou para caçar a party. A ferramenta escolhe proteger:
  não existe busca por um P(TPK) alvo.
- Um P(TPK) baixo pode esconder um encontro perigoso para um único agente frágil.
- Propriedade intelectual: a licença MIT cobre só o código. Ordem Paranormal pertence à Jambô e
  ao Cellbit.

## 5. Lições e próximos passos

O que aprendemos:

- Mais dados não resolvem. Numa versão anterior, 200.000 combates no lugar de 50.000 não
  mudaram o MAE além do ruído, e a curva de aprendizado de hoje também está plana.
- Jogar melhor não fecha a distância. Um planejador que joga o resto da luta para cada opção
  quase não mexeu na P(TPK) e custou milhares de vezes mais por luta.
- O gargalo é o que as features veem do meio da fronteira e o que o simulador aproxima no VD
  alto, não o modelo.

Próximos passos:

- Modelar as habilidades das ameaças de VD alto (regeneração, ações extras).
- Features que capturem a ordem das quedas, onde o erro ainda é de 13 a 24 pontos.
- Validar contra mesas reais: registrar encontros jogados e medir a calibração fora do
  simulador.
- Subir o gabarito de referência para 5.000 simulações por encontro (RF14).
- Risco por agente, para não esconder o jogador mais frágil atrás do agregado.
