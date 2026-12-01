# Relatório: preditor de TPK para Ordem Paranormal

Projeto da disciplina de Inteligência Artificial (IFSC).

## 1. Escopo e requisitos básicos

O usuário é o mestre de uma mesa de Ordem Paranormal RPG (1ª edição) que quer balancear um
combate antes da sessão. Os requisitos completos estão em [requisitos.md](requisitos.md);
os funcionais básicos são:

1. **RF01**: dada uma party e as ameaças, mostrar P(TPK) e P(alguma morte), a classificação do
   livro (p. 177) ao lado e os fatores que mais pesam.
2. **RF01**: um botão que confirma com 1.000 simulações Monte Carlo, com IC 95%.
3. **RF03**: parties e cenários prontos.
4. **RF04**: demo só com CPU, offline, sem o livro nem o catálogo real.
5. **RF14–RF17**: avaliação contra baselines, reprodução com um comando, data card e registro
   de experimentos.

## 2. Abordagem

Não existe base de mesas reais com encontros e desfechos, então o projeto gera a sua.

1. **Simulador** (`src/ordem_tpk/rules`): as regras de combate do livro em Python puro, com
   cada número em `configs/` citando a página, mais um recorte de poderes, trilhas, rituais,
   reações, Sanidade e cura. Cada lado escolhe por softmax com um nível de jogo λ sorteado
   (ADR 0013), e o mestre tem um de três estilos (ADR 0019).
2. **Dataset**: um sorteador gera parties legais e encontros perto da fronteira de decisão
   (ADR 0011). Cada combate vira uma linha com 29 features calculadas antes da luta e os rótulos
   `tpk` e `any_agent_death`. São 50.000 combates; o [data card](data_card.md) conta como.
3. **Modelo** (`src/ordem_tpk/model`): um `HistGradientBoostingClassifier` com restrições
   monotônicas (mais dano das ameaças nunca baixa o risco, mais uma ameaça nunca alivia o
   encontro, ADR 0015), explicado por SHAP. Tiramos a calibração isotônica porque o modelo
   cru e o calibrado empatavam, e sem ela o SHAP decompõe exatamente a probabilidade mostrada,
   limitada a [0,005; 0,995].

Os baselines são a regra do livro (uma logística só na razão VD/NEX) e uma regressão logística
com todas as features; a random forest entra como alternativa de árvores.

O split é 80/20 por encontro (linhas com o mesmo vetor de features ficam do mesmo lado),
estratificado pelo rótulo. Os hiperparâmetros saem de uma busca em grade com validação cruzada
agrupada de 5 dobras, pontuada por log loss, sobre 27 combinações: `learning_rate` ∈ {0,025;
0,05; 0,1}, `max_leaf_nodes` ∈ {7; 15; 31} e `max_iter` ∈ {300; 600; 1.200}. Nos dois rótulos e
nos dois catálogos ganhou passo 0,025, 15 folhas e 1.200 árvores (a tabela da validação cruzada
fica em `labels.<rótulo>.grid_search`, em `reports/metrics.json` e
`reports/generic/metrics.json`).

As 15 folhas ficaram no meio do que a grade testou. Passo e número de árvores ficaram na borda
porque um compensa o outro: metade do passo com o dobro de árvores dá quase o mesmo log loss, e
a busca anda por uma crista plana. Um teste fora da grade, passo 0,0125 com 2.400 árvores,
melhorou o log loss em menos de um décimo de erro-padrão. As melhores combinações ficam a menos
de um erro-padrão umas das outras, então o ganho sobre os parâmetros anteriores está dentro do
ruído da validação cruzada. Mais dados também ajudariam pouco: o MAE vai de 0,060 com 25.000
linhas a 0,058 com 40.000.

Além do teste, comparamos cada previsão com a probabilidade estimada por 500 simulações em 300
encontros de referência nunca vistos (MAE vs Monte Carlo) e por 1.000 simulações em dois
conjuntos com ameaças de VD 180 a 400: 200 encontros como o sorteio os tira e 1.000 mantidos
perto da fronteira.

## 3. Resultados

Usamos métricas de probabilidade (Brier, log loss, MAE contra o Monte Carlo) e não acurácia ou
F1 porque o produto é um número entre 0 e 1. Um modelo pode acertar o lado do 0,5 e ainda dizer
30% onde o certo é 70%.

Teste com 10.000 encontros, rótulo TPK (`reports/metrics.json`):

| Modelo | ROC-AUC | PR-AUC | Brier | MAE vs MC |
|---|---|---|---|---|
| Regra do livro (logística só na razão VD/NEX) | 0,764 | 0,358 | 0,125 | 0,189 |
| Regressão logística, todas as features | 0,909 | 0,709 | 0,083 | 0,087 |
| Random forest | 0,931 | 0,766 | 0,076 | 0,077 |
| Boosting (final) | 0,935 | 0,780 | 0,072 | 0,059 |

Para P(morte), a regra do livro erra 0,234 contra o Monte Carlo e o modelo final 0,088. A
versão atual do simulador é mais difícil de prever que as primeiras (mais acaso com cura,
reações e o λ finito; a taxa de TPK do treino foi de 0,54 a 0,17 ao longo das versões), então
estes números não se comparam com os das ADRs antigas.

Erro por regime (`reports/experiments/evaluation.md`), com IC 95% por bootstrap na faixa do meio:

| Conjunto Monte Carlo | n | MAE | Saturados (p ≤ 0,02 ou ≥ 0,98) | Faixa 0,1–0,9 [IC 95%] (n) |
|---|---|---|---|---|
| Referência | 300 | 0,059 | 0,023 (189) | 0,140 [0,117; 0,167] (67) |
| VD 180–400, como sorteados | 200 | 0,051 | 0,022 (173) | 0,240 [0,157; 0,336] (15) |
| VD 180–400 perto da fronteira | 1.000 | 0,074 | 0,036 (758) | 0,219 [0,192; 0,248] (154) |

O erro está no meio. Nos encontros saturados o modelo erra 2 a 4 pontos; na faixa 0,1–0,9, 14
pontos na referência e 22 a 24 no VD alto. O gabarito tem erro-padrão de no máximo 2,2 pontos,
então quase todo esse erro é do modelo. As features resumem o encontro em médias, e o meio
depende de quem cai primeiro e de um crítico na hora certa.

O piso de ruído do Brier na referência é 0,048, e o excedente, o que o modelo ainda pode
tirar, 0,013.

O boosting é o melhor onde há dados, e a logística é a mais segura onde não há. Treinada só com
VD ≤ 80, ela quase não piora no VD alto perto da fronteira (MAE 0,097 → 0,099), e o boosting vai
a 0,266, porque árvores repetem a última folha fora do que viram. Ficamos com o boosting pelo
menor erro na região de treino (que cobre o VD alto), pelas restrições monotônicas e pelo SHAP
exato.

Os estudos mais longos ficam fora daqui: generalização e quantas simulações o modelo vale (E2,
cerca de quatro) em `reports/experiments/generalization.md`; curva de aprendizado, ablação e
estabilidade em `reports/experiments/summary.md`; detector de fora do treino na ADR 0010;
monotonicidade com os 1.000 pares de ameaça a mais na ADR 0015; sensibilidade ao nível de jogo
na ADR 0019.

## 4. Análise ética e limitações

### Vieses

1. **Circularidade.** O modelo aprende o simulador, não mesas reais, e nenhuma métrica deste
   relatório vem de encontros jogados.
2. **Sorteio.** O que entra no treino é escolha nossa (ADRs 0005 e 0011): fichas montadas com
   foco (80% dos agentes focam o atributo de ataque, arma entre as 3 melhores), patente suposta a
   partir do NEX e encontros guardados perto da fronteira. Ficam pouco representados agentes mal
   montados, a party de um agente só (7% das linhas), NEX 5–10% (6%), ameaças de VD 180+ (13%) e
   os encontros fáceis ou perdidos demais (só 30% das linhas ficam fora da faixa da fronteira).
3. **Política de decisão.** Agentes e mestre escolhem por softmax sobre as mesmas heurísticas,
   com um λ sorteado (ADR 0013), e o mestre tem três estilos (ADR 0019); jogadores e mestres reais
   decidem de outro jeito. O modelo põe os três estilos sempre em ordem, e o Monte Carlo nem
   sempre: contra o Viajante, o Monte Carlo dá 0,54 / 0,61 / 1,00 (aleatório / equilibrado /
   otimizado) e o modelo 0,29 / 0,33 / 0,50.
4. **O que o simulador deixa de fora.** Não há mapa (flanco, cobertura, caído), manobras, fuga
   nem poderes fora do combate; as habilidades das 22 ameaças de VD 180 a 400 são só aproximadas.
   Contra uma ameaça cuja força está no que falta, o risco sai **subestimado**.
5. **Onde o erro se concentra.** MAE de 0,059 no geral, mas 0,140 na faixa 0,1–0,9 da referência
   e 0,219 no VD alto perto da fronteira. O detector de fora do treino (ADR 0010) mede distância
   aos dados de treino, não o tamanho do erro: marca 1,3% da referência (n = 300) e todos os 66
   encontros com ameaças de habilidades aproximadas, mas a correlação de Spearman entre o escore e
   o erro absoluto fica em −0,10, e a AUROC para erro acima de 10 pontos, perto de 0,5
   (`scripts/evaluate_ood.py`, `reports/figures/ood_vs_error.png`).
6. **Parties canônicas.** Nos 112 pares de party canônica contra uma ou duas ameaças, o modelo
   erra 0,039 em média contra o Monte Carlo, mas 6 pares erram mais de 20 pontos (ADR 0018).
7. **Catálogo público.** A versão pública só tem 8 ameaças genéricas sorteáveis, uma por VD de 10
   a 140, sem imunidades nem habilidades. Dois encontros com a mesma soma de VD podem ter riscos
   bem diferentes que ela não vê.

O gabarito usa 500 simulações por encontro (3% contra 6% pode ser a mesma coisa), e as 17
ameaças fora do sorteio (ADRs 0003 e 0007) ficam fora do que o modelo cobre.

### Cuidados no uso

- A ferramenta é para proteger a mesa, não para afinar um TPK, e por isso não tem busca por um
  P(TPK) alvo. O número apoia o combinado da sessão zero sobre letalidade, não encerra a conversa.
- Fora da região de treino, confie no botão de Monte Carlo mais que no número do modelo.
- Um P(TPK) baixo pode esconder um encontro perigoso para um único agente frágil.
- Propriedade intelectual: a licença MIT cobre só o código. Ordem Paranormal pertence à Jambô e
  ao Cellbit.

### Privacidade

O dataset é sintético e o projeto não coleta dado pessoal. A API responde a cada pedido sem
guardar estado, sem banco, sessão nem registro das parties enviadas. As fichas reais do livro
ficam só na máquina de quem as tem (ADR 0001).

## 5. Lições e próximos passos

Mais dados não resolvem (200.000 combates no lugar de 50.000 não mudaram o MAE além do ruído
numa versão anterior), e jogar melhor também não. Um planejador que joga o resto da luta para
cada opção quase não mexeu na P(TPK) e custou milhares de vezes mais. O gargalo é o que as
features veem do meio da fronteira e o que o simulador aproxima no VD alto.

Próximos passos: modelar as habilidades das ameaças de VD alto; features que capturem a ordem
das quedas; registrar encontros jogados em mesas reais e medir a calibração fora do simulador;
subir o gabarito para 5.000 simulações por encontro (RF14); risco por agente, para não esconder o
jogador mais frágil atrás do agregado.
