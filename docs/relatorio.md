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
   nível de jogo λ próprio sorteado por encontro (ADR 0013), e o mestre tem um estilo: ao acaso,
   equilibrado (espalha os ataques, poupa quem está machucado, revida) ou focando sempre o agente
   de menos PV (ADR 0019). Um sorteador gera parties
   legais e encontros perto da fronteira de decisão, julgada pela física do combate, com as
   fichas das ameaças variadas em 40% deles (ADR 0011). Cada combate vira uma linha com 29 features calculadas antes da luta (seis delas resumem trilhas, cura, reações e surpresa, ADR 0014; as que olham as ameaças são tomadas uma a uma, para que mais uma ameaça nunca alivie o encontro, ADR 0015; as rodadas para derrubar jogam o turno inteiro de cada agente, ADR 0018; `gm_mercy` diz quanto o mestre poupa os agentes, ADR 0019) e os rótulos
   `tpk` e `any_agent_death`. O dataset tem 50.000 combates (detalhes no
   [data card](data_card.md)).
2. **Surrogate** (`src/ordem_tpk/model`): um modelo que aprende a probabilidade que o simulador
   produziria e responde em milissegundos. O modelo final é um gradient boosting com
   restrições monotônicas (mais dano das ameaças nunca baixa o risco, e mais uma ameaça nunca alivia o encontro), sem calibração por cima
   (ver resultados); explicamos cada previsão com SHAP.

Avaliação: split 80/20 por encontro (linhas com o mesmo vetor de features ficam do mesmo
lado), estratificado pelo rótulo; hiperparâmetros por validação cruzada agrupada de 5 dobras.
Além das métricas no teste, comparamos cada previsão com a probabilidade estimada por 500
simulações em 300 encontros de referência nunca vistos (MAE vs Monte Carlo) e por 1.000
simulações em dois conjuntos de VD alto (ameaças de VD 180 a 400): 200 encontros como o
sorteio os tira e 1.000 mantidos perto da fronteira.

## 3. Resultados

Teste com 10.000 encontros, rótulo TPK (`reports/metrics.json`), simulador completo (ADRs 0008
a 0013, 0016, 0017 e 0019), as features de mecânica (ADR 0014), as features de ameaça monótonas
(ADR 0015) e as rodadas com o turno prévio (ADR 0018):

| Modelo | ROC-AUC | PR-AUC | Brier | MAE vs MC |
|---|---|---|---|---|
| Regra do livro (logística só na razão VD/NEX) | 0,764 | 0,358 | 0,125 | 0,189 |
| Regressão logística, todas as features | 0,909 | 0,709 | 0,083 | 0,087 |
| Random forest | 0,931 | 0,766 | 0,076 | 0,077 |
| Boosting (final) | 0,935 | 0,778 | 0,072 | 0,060 |

Para P(morte): regra do livro com MAE 0,234, modelo final com 0,092.

**Por que os números pioraram em relação ao simulador antigo.** Com o simulador da ADR 0008 (sem
cura, reações, trilhas nem a política por softmax) o boosting tinha MAE 0,068 e ROC-AUC 0,959. A
taxa de TPK caiu de 0,54 para 0,28 e cada combate ficou com mais acaso: reações e cura viram
lutas, e o λ finito faz os dois lados errarem. Na referência, 29% dos encontros ficam entre 0,1
e 0,9 (eram 26%), e é ali que o modelo erra. Com só as 22 features de antes, o simulador
completo deixava o boosting em MAE 0,101 e ROC-AUC 0,933; as seis features da ADR 0014 trazem
de volta parte disso (0,084 e 0,943). Tomar as features de ameaça uma a uma (ADR 0015) leva o
MAE a 0,078 e o ROC-AUC a 0,939: o dataset foi regerado, porque o sorteio pela fronteira usa as
rodadas para derrubar, e a taxa de TPK do treino foi de 0,28 para 0,26. As correções do
simulador da ADR 0016 (contra-ataque sem treino, Ataque Especial dividido entre teste e dano,
Corpo Fechado) pediram dataset e modelos novos: MAE 0,078 de novo, ROC-AUC 0,936. Os rituais de
debuff e Sangue de Ferro (ADR 0017), as rodadas com o turno prévio (ADR 0018) e o estilo do
mestre (ADR 0019) mudaram o simulador, as features e o sorteio de uma vez. A taxa de TPK do treino
foi de 0,26 para 0,17, e a referência ficou mais fácil: 22% dos encontros entre 0,1 e 0,9 (eram
29%). Por isso o MAE de 0,060 e o ROC-AUC de 0,935 não se comparam direto com os de antes. O erro
por regime (`reports/experiments/evaluation.md`):

| Conjunto Monte Carlo | n | MAE | Saturados (p ≤ 0,02 ou ≥ 0,98) | Meio (0,02 < p < 0,98) | Faixa 0,1–0,9, IC 95% por bootstrap |
|---|---|---|---|---|---|
| Referência | 300 | 0,060 | 0,025 (189) | 0,120 (111) | 0,132 [0,109; 0,158] (67) |
| VD 180–400, como sorteados | 200 | 0,057 | 0,030 (173) | 0,235 (27) | 0,238 [0,155; 0,338] (15) |
| VD 180–400 perto da fronteira | 1.000 | 0,081 | 0,043 (758) | 0,200 (242) | 0,220 [0,193; 0,249] (154) |

- **O meio é o problema.** Nos 67 encontros da faixa 0,1–0,9 o modelo erra 13 pontos. O erro-padrão do gabarito, com 500 simulações, é no máximo 2,2
  pontos: quase todo esse erro é do modelo, não do gabarito. As features resumem o encontro em
  médias (dano esperado, rodadas para derrubar, dano extra das trilhas, cura possível), e o meio
  depende de coisas que elas não veem: quem cai primeiro, quem cura quem, um crítico na hora
  certa.
- **VD alto deixou de ser TPK certo.** Com o simulador antigo, 195 de 200 encontros sorteados com
  ameaça de VD 180+ eram saturados; agora são 173, e no conjunto perto da fronteira 242 de 1.000
  estão no meio. O erro ali (22 pontos na faixa 0,1–0,9) é o maior dos três conjuntos, e foi o
  único que as features de mecânica não baixaram: ali pesa o que o simulador só aproxima das
  ameaças.

**Ruído do gabarito e Brier.** O piso de ruído, a média de p(1−p) na referência, é 0,048: nenhum
modelo tem Brier abaixo disso num combate isolado. O Brier excedente (média de (previsto − p)²
na referência, o que o modelo ainda pode tirar) é 0,013 (0,017 na rodada anterior); no VD alto
perto da fronteira, 0,025 contra um piso de 0,034. No teste, Brier 0,072 e log loss 0,233.

**Calibração isotônica fora.** Saiu numa rodada anterior: o boosting cru e o calibrado tinham o
mesmo Brier e o mesmo MAE, e sem ela o SHAP decompõe exatamente a probabilidade mostrada. As
probabilidades expostas ficam limitadas a [0,005; 0,995]: com 500 simulações por encontro a
referência não distingue nada mais raro.

**As features de VD ficam.** Sem soma de VD, VD máximo e razão VD/NEX (mascaradas no treino), o
boosting vai de 0,060 para 0,063 de MAE na referência, com Brier de 0,072 para 0,074; no VD
alto perto da fronteira, de 0,081 para 0,094. Pesam menos que antes da ADR 0015 (0,084 para 0,100),
porque a maior Defesa e as rodadas por ameaça já carregam parte do que o VD dizia.

**O nível de jogo pesa.** Na média do |SHAP| para TPK, `party_tactics` é a 7ª feature de 29
(0,29), `gm_mercy` a 11ª (0,19) e `gm_tactics` a 14ª (0,17). A ADR 0013 previa tirar a coluna
do mestre se ela não pesasse; pesa, e fica. O piloto de sensibilidade
refeito com o catálogo real (`reports/policy_sensitivity_real.json`, ADR 0019, erro-padrão 0,003
por célula) mostra o mesmo: com o mestre sem piedade, o λ dos agentes muda a P(TPK) em 12 a 20
pontos e o do mestre em 3 a 11 (mais contra agentes descuidados). A piedade, com os agentes em
λ 5, tira até 5 pontos, mais quanto mais preciso o mestre; no mestre aleatório não muda nada.
Com as ameaças genéricas o mestre pesa mais: sem piedade, de 0,05 (aleatório) a 0,16 (∞) contra
agentes ótimos, e a piedade leva o mestre ∞ de 0,19 a 0,02.

**Mais uma ameaça nunca alivia** (ADR 0015). As restrições monotônicas valem por feature, e
cinco features de ameaça andavam para o lado seguro quando uma ameaça entrava (a Defesa média,
o dano do grupo e o das trilhas na média dos alvos, as rodadas calculadas desse dano médio e o
dano evitado por reação, que crescia com o número de ameaças). Com o grupo Calamidade contra um
carniçal da morte negra, somar um anárquico levava a P(TPK) de 0,944 para 0,737. Agora cada uma
é tomada ameaça por ameaça: maior Defesa, dano do grupo e das trilhas na ameaça mais
resistente, reação contra a ameaça que cada agente menos evita e rodadas somadas ameaça por
ameaça. Em 1.000 pares sorteados de um preset com e sem uma ameaça a mais, nenhuma feature anda
contra o sinal e a P(TPK) nunca cai (antes, 6 quedas em 600). O simulador também não ficou mais
fácil com uma ameaça a mais em nenhum de 600 pares (150 simulações cada, tolerância de três
erros-padrão).

**Generalização** (`reports/experiments/generalization.md`, E1):

- **Ameaças nunca vistas** (feral_hog, jaguar, blood_lady, police_chief, blood_titan e kerberos,
  VD 20 a 340, tiradas de todo o treino): nos encontros com elas o boosting perde pouco na
  referência (MAE 0,059 → 0,061, Brier 0,068 → 0,069 no teste) e mais no VD alto perto da
  fronteira (0,102 → 0,118). A logística fica em 0,074–0,075, e a random forest é a que mais
  perde.
- **Treino só com VD ≤ 80**: nos encontros de VD 100–140 do teste o Brier sobe de 0,073 para
  0,077 no boosting e de 0,078 para 0,086 na logística. No VD 180–400 perto da fronteira a
  logística quase não sente (0,097 → 0,099), o boosting vai a 0,263 e a random forest a 0,362.
  Árvores não extrapolam: fora do que viram, repetem a última folha.

O boosting é o melhor onde há dados e a logística é a mais segura onde não há. Mantivemos o
boosting como final pelo menor erro na região de treino (que cobre o VD alto), pelas restrições
monotônicas e pelo SHAP exato.

**Quantas simulações vale o modelo (E2).** Na referência, o Monte Carlo com N simulações novas
erra, contra o gabarito de 500: N = 1, 0,100; N = 5, 0,052; N = 10, 0,037; N = 30, 0,022;
N = 100, 0,012. O modelo erra 0,060, o equivalente a umas quatro simulações, em uns 6 ms com
SHAP. Uma simulação custa de 2 a 6 ms nesta máquina, conforme a carga, então o valor do modelo não é a velocidade: é a
resposta suave, as explicações e as varreduras de muitos encontros de uma vez. O botão de 1.000
simulações segue sendo a confirmação.

**Detector de fora do treino** (ADR 0010, `scripts/evaluate_ood.py`,
`reports/figures/ood_vs_error.png`). Na referência ele marca 1,3% dos encontros, e o escore não
acompanha o erro (Spearman −0,08; AUROC 0,56 para separar erros acima de 10 pontos). Nos 66
encontros com as ameaças aproximadas contra parties de NEX alto, marca os 66, com MAE 0,069, e o
escore anda ao contrário do erro (Spearman −0,33): longe do treino, esses encontros são em
geral TPK certo, fáceis de acertar. Estar longe do treino não levou a um erro maior.

**Registro de experimentos** (RF17, `reports/experiments/summary.md`):

- **Curva de aprendizado**: com 1.000 combates o boosting já fica à frente da logística (MAE
  0,082 e 0,093); com 5.000, 0,069 contra 0,088, e o boosting chega a 0,059 com 40.000; a
  logística para em 0,087–0,092.
- **Ablação** (MAE do boosting / da logística): só a razão do livro, 0,190 / 0,189; + PV e
  Defesa, 0,136 / 0,150; + dano esperado por rodada, 0,097 / 0,120; só os atributos crus, 0,092
  / 0,127; sem as duas features de rodadas, 0,067 / 0,090; sem as seis de mecânica, 0,070 /
  0,099; todas, 0,059 / 0,087.
- **Estabilidade** (3 sementes): o boosting varia ±0,002 no ROC-AUC e ±0,001 no Brier, com MAE
  0,059 nas três; as cinco features mais importantes no SHAP são as mesmas nas três (rodadas
  para cada lado derrubar o outro, VD máximo, dano do grupo na ameaça que ele menos fere e maior
  Defesa das ameaças), com Spearman médio de 0,968 entre as ordens completas.

**Quatro vezes mais dados não ajudam.** Numa rodada anterior do simulador, com 200.000 combates
no lugar de 50.000, o MAE na referência foi de 0,084 para 0,079, mas o intervalo da diferença
inclui zero, e o meio da fronteira não mudou. A curva de aprendizado já está plana depois de uns 40.000 combates. O
arquivo vai de 11 MB para 38 MB. Ficamos com 50.000.

**Jogar melhor não fecha a distância.** Testamos um planejador que, em cada decisão do grupo,
joga o resto da luta várias vezes para cada opção e fica com a melhor (Monte Carlo raso, sem
árvore). A P(TPK) quase não mexeu. Calamidade contra dois Carniçais Pretos da Morte foi de 0,63
para 0,56, com os intervalos de 95% se sobrepondo ([0,55; 0,70] e [0,48; 0,64]); a escolha
gulosa dá 0,51. NEX 50 contra Carniçal e Viajante continua em 1,00. O que caiu foi a chance de
alguém morrer, de 0,94 para 0,77. Cada luta custa de 1.000 a 8.000 vezes uma luta normal. Com as
ações que o simulador tem hoje, jogar mais esperto não é o que falta. (Medido com 150 lutas por
caso, antes do estilo do mestre da ADR 0019.)

**Quatro vezes mais dados não ajudam.** Numa rodada anterior do simulador, com 200.000 combates
no lugar de 50.000, o MAE na referência foi de 0,084 para 0,079, mas o intervalo da diferença
inclui zero, e o meio da fronteira não mudou. A curva de aprendizado já está plana depois de uns 40.000 combates. O
arquivo vai de 11 MB para 38 MB. Ficamos com 50.000.

**Jogar melhor não fecha a distância.** Testamos um planejador que, em cada decisão do grupo,
joga o resto da luta várias vezes para cada opção e fica com a melhor (Monte Carlo raso, sem
árvore). A P(TPK) quase não mexeu. Calamidade contra dois Carniçais Pretos da Morte foi de 0,63
para 0,56, com os intervalos de 95% se sobrepondo ([0,55; 0,70] e [0,48; 0,64]); a escolha
gulosa dá 0,51. NEX 50 contra Carniçal e Viajante continua em 1,00. O que caiu foi a chance de
alguém morrer, de 0,94 para 0,77. Cada luta custa de 1.000 a 8.000 vezes uma luta normal. Com as
ações que o simulador tem hoje, jogar mais esperto não é o que falta. (Medido com 150 lutas por
caso, antes do estilo do mestre da ADR 0019.)

## 4. Análise ética

**Viés dos dados.** Todo o dado é sintético e herda as escolhas do simulador e do sorteio. O
simulador tem um recorte dos poderes de classe, trilhas, maldições, rituais, reações, cura e
Sanidade (ADRs 0008, 0009 e 0012), mas não modela posicionamento, cobertura, fuga nem a maior
parte das habilidades especiais das criaturas. Contra ameaças cuja força está numa habilidade
não modelada, o risco para a party tende a sair **subestimado**. As 22 ameaças de VD 180 a 400
estão no treino com essas habilidades só aproximadas (`approximated_threats`), e 40% das fichas
do treino são variações que o livro não imprimiu, de propósito (ADR 0011). A política de decisão
usa as mesmas heurísticas para todos, com mais ou menos cuidado conforme o λ (ADR 0013); do
lado do mestre há três estilos (ADR 0019), mas o de mesa equilibrada é uma utilidade inventada
aqui, não medida em mesas. A versão pública usa ameaças genéricas por VD, sem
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
- Features que capturem melhor o meio da fronteira, onde o erro ainda é de 13 a 22 pontos: as
  médias não veem quem cai primeiro.
- Validar contra mesas reais: registrar encontros jogados (party, ameaças, desfecho) e medir a
  calibração fora do simulador.
- Aumentar o gabarito de referência para 5.000 simulações por encontro (RF14).
- Risco por agente, para não esconder o jogador mais frágil atrás do agregado.
