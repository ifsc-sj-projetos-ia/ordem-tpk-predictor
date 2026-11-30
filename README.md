# ordem-tpk-predictor

Preditor da probabilidade de TPK em encontros de Ordem Paranormal RPG (1ª edição). O mestre
informa a party e as ameaças e recebe a chance de o encontro derrubar todos os agentes, para
balancear o combate antes da sessão. Projeto da disciplina de Inteligência Artificial do IFSC.

## Problema e motivação

A única ferramenta que o livro dá ao mestre é uma conta: soma de VD das ameaças dividida pela
soma de NEX dos agentes (livro p. 177), que classifica o combate como fácil, equilibrado ou
difícil. Ela ignora quase tudo que decide uma luta: PV e Defesa de cada lado, quanto dano cada
um causa no outro, quantos agentes existem para dividir os golpes. O resultado é que um
encontro "equilibrado" pode ser um passeio ou um TPK.

Este projeto responde com um número: P(TPK) e P(pelo menos uma morte) para aquele encontro.
Como não existe base de dados de mesas reais, um simulador Monte Carlo das regras de combate
gera os encontros, e um modelo de aprendizado de máquina treinado nesses dados (um
*surrogate* do simulador) responde na hora, sem precisar simular de novo.

## Dados

Os dados são **simulados**, não coletados. Resumo (detalhes, vieses e usos proibidos no
[data card](docs/data_card.md)):

- **Fonte**: o simulador de `src/ordem_tpk/rules`, com os números de regra em `configs/` (cada
  um com a página do livro). As ameaças vêm do catálogo local com as fichas reais
  (`livro/creatures.yaml`, nunca versionado) ou, na versão pública, de ameaças genéricas por VD
  derivadas delas (`configs/generic_threats.yaml`, ADR 0004).
- **Sorteio**: party de 1 a 5 agentes, NEX 5% a 99%, fichas legais pelas regras de criação,
  1 a 12 ameaças de VD 10 a 400. O encontro fica quando está perto da fronteira de decisão pela
  física do combate (rodadas para cada lado derrubar o outro), com 30% de caudas; em 40% dos
  encontros as fichas das ameaças variam em torno das impressas, para o modelo aprender pela
  ficha e não pelo VD (ADR 0011). As 17 ameaças que um combate só de ataques não representa
  ficam de fora (ADRs 0003 e 0007).
- **Variáveis**: 29 features conhecidas antes do combate (party, ameaças, features cruzadas
  como dano esperado por rodada e rodadas para cada lado derrubar o outro, o nível de jogo de
  cada lado, ADR 0013, quanto o mestre poupa os agentes, ADR 0019, e resumos de trilhas, cura,
  reações e surpresa, ADR 0014). Rótulos: `tpk` e
  `any_agent_death`, eventos 0/1 de um combate.
- **Tratamento**: 50.000 combates, taxa de TPK de 0,17 (0,12 em NEX 5–10%, 0,15 a 0,22 de NEX
  15% em diante), balanceada no sorteio, sem pesos. Split treino/teste 80/20 **por encontro** (linhas com o mesmo vetor de
  features ficam do mesmo lado), estratificado pelo rótulo. Um conjunto de referência separado
  (300 encontros × 500 simulações) dá a probabilidade "verdadeira" do simulador.

## Modelo e resultados

Quatro modelos, o mesmo split e o mesmo teste (10.000 encontros nunca vistos), com o simulador
completo (ADRs 0008 a 0013, 0016, 0017 e 0019) e as features das ADRs 0014, 0015 e 0018. O modelo final é um gradient boosting com restrições monotônicas
(mais dano das ameaças nunca diminui o risco, e mais uma ameaça nunca alivia o encontro, ADR 0015), hiperparâmetros escolhidos por validação cruzada
agrupada e as probabilidades do próprio boosting, limitadas a [0,005; 0,995].

**TPK**

| Modelo | ROC-AUC | PR-AUC | Brier | MAE vs Monte Carlo |
|---|---|---|---|---|
| Regra do livro (só a razão VD/NEX, p. 177) | 0,764 | 0,358 | 0,125 | 0,189 |
| Regressão logística | 0,909 | 0,709 | 0,083 | 0,087 |
| Random forest | 0,931 | 0,766 | 0,076 | 0,077 |
| **Boosting (final)** | **0,935** | **0,778** | **0,072** | **0,060** |

**Pelo menos uma morte**

| Modelo | ROC-AUC | PR-AUC | Brier | MAE vs Monte Carlo |
|---|---|---|---|---|
| Regra do livro | 0,758 | 0,481 | 0,167 | 0,234 |
| Regressão logística | 0,880 | 0,750 | 0,120 | 0,130 |
| Random forest | 0,903 | 0,791 | 0,111 | 0,119 |
| **Boosting (final)** | **0,908** | **0,803** | **0,106** | **0,092** |

MAE vs Monte Carlo é o erro médio absoluto entre a probabilidade prevista e a estimada com 500
simulações em cada um de 300 encontros de referência. Por regime
([reports/experiments/evaluation.md](reports/experiments/evaluation.md)):

| Conjunto Monte Carlo | n | MAE | Saturados (p ≤ 0,02 ou ≥ 0,98) | Meio, 0,1 ≤ p ≤ 0,9 [IC 95%] |
|---|---|---|---|---|
| Referência | 300 | 0,060 | 0,025 (189) | 0,132 [0,109; 0,158] (67) |
| VD 180–400, como sorteados | 200 | 0,057 | 0,030 (173) | 0,238 [0,155; 0,338] (15) |
| VD 180–400 perto da fronteira | 1.000 | 0,081 | 0,043 (758) | 0,220 [0,193; 0,249] (154) |

Leitura honesta:

- O aprendizado de máquina vence a regra do livro com folga: o erro médio contra o simulador
  cai de 19 para 6 pontos percentuais.
- O erro subiu em relação ao simulador sem cura e reações (MAE 0,068 antes). Cada combate agora
  tem mais acaso (reações, cura, escolhas por softmax) e há mais encontros no meio. As seis
  features da ADR 0014 (dano extra das trilhas, cura, primeiros socorros, dano evitado por
  reação e o lado surpreendido) baixaram o MAE de 0,101 para 0,084 e o meio da referência de 17
  para 15 pontos. Tomar as features de ameaça uma a uma (ADR 0015) levou o MAE a 0,078, com o
  meio dentro do mesmo intervalo. As correções do simulador da ADR 0016 (contra-ataque sem
  treino, Ataque Especial dividido, Corpo Fechado) mantiveram o MAE em 0,078, com ROC-AUC de
  0,939 para 0,936 e o meio de 0,148 para 0,151, dentro do intervalo. Com os rituais de debuff e
  Sangue de Ferro (ADR 0017), as rodadas com o turno prévio (ADR 0018) e o estilo do mestre (ADR
  0019), o dataset e a referência mudaram: a taxa de TPK do treino caiu para 0,17 e só 22% da
  referência fica no meio (eram 29%). O MAE foi a 0,060 e o meio a 0,132, mas parte disso é a
  referência mais fácil, não o modelo melhor. O meio ainda fica muito acima do ruído do gabarito
  (erro-padrão de até 2,2 pontos por encontro), e o meio do VD alto perto da fronteira está em
  22 pontos.
- Mais uma ameaça nunca baixa a P(TPK) do modelo: em 1.000 pares sorteados de um preset com e
  sem uma ameaça a mais, nenhuma queda (antes da ADR 0015, 6 em 600).
- A regressão logística fica atrás do boosting (0,087 contra 0,060), mas é a que melhor
  extrapola: treinada só com VD ≤ 80, erra 0,099 nas ameaças de VD 180–400 perto da fronteira,
  contra 0,263 do boosting e 0,362 da random forest (E1b). O boosting fica como final pelo menor
  erro dentro da região de treino, pelas restrições monotônicas e pelo SHAP exato.
- O nível de jogo pesa: no SHAP do boosting, `party_tactics` é a 7ª feature de 29,
  `gm_mercy` a 11ª e `gm_tactics` a 14ª (ADRs 0013 e 0019). As duas rodadas para derrubar são
  a 1ª e a 2ª, o VD máximo a 3ª.
- O modelo imita o simulador. Nada aqui mostra quanto um encontro mata numa mesa real.

Experimentos ([reports/experiments/summary.md](reports/experiments/summary.md) e
[generalization.md](reports/experiments/generalization.md), `make experiments generalization`):

- **Sem as features de VD** (soma, máximo e razão VD/NEX), o boosting piora pouco na referência
  (0,060 para 0,063) e mais no VD alto perto da fronteira (0,081 para 0,094): elas ficam. Sem as
  seis features de mecânica, de 0,059 para 0,070.
- **Calibração isotônica** saiu numa rodada anterior: não mudava o Brier nem o MAE, e sem ela o
  SHAP decompõe exatamente a probabilidade mostrada.
- **Ameaças nunca vistas** (E1a, seis ameaças de VD 20 a 340 tiradas do treino): nos encontros
  com elas o boosting perde pouco na referência (0,059 → 0,061) e mais no VD alto perto da
  fronteira (0,102 → 0,118).
- **Orçamento de simulação** (E2): o modelo (MAE 0,060) fica entre 1 simulação (0,100) e 5
  (0,052), o equivalente a umas quatro simulações novas, em ~6 ms com SHAP. Uma simulação
  custa de 2 a 6 ms, conforme a carga da máquina, então o Monte Carlo de 1.000 simulações segue sendo a confirmação.

O relatório completo está em [docs/relatorio.md](docs/relatorio.md).

![Curvas de calibração](docs/figures/calibration_curves.png)

![Importância SHAP para TPK](docs/figures/shap_importance_tpk.png)

## Como executar

Requisitos: [uv](https://docs.astral.sh/uv/). Tudo roda em CPU, sem internet depois do
`uv sync` e sem o livro.

```sh
uv sync          # instala as dependências
make hooks       # ativa os hooks do git
```

| Comando | O que faz |
|---|---|
| `make verify` | Lint, tipos, testes e cobertura de 100% (o mesmo que o CI roda) |
| `make data` | Gera o dataset de treino (`N=50000` combates, semente 0) |
| `make reference` | Gera o conjunto de referência Monte Carlo (300 encontros × 500 simulações) |
| `make train` | Treina os modelos e grava `models/tpk_predictor.joblib`, `reports/metrics.json` e as figuras |
| `make experiments` | Curva de aprendizado, ablação e estabilidade (`reports/experiments/`); são 14 treinos completos do boosting, uns 20 s cada numa CPU de 12 núcleos livre |
| `make reproduce-small` | Pipeline inteiro em escala pequena, só com as ameaças genéricas |
| `make data-generic reference-generic train-generic` | O mesmo pipeline só com as ameaças genéricas: grava `models/tpk_predictor_generic.joblib` e `reports/generic/` |
| `make serve` | Sobe a API e a interface React construída em <http://127.0.0.1:8000> |
| `make demo-check` | Confere em menos de 60 s que a demo abre nesta máquina |
| `make mlflow-ui` | Abre os runs registrados no MLflow em <http://127.0.0.1:5000> |

`make data` e `make reference` usam `livro/creatures.yaml` quando ele existe; sem ele, as
ameaças genéricas.

### Como reproduzir

Numa máquina limpa, sem o livro:

```sh
make reproduce-small
```

Gera 5.000 combates e 100 encontros de referência × 200 simulações com
`configs/generic_threats.yaml`, imprime o SHA-256 dos dois arquivos, treina os quatro modelos e
imprime a tabela de métricas. Saídas em `data/raw/small.parquet`,
`data/reference/small.parquet`, `models/small/` e `reports/small/`, separadas do run completo.
Levou uns 2 minutos numa CPU de 12 núcleos; conte com alguns minutos a mais numa máquina de laboratório. Rodado duas vezes, deu os mesmos hashes e
as mesmas métricas. Resultado esperado (catálogo genérico, escala pequena, então os números
não são os da tabela acima):

```text
469acb92daccd3086da79585c0c6b6e4219442e81da92f28f685810a6789c581 data/raw/small.parquet
670ba7d2508a95740d22e017925b7377f23af02e678a2518ed3b0970707ecec1 data/reference/small.parquet

label           model                ROC-AUC  PR-AUC   Brier log loss MAE vs MC
tpk             rulebook               0.765   0.345   0.128    0.399     0.206
tpk             logistic               0.914   0.697   0.086    0.273     0.101
tpk             random_forest          0.924   0.720   0.083    0.269     0.097
tpk             boosting_calibrated    0.926   0.732   0.081    0.254     0.067
any_agent_death rulebook               0.744   0.523   0.181    0.532     0.251
any_agent_death logistic               0.864   0.746   0.135    0.418     0.129
any_agent_death random_forest          0.888   0.770   0.126    0.390     0.133
any_agent_death boosting_calibrated    0.897   0.786   0.119    0.370     0.098
```

Para os números da tabela acima: `make data reference train` com o catálogo real (local),
`make high-vd evaluation` para os conjuntos de VD alto e `make experiments generalization` para o
registro de experimentos. A chave `boosting_calibrated` das tabelas é o boosting final; o nome
ficou pelo contrato da API.

### Ver os runs no MLflow

Cada geração de dataset, treino e experimento fica registrado no MLflow, num SQLite local
(`mlflow.db`) com os arquivos em `mlruns/`. Os dois ficam fora do git. Para ver:

```sh
make mlflow-ui   # http://127.0.0.1:5000
```

| Experimento no MLflow | Vem de | O que guarda |
|---|---|---|
| `dataset` | `make data`, `reference`, `high-vd` | Linhas, sementes, todas as configurações de amostragem, taxa de TPK por faixa de NEX, tempo, SHA-256 do parquet |
| `training` | `make train`, `train-generic` | Um run por treino e um filho por modelo: hiperparâmetros, restrições monotônicas, features, catálogo, ROC-AUC, Brier, log loss e MAE vs Monte Carlo dos dois rótulos; `metrics.json`, figuras e o `.joblib` |
| `experiments` | `make experiments`, `evaluation`, `generalization` | Um filho por experimento, com a tag `experiment`; a curva de aprendizado vira métrica por passo (linhas de treino); os relatórios `.md` e `.json` vão junto |

Todo run leva o commit, se havia mudança não commitada (`git_dirty`) e a versão do simulador
(hash de `configs/` e `src/ordem_tpk/rules`). Os de treino levam também o SHA-256 do dataset,
o que liga cada modelo ao run que gerou seus dados. Para gravar em outro lugar, defina
`MLFLOW_TRACKING_URI`. O MLflow vem no grupo `train` do uv; uma máquina que só serve a demo
pode instalar sem ele com `uv sync --no-group train`.

### Notebooks

O estudo do modelo está em `notebooks/`, com as saídas salvas: dados (`01_dados`), comparação
de modelos (`02_modelos`), SHAP (`03_explicacao`) e experimentos (`04_experimentos`). Eles leem
os modelos, os relatórios e o MLflow já gerados, sem retreinar. Depois de um retreino:

```sh
make notebooks   # executa os quatro e regrava as saídas (~1 min)
```

## Demo

O mestre monta a party (classe, NEX, atributos, arma, proteção e grau de ataque) e o
encontro (ameaças e quantidades) e vê:

- P(TPK) e P(pelo menos uma morte) previstas pelo modelo, com os fatores SHAP que mais pesam;
- a classificação do livro (p. 177): soma de VD / soma de NEX como fácil, equilibrado ou difícil;
- o nível de jogo dos agentes (casuais, atentos, otimizados) e o estilo do mestre (aleatório,
  equilibrado, otimizado, ADR 0019), que mudam a previsão na hora;
- um botão que confirma com 1000 simulações Monte Carlo ao vivo, lado a lado com o modelo e
  com o tempo gasto.

Atributos, arma e proteção são validados pelas regras de criação; os erros aparecem em
português na tela. Tudo roda em CPU, num único núcleo.

### Um modelo por catálogo

Cada catálogo de ameaças tem o seu modelo: `models/tpk_predictor.joblib` (catálogo real, só
local) e `models/tpk_predictor_generic.joblib` (catálogo genérico). A demo e a API carregam o
modelo do catálogo ativo; se só existir o do outro catálogo, tratam o modelo como ausente e
seguem com o Monte Carlo, com um aviso. O modelo do catálogo real erra muito nas ameaças
genéricas (num encontro, 16,5% contra 69,6% do Monte Carlo), por isso nunca é usado no lugar
do outro. Os modelos não são versionados; antes da demo, gere os dois:

```sh
make data reference train                            # catálogo real (precisa de livro/)
make data-generic reference-generic train-generic    # catálogo genérico, ~1 min em 12 núcleos
make demo-check                                      # confere o modelo do catálogo ativo
```

Métricas do modelo genérico (50.000 combates, 300 encontros de referência × 500 simulações):

```text
label           model                ROC-AUC  PR-AUC   Brier log loss MAE vs MC
tpk             rulebook               0.745   0.327   0.132    0.410     0.189
tpk             logistic               0.913   0.700   0.086    0.274     0.084
tpk             random_forest          0.932   0.764   0.078    0.251     0.069
tpk             boosting_calibrated    0.936   0.773   0.075    0.238     0.051
any_agent_death rulebook               0.737   0.489   0.183    0.536     0.244
any_agent_death logistic               0.879   0.763   0.128    0.395     0.123
any_agent_death random_forest          0.902   0.801   0.118    0.366     0.106
any_agent_death boosting_calibrated    0.909   0.819   0.111    0.346     0.077
```

### API e interface React

`make serve` (ou `uv run python -m ordem_tpk.api`) sobe a API do [contrato](docs/api.md) e a
interface já construída (`web/dist`) em <http://127.0.0.1:8000>; na máquina da demo basta o uv, sem
Node. Medido num único núcleo (`taskset -c 0`, WSL2, catálogo genérico, 2026-11-29), pela rede
local: `/api/encounter/predict` em ~15 ms (mediana; máximo 58 ms) e
`/api/encounter/simulate` com 1.000 simulações em 0,15 a 0,26 s.

### Rodar localmente

Não precisa de permissão de administrador: o uv instala no diretório do usuário e baixa o
Python certo sozinho.

```sh
# Linux/macOS (no Windows: powershell -c "irm https://astral.sh/uv/install.ps1 | iex")
curl -LsSf https://astral.sh/uv/install.sh | sh
uv sync
make serve       # ou: uv run python -m ordem_tpk.api
```

Abra <http://127.0.0.1:8000>. Sem o modelo do catálogo ativo (veja acima), a interface avisa e
segue só com a simulação Monte Carlo. O catálogo de ameaças ativo é `livro/creatures.yaml` se
existir na máquina, senão `configs/generic_threats.yaml`.

### Interface web (React)

A interface nova fica em `web/` (Vite, React, TypeScript, Tailwind) e abre na tela de previsão
em `/`. Ela fala com o backend só pelos endpoints de `docs/api.md`.

O `web/dist` já construído vai versionado: o backend serve a interface em `/` e a API em
`/api` no mesmo processo, então qualquer máquina roda a demo só com o uv, sem Node e offline. O Node só é
necessário para mudar a interface:

```sh
make web-install   # npm ci
make web-dev       # http://localhost:5173, com /api encaminhado para 127.0.0.1:8000
make web-verify    # tipos, lint, testes e build
make web-build     # gera web/dist (faça commit dele depois de mudar a interface)
```

Sem backend rodando, `make web-dev` usa dados de exemplo e mostra o selo "dados de exemplo";
`VITE_API=mock` força isso também num build. O tema claro abre com `?tema=claro`.

### Plano B: Google Colab

Se a máquina não deixar instalar nada, abra um notebook no Colab e rode:

```sh
!pip install -q uv
!git clone <url-do-repositório> && cd ordem-tpk-predictor && uv sync
!cd ordem-tpk-predictor && nohup uv run python -m ordem_tpk.api &
```

e exponha a porta 8000 com um túnel (por exemplo `npx localtunnel --port 8000`). Se o túnel
falhar, as funções de `ordem_tpk.demo` rodam direto numa célula do notebook.

## Limitações e uso responsável

- **O número é do simulador.** O modelo foi validado contra o mesmo simulador que gerou os
  dados; não houve validação com mesas reais.
- **Mecânicas que faltam.** O simulador tem um recorte dos poderes, trilhas, maldições,
  rituais, reações, cura e Sanidade (ADRs 0008, 0009 e 0012), mas não tem posicionamento,
  cobertura, fuga nem a maior parte das habilidades especiais das ameaças: contra ameaças cuja
  força está numa habilidade não modelada, o risco tende a sair baixo demais.
- **Ameaças aproximadas.** As 22 ameaças de VD 180 a 400 estão no treino, mas as habilidades
  especiais delas (regeneração, auras, ações extras) o simulador só aproxima
  (`approximated_threats`, ADR 0011).
- **Fora do treino.** O modelo só viu NEX 5% a 99%, 1 a 5 agentes e as 50 ameaças sorteáveis.
  Fora disso, confie no Monte Carlo, não na previsão.
- **Apoio, não veredito.** O número não substitui a conversa da mesa nem o combinado da sessão
  zero sobre letalidade. Use para proteger a party, não para garantir mortes.

Detalhes em [docs/relatorio.md](docs/relatorio.md) e no [data card](docs/data_card.md).

## Estrutura

| Caminho | Conteúdo |
|---|---|
| `src/ordem_tpk/rules/` | Regras de combate e simulação Monte Carlo |
| `src/ordem_tpk/dataset/` | Sorteio de encontros e geração do dataset simulado |
| `src/ordem_tpk/model/` | Features, treino, avaliação e predição |
| `src/ordem_tpk/experiments/` | Curva de aprendizado, ablação e estabilidade (RF17) |
| `src/ordem_tpk/demo/` | Lógica da demo, testada sem o navegador |
| `src/ordem_tpk/catalog/` | Leitura do catálogo de ameaças (real ou genérico) |
| `scripts/` | Pontos de entrada: gerar dados, treinar, rodar experimentos |
| `configs/` | Números de regra, com a página do livro de cada um |
| `data/raw/` | Saída do simulador |
| `data/reference/` | Encontros simulados muitas vezes, usados como referência na avaliação |
| `models/` | Modelos treinados |
| `reports/` | Métricas, figuras e o resumo dos experimentos |
| `src/ordem_tpk/api/` | API (FastAPI) que serve o modelo, o simulador e a interface |
| `web/` | Interface React (previsão e estatísticas do modelo) |
| `docs/` | Relatório, data card, requisitos, figuras e ADRs (`docs/adr/`) |

Arquivos de `data/` e `models/` não são versionados: são reproduzíveis pelos scripts com
semente fixa.

## Licença

MIT, só para o código. Ordem Paranormal é propriedade de Rafael Lange (Cellbit) e da Jambô
Editora. Este repositório contém apenas código e números de regra com referência de página,
não o conteúdo do livro nem as fichas das criaturas (ADR 0001).
