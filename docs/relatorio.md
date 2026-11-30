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
   página, com um recorte dos poderes de classe e rituais (ADR 0008). Um sorteador gera parties
   legais e encontros perto da fronteira de decisão, julgada pela física do combate, com as
   fichas das ameaças variadas em 40% deles (ADR 0011). Cada combate vira uma linha com 20 features calculadas antes da luta e os rótulos
   `tpk` e `any_agent_death`. O dataset tem 50.000 combates (detalhes no
   [data card](data_card.md)).
2. **Surrogate** (`src/ordem_tpk/model`): um modelo que aprende a probabilidade que o simulador
   produziria e responde em milissegundos. O modelo final é um gradient boosting com
   restrições monotônicas (mais dano das ameaças nunca baixa o risco), sem calibração por cima
   (ver resultados); explicamos cada previsão com SHAP.

Avaliação: split 80/20 por encontro (linhas com o mesmo vetor de features ficam do mesmo
lado), estratificado pelo rótulo; hiperparâmetros por validação cruzada agrupada de 5 dobras.
Além das métricas no teste, comparamos cada previsão com a probabilidade estimada por 500
simulações em 300 encontros de referência nunca vistos (MAE vs Monte Carlo) e por 1.000
simulações em dois conjuntos de VD alto (ameaças de VD 180 a 400): 200 encontros como o
sorteio os tira e 1.000 mantidos perto da fronteira.

## 3. Resultados

**Versão do simulador destes números.** Vêm da rodada feita com o simulador da ADR 0008
(poderes de classe, modificações de item e rituais de dano), antes das reações, da surpresa e
das trilhas (ADR 0009) e do detector de fora do treino (ADR 0010). Não são os finais: o
simulador segue mudando, e o retreino final refaz tudo com `make data reference high-vd train
evaluation experiments generalization` (e os alvos `-generic`).

Teste com 10.001 encontros, rótulo TPK (`reports/metrics.json`):

| Modelo | ROC-AUC | PR-AUC | Brier | MAE vs MC |
|---|---|---|---|---|
| Regra do livro (logística só na razão VD/NEX) | 0,828 | 0,832 | 0,167 | 0,263 |
| Regressão logística, todas as features | 0,953 | 0,959 | 0,086 | 0,074 |
| Random forest | 0,957 | 0,963 | 0,082 | 0,075 |
| Boosting (final) | 0,959 | 0,966 | 0,080 | 0,068 |

Para P(morte): regra do livro com MAE 0,225, modelo final com 0,055.

**Por que os números pioraram em relação à versão anterior, e por que isso é bom.** Com os
poderes de classe (ADR 0008) o sorteio antigo ficou fácil demais: taxa de TPK de 0,16, de 0,34
em NEX baixo a 0,06 em NEX 90–99%, com 48% dos encontros longe da fronteira. Um teste cheio de
encontros óbvios dá métricas altas. O sorteio novo (ADR 0011) põe a maior parte dos encontros
onde o desfecho está em jogo (taxa de TPK 0,54), então o mesmo modelo erra mais no teste. A
comparação justa é nos mesmos conjuntos Monte Carlo, antes e depois
(`reports/experiments/evaluation.md`; "antes" é o modelo treinado com o sorteio antigo no
simulador novo):

| Conjunto Monte Carlo | n | Antes | Depois |
|---|---|---|---|
| Referência do sorteio antigo | 300 | 0,058 | 0,056 |
| Referência do sorteio novo | 300 | 0,073 | 0,068 |
| … saturados (p ≤ 0,02 ou ≥ 0,98) | 183 | 0,040 | 0,028 |
| … meio (0,02 < p < 0,98) | 117 | 0,125 | 0,129 |
| … faixa 0,1–0,9, IC 95% por bootstrap | 78 | 0,147 [0,122; 0,173] | 0,159 [0,129; 0,190] |
| VD 180–400, como sorteados | 200 | 0,020 | 0,015 |
| … saturados / meio | 195 / 5 | 0,009 / 0,463 | 0,006 / 0,383 |
| VD 180–400 perto da fronteira | 1.000 | 0,038 | 0,016 |
| … saturados / meio | 952 / 48 | 0,026 / 0,286 | 0,008 / 0,179 |

- **Onde melhorou**: nas ameaças de VD alto, que agora estão no treino. O erro cai pela metade
  (0,038 → 0,016) e, nos 48 encontros não saturados delas, de 0,286 para 0,179. O simulador já
  lia a ficha, não o VD; faltava o sorteio mostrar essas fichas ao modelo.
- **Onde não mudou**: no meio da referência os dois modelos empatam (intervalos sobrepostos);
  o erro ali é de uns 15 pontos. É o limite das features atuais, não do sorteio.
- **Quase todo encontro com ameaça de VD 180+ é TPK certo** no simulador (195 de 200 como
  sorteados). O modelo acerta esses, mas o "meio" deles é raro e o erro ali é grande.

**Ruído do gabarito e Brier.** O piso de ruído, a média de p(1−p) na referência nova, é 0,053:
nenhum modelo tem Brier abaixo disso num combate isolado. O Brier excedente (o que o modelo
ainda pode tirar, média de (previsto − p)² na referência) é 0,0168 depois e 0,0176 antes; no VD
alto perto da fronteira, 0,0034 depois e 0,0130 antes. No teste, Brier 0,080 e log loss 0,259
contra um piso de ~0,053.

**Calibração isotônica saiu.** O boosting cru e o calibrado têm o mesmo Brier (0,0801 e 0,0802)
e log loss (0,2586) no teste, e MAE 0,068 contra 0,069 na referência. A calibração não pagou o
custo (cinco ajustes a mais no treino e uma função em degraus por cima), e sem ela o SHAP
decompõe exatamente a probabilidade mostrada. As probabilidades expostas ficam limitadas a
[0,005; 0,995]: com 500 simulações por encontro a referência não distingue nada mais raro.

**As features de VD ficam.** Sem soma de VD, VD máximo e razão VD/NEX (mascaradas no treino), o
boosting vai de 0,068 para 0,075 de MAE na referência e de 0,080 para 0,084 de Brier; no VD alto
perto da fronteira, de 0,016 para 0,019. Mesmo com as fichas variadas, o VD ainda carrega
informação que as outras features não têm (o perfil de ataques da ficha, por exemplo).

**A regressão logística continua perto do boosting**, e extrapola melhor. Dentro da região de
treino ela erra 0,074 contra 0,068 do boosting. Os experimentos de generalização
(`reports/experiments/generalization.md`, E1):

- **Ameaças nunca vistas** (feral_hog, jaguar, blood_lady, police_chief, blood_titan e kerberos,
  VD 20 a 340, tiradas de todo o treino): nos encontros com elas, o boosting e a logística não
  perdem nada na referência (0,067 e 0,079, contra 0,068 e 0,078 treinando com elas) nem no
  teste (Brier 0,079 contra 0,078). Nas de VD alto perto da fronteira o boosting vai de 0,014 a
  0,026 e a logística fica em 0,012; a random forest é a que mais perde (0,028 → 0,036).
- **Treino só com VD ≤ 80**: nos encontros de VD 100–140 do teste o Brier sobe de 0,092 para
  0,105 no boosting e de 0,099 para 0,119 na logística. No VD 180–400 perto da fronteira a
  logística quase não sente (0,015 → 0,017), o boosting vai a 0,069 e a random forest a 0,127.
  Árvores não extrapolam: fora do que viram, repetem a última folha.

Por isso o sorteio importa mais que o modelo: o boosting é o melhor onde há dados e a
logística é a mais segura onde não há. Mantivemos o boosting como final pelo menor erro na
região de treino (que agora cobre o VD alto), pelas restrições monotônicas e pelo SHAP exato.

**Quantas simulações vale o modelo (E2).** Na referência nova, o Monte Carlo com N simulações
novas erra, contra o gabarito de 500: N = 1, 0,106; N = 5, 0,055; N = 10, 0,038; N = 30, 0,020;
N = 100, 0,015. O modelo erra 0,068, o equivalente a umas 3 simulações, em ~6 ms com SHAP. Uma
simulação custa ~0,3 ms nesta máquina, então o modelo não ganha do simulador em velocidade: o
valor dele é a resposta suave, as explicações e as varreduras de muitos encontros de uma vez. O
botão de 1.000 simulações (~0,3 s) segue sendo a confirmação.

**Registro de experimentos** (RF17, `reports/experiments/summary.md`):

- **Curva de aprendizado**: com 1.000 combates a logística e o boosting empatam (MAE 0,089 e
  0,088); a partir de 5.000 o boosting passa à frente (0,070 contra 0,076) e chega a 0,067 com
  25.000; a logística para em 0,073–0,074.
- **Ablação** (MAE do boosting / da logística): só a razão do livro, 0,261 / 0,263; + PV e
  Defesa, 0,157 / 0,167; + dano esperado por rodada, 0,083 / 0,096; só os atributos crus, 0,107
  / 0,137; sem as duas features de rodadas, 0,068 / 0,083; todas, 0,067 / 0,074.
- **Estabilidade** (3 sementes): o boosting varia ±0,001 em todas as métricas (MAE 0,067); as
  cinco features mais importantes no SHAP são as mesmas nas três (rodadas para cada lado
  derrubar o outro, VD máximo, dano do grupo por rodada e razão VD/NEX), com Spearman médio de
  0,986 entre as ordens completas.

## 4. Análise ética

**Viés dos dados.** Todo o dado é sintético e herda as escolhas do simulador e do sorteio. O
simulador tem um recorte dos poderes de classe e um ritual de dano por círculo (ADR 0008), mas
não modela trilhas, cura, Sanidade, posicionamento, cobertura, fuga, reações defensivas nem a
maior parte das habilidades especiais das criaturas. Sem cura e reações, o risco para a party
tende a sair **superestimado**; contra ameaças cuja força é dano mental ou uma habilidade não
modelada, **subestimado**. As 22 ameaças de VD 180 a 400 estão no treino com essas habilidades
só aproximadas (`approximated_threats`), e 40% das fichas do treino são variações que o livro
não imprimiu, de propósito (ADR 0011). A política de alvo é fixa (todos focam o inimigo de pé com menos PV) e pode ser menos
tática que um mestre. A versão pública usa ameaças genéricas por VD, sem imunidades nem
habilidades; dois encontros com a mesma soma de VD podem ter riscos muito diferentes.

**Limitações.** O modelo é validado contra o mesmo simulador que gerou os dados
(circularidade): as métricas mostram que ele imita o simulador, não que prevê mortes numa mesa
real, e não houve validação com mesas. O gabarito de referência usa 500 simulações por
encontro, com erro-padrão de até 2,2 pontos; parte do "erro" medido é ruído do próprio gabarito,
e 3% contra 6% podem ser a mesma coisa. Dezessete ameaças ficam fora do sorteio (ADRs 0003 e
0007) e o modelo não vale para elas.

**Cuidados de uso.**

- O número apoia a decisão do mestre e o combinado da sessão zero sobre letalidade; não encerra
  a conversa ("a IA disse que estava equilibrado") nem substitui o improviso.
- A mesma informação serve para proteger ou para caçar a party. A ferramenta escolhe proteger:
  não existe busca por um P(TPK) alvo.
- Um P(TPK) baixo pode esconder um encontro perigoso para um único agente frágil.
- Longe do treino (detector da ADR 0010) o modelo extrapola. O número dele continua sendo a
  resposta principal e a simulação ao lado serve de conferência: na avaliação do detector, estar
  longe do treino não levou a um erro maior.
- Propriedade intelectual: a licença MIT cobre só o código. Ordem Paranormal pertence à Jambô e
  ao Cellbit; as fichas reais ficam só na máquina local (ADR 0001).

## 5. Próximos passos

- Modelar as mecânicas que mais mudam o risco: reações defensivas, cura e as habilidades das
  ameaças de VD alto (regeneração, ações extras), que hoje o simulador só aproxima.
- Features que capturem melhor o meio da fronteira, onde o erro ainda é de ~15 pontos: o
  dano esperado médio subestima a ameaça única e grande que derruba um agente por vez.
- Validar contra mesas reais: registrar encontros jogados (party, ameaças, desfecho) e medir a
  calibração fora do simulador.
- Aumentar o gabarito de referência para 5.000 simulações por encontro (RF14).
- Risco por agente, para não esconder o jogador mais frágil atrás do agregado.
