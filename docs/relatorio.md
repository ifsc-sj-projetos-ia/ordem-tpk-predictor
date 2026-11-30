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
   página, com um recorte dos poderes de classe, trilhas, maldições e rituais, reações,
   surpresa, Sanidade e cura (ADRs 0008, 0009 e 0012). Cada lado escolhe por softmax, com um
   nível de jogo λ próprio sorteado por encontro (ADR 0013). Um sorteador gera parties
   legais e encontros perto da fronteira de decisão, julgada pela física do combate, com as
   fichas das ameaças variadas em 40% deles (ADR 0011). Cada combate vira uma linha com 22 features calculadas antes da luta e os rótulos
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

Teste com 10.000 encontros, rótulo TPK (`reports/metrics.json`), simulador completo (ADRs 0008
a 0013):

| Modelo | ROC-AUC | PR-AUC | Brier | MAE vs MC |
|---|---|---|---|---|
| Regra do livro (logística só na razão VD/NEX) | 0,792 | 0,548 | 0,159 | 0,247 |
| Regressão logística, todas as features | 0,916 | 0,811 | 0,103 | 0,126 |
| Random forest | 0,930 | 0,841 | 0,095 | 0,119 |
| Boosting (final) | 0,933 | 0,848 | 0,092 | 0,101 |

Para P(morte): regra do livro com MAE 0,247, modelo final com 0,121.

**Por que os números pioraram em relação à rodada anterior.** Com o simulador da ADR 0008 (sem
cura, reações, trilhas nem a política por softmax) o boosting tinha MAE 0,068 e ROC-AUC 0,959. A
taxa de TPK caiu de 0,54 para 0,28 e cada combate ficou com mais acaso: reações e cura viram
lutas, e o λ finito faz os dois lados errarem. Na referência, 29% dos encontros ficam entre 0,1
e 0,9 (eram 26%), e é ali que o modelo erra. O erro por regime
(`reports/experiments/evaluation.md`):

| Conjunto Monte Carlo | n | MAE | Saturados (p ≤ 0,02 ou ≥ 0,98) | Meio (0,02 < p < 0,98) | Faixa 0,1–0,9, IC 95% por bootstrap |
|---|---|---|---|---|---|
| Referência | 300 | 0,101 | 0,055 (174) | 0,164 (126) | 0,173 [0,144; 0,202] (88) |
| VD 180–400, como sorteados | 200 | 0,040 | 0,019 (176) | 0,187 (24) | 0,190 [0,126; 0,258] (20) |
| VD 180–400 perto da fronteira | 1.000 | 0,091 | 0,048 (732) | 0,207 (268) | 0,215 [0,190; 0,241] (178) |

- **O meio é o problema.** Nos 88 encontros da faixa 0,1–0,9 o modelo erra 17 pontos. O
  erro-padrão do gabarito, com 500 simulações, é no máximo 2,2 pontos: quase todo esse erro é do
  modelo, não do gabarito. As features resumem o encontro em médias (dano esperado, rodadas para
  derrubar), e o meio depende de coisas que elas não veem: quem cai primeiro, quem cura quem,
  um crítico na hora certa.
- **VD alto deixou de ser TPK certo.** Com o simulador antigo, 195 de 200 encontros sorteados com
  ameaça de VD 180+ eram saturados; agora são 176, e no conjunto perto da fronteira 268 de 1.000
  estão no meio. O erro ali (21 pontos na faixa 0,1–0,9) é o maior dos três conjuntos.

**Ruído do gabarito e Brier.** O piso de ruído, a média de p(1−p) na referência, é 0,061: nenhum
modelo tem Brier abaixo disso num combate isolado. O Brier excedente (média de (previsto − p)²
na referência, o que o modelo ainda pode tirar) é 0,030; no VD alto perto da fronteira, 0,029
contra um piso de 0,038. No teste, Brier 0,092 e log loss 0,290.

**Calibração isotônica fora.** Saiu numa rodada anterior: o boosting cru e o calibrado tinham o
mesmo Brier e o mesmo MAE, e sem ela o SHAP decompõe exatamente a probabilidade mostrada. As
probabilidades expostas ficam limitadas a [0,005; 0,995]: com 500 simulações por encontro a
referência não distingue nada mais raro.

**As features de VD ficam.** Sem soma de VD, VD máximo e razão VD/NEX (mascaradas no treino), o
boosting vai de 0,101 para 0,118 de MAE na referência e de 0,092 para 0,097 de Brier; no VD alto
perto da fronteira, de 0,091 para 0,103.

**O nível de jogo pesa.** Na média do |SHAP| para TPK, `party_tactics` é a 6ª feature de 22
(0,27) e `gm_tactics` a 11ª (0,17), à frente do dano do grupo por rodada e dos PV. A ADR 0013
previa tirar a coluna do mestre se ela não pesasse; pesa, e fica. O piloto de sensibilidade
com o catálogo real (`reports/policy_sensitivity_real.json`) mostra o mesmo: o λ dos agentes
muda a P(TPK) em 21 a 24 pontos, o do mestre em 3 a 6.

**Generalização** (`reports/experiments/generalization.md`, E1):

- **Ameaças nunca vistas** (feral_hog, jaguar, blood_lady, police_chief, blood_titan e kerberos,
  VD 20 a 340, tiradas de todo o treino): nos encontros com elas o boosting quase não perde (MAE
  0,107 → 0,110 na referência, Brier 0,096 → 0,097 no teste, 0,103 → 0,108 no VD alto perto da
  fronteira). A logística fica em 0,141 → 0,143, e a random forest é a que mais perde.
- **Treino só com VD ≤ 80**: nos encontros de VD 100–140 do teste o Brier sobe de 0,096 para
  0,102 no boosting e de 0,109 para 0,112 na logística. No VD 180–400 perto da fronteira a
  logística quase não sente (0,106 → 0,117), o boosting vai a 0,332 e a random forest a 0,409.
  Árvores não extrapolam: fora do que viram, repetem a última folha.

O boosting é o melhor onde há dados e a logística é a mais segura onde não há. Mantivemos o
boosting como final pelo menor erro na região de treino (que cobre o VD alto), pelas restrições
monotônicas e pelo SHAP exato.

**Quantas simulações vale o modelo (E2).** Na referência, o Monte Carlo com N simulações novas
erra, contra o gabarito de 500: N = 1, 0,114; N = 5, 0,057; N = 10, 0,039; N = 30, 0,023;
N = 100, 0,014. O modelo erra 0,101, o equivalente a uma ou duas simulações, em ~5 ms com SHAP.
Uma simulação custa de 1 a 2 ms nesta máquina, então o valor do modelo não é a velocidade: é a
resposta suave, as explicações e as varreduras de muitos encontros de uma vez. O botão de 1.000
simulações segue sendo a confirmação.

**Detector de fora do treino** (ADR 0010, `scripts/evaluate_ood.py`,
`reports/figures/ood_vs_error.png`). Na referência ele marca 1,0% dos encontros, e o escore não
acompanha o erro (Spearman 0,05; AUROC 0,53 para separar erros acima de 10 pontos). Nos 66
encontros com as ameaças aproximadas contra parties de NEX alto, marca 94%, e ali o erro é
menor justamente nos marcados (MAE 0,031 contra 0,144): longe do treino, esses encontros são em
geral TPK certo, fáceis de acertar. Estar longe do treino não levou a um erro maior.

**Registro de experimentos** (RF17, `reports/experiments/summary.md`):

- **Curva de aprendizado**: com 1.000 combates a logística e o boosting empatam (MAE 0,132 e
  0,131); com 5.000 o boosting passa à frente (0,110 contra 0,132) e chega a 0,100 com 40.000; a
  logística para em 0,126–0,129.
- **Ablação** (MAE do boosting / da logística): só a razão do livro, 0,246 / 0,247; + PV e
  Defesa, 0,176 / 0,192; + dano esperado por rodada, 0,148 / 0,163; só os atributos crus, 0,132
  / 0,168; sem as duas features de rodadas, 0,111 / 0,139; todas, 0,100 / 0,126.
- **Estabilidade** (3 sementes): o boosting varia ±0,001 em todas as métricas (MAE 0,099); as
  cinco features mais importantes no SHAP são as mesmas nas três (rodadas para cada lado
  derrubar o outro, VD máximo, NEX médio e razão VD/NEX), com Spearman médio de 0,983 entre as
  ordens completas.

## 4. Análise ética

**Viés dos dados.** Todo o dado é sintético e herda as escolhas do simulador e do sorteio. O
simulador tem um recorte dos poderes de classe, trilhas, maldições, rituais, reações, cura e
Sanidade (ADRs 0008, 0009 e 0012), mas não modela posicionamento, cobertura, fuga nem a maior
parte das habilidades especiais das criaturas. Contra ameaças cuja força está numa habilidade
não modelada, o risco para a party tende a sair **subestimado**. As 22 ameaças de VD 180 a 400
estão no treino com essas habilidades só aproximadas (`approximated_threats`), e 40% das fichas
do treino são variações que o livro não imprimiu, de propósito (ADR 0011). A política de decisão
usa as mesmas heurísticas para todos, com mais ou menos cuidado conforme o λ (ADR 0013): mede
quão bem a mesa joga, não o estilo dela. A versão pública usa ameaças genéricas por VD, sem
imunidades nem habilidades; dois encontros com a mesma soma de VD podem ter riscos muito
diferentes.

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

- Modelar as habilidades das ameaças de VD alto (regeneração, ações extras), que hoje o
  simulador só aproxima.
- Features que capturem melhor o meio da fronteira, onde o erro é de ~17 pontos: o dano
  esperado médio não vê quem cai primeiro nem quanto a cura e as reações seguram.
- Validar contra mesas reais: registrar encontros jogados (party, ameaças, desfecho) e medir a
  calibração fora do simulador.
- Aumentar o gabarito de referência para 5.000 simulações por encontro (RF14).
- Risco por agente, para não esconder o jogador mais frágil atrás do agregado.
