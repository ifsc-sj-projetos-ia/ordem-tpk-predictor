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
   (ADR 0011), com a razão VD/NEX até 2,5, o que põe no sorteio as lutas difíceis do livro e as
   que passam delas (ADR 0020). Cada encontro é lutado 20 vezes (ADR 0021), e cada combate vira
   uma linha com 29 features calculadas antes da luta e os rótulos `tpk` e `any_agent_death`.
   São 20.000 encontros e 400.000 combates; o [data card](data_card.md) conta como.
3. **Modelo** (`src/ordem_tpk/model`): um `HistGradientBoostingClassifier` com restrições
   monotônicas (mais dano das ameaças nunca baixa o risco, mais uma ameaça nunca alivia o
   encontro, ADR 0015), explicado por SHAP. Tiramos a calibração isotônica porque o modelo
   cru e o calibrado empatavam, e sem ela o SHAP decompõe exatamente a probabilidade mostrada,
   limitada a [0,005; 0,995].

Os baselines são a regra do livro (uma logística só na razão VD/NEX) e uma regressão logística
com todas as features; a random forest entra como alternativa de árvores.

O split é 80/20 por encontro (linhas com o mesmo vetor de features, como os 20 combates de um
encontro, ficam do mesmo lado), estratificado pelo rótulo. O treino junta os combates de cada
encontro e usa a contagem como peso (ADR 0021). Os hiperparâmetros saem de uma busca em grade
com validação cruzada agrupada de 5 dobras, pontuada por log loss, sobre 27 combinações:
`learning_rate` ∈ {0,025; 0,05; 0,1}, `max_leaf_nodes` ∈ {7; 15; 31} e `max_iter` ∈ {300; 600;
1.200}. No catálogo real ganhou passo 0,025, 31 folhas e 1.200 árvores nos dois rótulos; no
genérico, passo 0,05, 31 folhas e 600 árvores (a tabela da validação cruzada fica em
`labels.<rótulo>.grid_search`, em `reports/metrics.json` e `reports/generic/metrics.json`).

Passo e número de árvores se compensam: metade do passo com o dobro de árvores dá quase o mesmo
log loss, e a busca anda por uma crista plana. Por isso os dois catálogos pararam em pontos
diferentes dela. As 31 folhas ficaram na borda da grade, mas as cinco melhores combinações de
cada rótulo misturam 15 e 31 folhas e ficam a menos de um erro-padrão umas das outras. A escolha
pesa pouco.

Além do teste, comparamos cada previsão com a probabilidade estimada por 500 simulações em 300
encontros de referência nunca vistos (MAE vs Monte Carlo) e por 1.000 simulações em dois
conjuntos com ameaças de VD 180 a 400: 200 encontros como o sorteio os tira e 1.000 mantidos
perto da fronteira.

## 3. Resultados

Usamos métricas de probabilidade (Brier, log loss, MAE contra o Monte Carlo) e não acurácia ou
F1 porque o produto é um número entre 0 e 1. Um modelo pode acertar o lado do 0,5 e ainda dizer
30% onde o certo é 70%.

Teste com 4.000 encontros (80.000 combates), rótulo TPK (`reports/metrics.json`). A última
coluna diz quantas simulações novas do encontro erram o mesmo que o modelo contra a referência
(ADR 0021):

| Modelo | ROC-AUC | PR-AUC | Brier | Log loss | MAE vs MC | Simulações equivalentes |
|---|---|---|---|---|---|---|
| Regra do livro (logística só na razão VD/NEX) | 0,817 | 0,682 | 0,165 | 0,495 | 0,245 | 1,0 |
| Regressão logística, todas as features | 0,921 | 0,874 | 0,107 | 0,344 | 0,122 | 1,7 |
| Random forest | 0,939 | 0,903 | 0,096 | 0,306 | 0,105 | 2,2 |
| Boosting (final) | 0,946 | 0,913 | 0,089 | 0,280 | 0,078 | 4,1 |

Para P(morte), o boosting fica em ROC-AUC 0,926, PR-AUC 0,917, Brier 0,110, log loss 0,342, MAE
0,084 e 5,1 simulações equivalentes; a regra do livro erra 0,257 contra o Monte Carlo.

Estes números não se comparam com os de versões anteriores. Com a razão até 2,5, o treino e a
referência passaram a ter lutas difíceis, e a taxa de TPK do treino foi de 0,17 a 0,35. A
própria regra do livro foi de ROC-AUC 0,764 para 0,817 sem mudar nada nela.

O boosting vale umas 4 simulações novas do encontro, e o botão de 1.000 simulações continua sendo
a resposta de referência. O que o modelo acrescenta é a explicação de cada número pelo SHAP, as
garantias das restrições monotônicas e a resposta a muitas variações de "e se" de uma vez. Na
ADR 0022 demos ao modelo a fração de TPK de k simulações rápidas do encontro como feature. Esse
híbrido perdeu para uma média ponderada simples entre o modelo e as simulações, e o peso
ajustado mostrou o modelo agindo como um prior fixo que vale uns 4 combates.

### Estudos ainda da versão anterior

O erro por regime, a generalização e os estudos de `reports/experiments/` rodaram com o modelo
anterior (50.000 combates de um rótulo cada, razão até 1,5) e não foram refeitos depois do
retreino. Naquela versão o erro se concentrava no meio: 2 a 4 pontos nos encontros saturados,
14 na faixa 0,1–0,9 da referência e 22 a 24 no VD alto, quase todo do modelo e não do gabarito.
As features resumem o encontro em médias, e o meio depende de quem cai primeiro e de um crítico
na hora certa.

Na mesma versão, a logística treinada só com VD ≤ 80 quase não piorava no VD alto perto da
fronteira (MAE 0,097 → 0,099), e o boosting ia a 0,266, porque árvores repetem a última folha
fora do que viram. Ficamos com o boosting pelo menor erro na região de treino (que cobre o VD
alto), pelas restrições monotônicas e pelo SHAP exato.

Onde ficam: erro por regime em `reports/experiments/evaluation.md`; generalização em
`reports/experiments/generalization.md`; curva de aprendizado, ablação e estabilidade em
`reports/experiments/summary.md`; detector de fora do treino na ADR 0010; monotonicidade com os
1.000 pares de ameaça a mais na ADR 0015; sensibilidade ao nível de jogo na ADR 0019.

## 4. Análise ética e limitações

### Vieses

1. **Circularidade.** O modelo aprende o simulador, não mesas reais, e nenhuma métrica deste
   relatório vem de encontros jogados.
2. **Sorteio.** O que entra no treino é escolha nossa (ADRs 0005 e 0011): fichas montadas com
   foco (80% dos agentes focam o atributo de ataque, arma entre as 3 melhores), patente suposta a
   partir do NEX e encontros guardados perto da fronteira. Ficam pouco representados agentes mal
   montados, a party de um agente só (10% dos encontros), NEX 5–10% (9%) e os encontros fáceis
   ou perdidos demais (32% ficam fora da faixa da fronteira).
3. **Política de decisão.** Agentes e mestre escolhem por softmax sobre as mesmas heurísticas,
   com um λ sorteado (ADR 0013), e o mestre tem três estilos (ADR 0019); jogadores e mestres reais
   decidem de outro jeito. O modelo põe os três estilos sempre em ordem, e o Monte Carlo nem
   sempre: no piloto da versão anterior, contra o Viajante, o Monte Carlo deu 0,54 / 0,61 / 1,00
   (aleatório / equilibrado / otimizado) e o modelo 0,29 / 0,33 / 0,50.
4. **O que o simulador deixa de fora.** Não há mapa (flanco, cobertura, caído), manobras, fuga
   nem poderes fora do combate; as habilidades das 22 ameaças de VD 180 a 400 são só aproximadas.
   Contra uma ameaça cuja força está no que falta, o risco sai **subestimado**.
5. **Onde o erro se concentra.** O modelo atual erra 0,078 em média na referência. Na versão
   anterior, que errava 0,059, o erro chegava a 0,140 na faixa 0,1–0,9 da referência e a 0,219
   no VD alto perto da fronteira. O detector de fora do treino (ADR 0010) mede distância aos
   dados de treino, não o tamanho do erro: com o modelo anterior, marcava 1,3% da referência
   (n = 300) e todos os 66 encontros com ameaças de habilidades aproximadas, mas a correlação de
   Spearman entre o escore e o erro absoluto ficava em −0,10, e a AUROC para erro acima de 10
   pontos, perto de 0,5 (`scripts/evaluate_ood.py`, `reports/figures/ood_vs_error.png`).
6. **Parties canônicas.** Nos 112 pares de party canônica contra uma ou duas ameaças, um modelo
   anterior errava 0,039 em média contra o Monte Carlo, mas 6 pares erravam mais de 20 pontos
   (ADR 0018).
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

Mais dados não resolvem. 200.000 combates no lugar de 50.000 não mudaram o MAE além do ruído
numa versão anterior, e lutar cada encontro 20 vezes, mesmo com o dobro do tempo de geração,
deixou o modelo em 4 a 5 simulações equivalentes (ADR 0021). Jogar melhor também não: um
planejador que joga o resto da luta para cada opção quase não mexeu na P(TPK) e custou milhares
de vezes mais. Simular na hora e entregar o resultado à árvore perdeu para a média ponderada
(ADR 0022). O gargalo é o que as features veem do meio da fronteira e o que o simulador aproxima
no VD alto.

Próximos passos: refazer os estudos de `reports/experiments/` com o modelo atual; modelar as
habilidades das ameaças de VD alto; features que capturem a ordem das quedas; registrar encontros jogados em mesas reais e medir a calibração fora do simulador;
subir o gabarito para 5.000 simulações por encontro (RF14); risco por agente, para não esconder o
jogador mais frágil atrás do agregado.
