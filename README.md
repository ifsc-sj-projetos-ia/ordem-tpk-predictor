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
  física do combate (rodadas para cada lado derrubar o outro), com 12% de caudas; em 40% dos
  encontros as fichas das ameaças variam em torno das impressas, para o modelo aprender pela
  ficha e não pelo VD (ADR 0011). As 17 ameaças que um combate só de ataques não representa
  ficam de fora (ADRs 0003 e 0007).
- **Variáveis**: 20 features conhecidas antes do combate (party, ameaças e features cruzadas
  como dano esperado por rodada e rodadas para cada lado derrubar o outro). Rótulos: `tpk` e
  `any_agent_death`, eventos 0/1 de um combate.
- **Tratamento**: 50.000 combates, taxa de TPK de 0,54 (0,22 em NEX 5–10%, 0,39 a 0,61 de NEX
  15% em diante), balanceada no sorteio, sem pesos. Split treino/teste 80/20 **por encontro** (linhas com o mesmo vetor de
  features ficam do mesmo lado), estratificado pelo rótulo. Um conjunto de referência separado
  (300 encontros × 500 simulações) dá a probabilidade "verdadeira" do simulador.

## Modelo e resultados

**Versão do simulador destes números.** Vêm da rodada feita com o simulador da ADR 0008
(poderes de classe, modificações de item e rituais de dano), antes das reações, da surpresa e
das trilhas (ADR 0009) e do detector de fora do treino (ADR 0010). Não são os finais: o
simulador segue mudando, e o retreino final refaz tudo com `make data reference high-vd train
evaluation experiments generalization` (e os alvos `-generic`).

Quatro modelos, o mesmo split e o mesmo teste (10.001 encontros nunca vistos). O modelo final é
um gradient boosting com restrições monotônicas (mais dano das ameaças nunca diminui o risco),
hiperparâmetros escolhidos por validação cruzada agrupada e as probabilidades do próprio
boosting, limitadas a [0,005; 0,995].

**TPK**

| Modelo | ROC-AUC | PR-AUC | Brier | MAE vs Monte Carlo |
|---|---|---|---|---|
| Regra do livro (só a razão VD/NEX, p. 177) | 0,828 | 0,832 | 0,167 | 0,263 |
| Regressão logística | 0,953 | 0,959 | 0,086 | 0,074 |
| Random forest | 0,957 | 0,963 | 0,082 | 0,075 |
| **Boosting (final)** | **0,959** | **0,966** | **0,080** | **0,068** |

**Pelo menos uma morte**

| Modelo | ROC-AUC | PR-AUC | Brier | MAE vs Monte Carlo |
|---|---|---|---|---|
| Regra do livro | 0,825 | 0,898 | 0,148 | 0,225 |
| Regressão logística | 0,950 | 0,976 | 0,082 | 0,067 |
| Random forest | 0,953 | 0,978 | 0,080 | 0,061 |
| **Boosting (final)** | **0,956** | **0,979** | **0,078** | **0,055** |

MAE vs Monte Carlo é o erro médio absoluto entre a probabilidade prevista e a estimada com 500
simulações em cada um de 300 encontros de referência. Estes números não se comparam com os de
versões anteriores: o sorteio agora concentra os encontros perto da fronteira, onde errar é
mais fácil (ADR 0011). A comparação justa, antes e depois, nos mesmos conjuntos Monte Carlo
([reports/experiments/evaluation.md](reports/experiments/evaluation.md)):

| Conjunto Monte Carlo | Antes (sorteio por faixas) | Depois (fronteira + fichas variadas) |
|---|---|---|
| Referência do sorteio antigo (300) | 0,058 | 0,056 |
| Referência do sorteio novo (300) | 0,073 | 0,068 |
| Só os do meio (0,1 ≤ p ≤ 0,9), referência nova | 0,147 [0,122; 0,173] | 0,159 [0,129; 0,190] |
| VD 180–400, como sorteados (200; 195 saturados) | 0,020 | 0,015 |
| VD 180–400 perto da fronteira (1.000) | 0,038 | 0,016 |
| … só os 48 não saturados | 0,286 | 0,179 |

Leitura honesta:

- O aprendizado de máquina vence a regra do livro com folga: o erro médio contra o simulador
  cai de 26 para 7 pontos percentuais.
- A regressão logística fica perto do boosting (MAE 0,074 contra 0,068) e é a que melhor
  extrapola: treinada só com VD ≤ 80, erra 0,017 nas ameaças de VD 180–400, contra 0,069 do
  boosting e 0,127 da random forest (E1). O boosting fica como final pelo menor erro dentro da
  região de treino, pelas restrições monotônicas e pelo SHAP exato.
- O ganho do novo sorteio está nas ameaças de VD alto, que agora estão no treino: o erro cai
  pela metade ali. Nos encontros do meio da referência os dois modelos empatam (os intervalos
  se sobrepõem); ali o erro ainda é de 15 pontos, e é o limite atual das features.
- O modelo imita o simulador. Nada aqui mostra quanto um encontro mata numa mesa real.

Experimentos ([reports/experiments/summary.md](reports/experiments/summary.md) e
[generalization.md](reports/experiments/generalization.md), `make experiments generalization`):

- **Sem as features de VD** (soma, máximo e razão VD/NEX), o boosting piora de 0,068 para 0,075
  de MAE: elas ficam.
- **Calibração isotônica** não mudou nada (MAE 0,069 com, 0,068 sem; Brier igual) e saiu: o
  SHAP agora decompõe exatamente a probabilidade mostrada.
- **Ameaças nunca vistas** (E1a, seis ameaças de VD 20 a 340 tiradas do treino): o boosting e a
  logística não perdem nada nos encontros com elas na referência (0,067 e 0,079); nas de VD alto
  perto da fronteira o boosting vai de 0,014 a 0,026, a logística fica em 0,012.
- **Orçamento de simulação** (E2): o modelo (MAE 0,068) fica entre 1 simulação (0,106) e 5
  (0,055), o equivalente a umas 3 simulações novas, em ~6 ms com SHAP. Uma simulação custa
  ~0,3 ms, então o Monte Carlo de 1.000 simulações (~0,3 s) segue sendo a confirmação.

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
Levou 21 s numa CPU de 12 núcleos; conte com poucos minutos numa máquina de laboratório. Rodado duas vezes, deu os mesmos hashes e
as mesmas métricas. Resultado esperado (catálogo genérico, escala pequena, então os números
não são os da tabela acima):

```text
28176dd6a8bb934727662c9f62512e159b62d6ea1fe6e8cb18f366bb4b875a4d data/raw/small.parquet
a58c535419b547bd82ae3c06cf381c0d7f13652531a6c1dbc2a29543a0b3fc5b data/reference/small.parquet

label           model                ROC-AUC  PR-AUC   Brier log loss MAE vs MC
tpk             rulebook               0.882   0.906   0.133    0.418     0.222
tpk             logistic               0.960   0.969   0.075    0.251     0.064
tpk             random_forest          0.964   0.975   0.073    0.239     0.070
tpk             boosting_calibrated    0.966   0.975   0.070    0.230     0.063
any_agent_death rulebook               0.854   0.927   0.133    0.417     0.200
any_agent_death logistic               0.946   0.973   0.081    0.265     0.054
any_agent_death random_forest          0.947   0.978   0.083    0.263     0.056
any_agent_death boosting_calibrated    0.947   0.977   0.083    0.267     0.048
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

## Demo

O mestre monta a party (classe, NEX, atributos, arma, proteção e grau de ataque) e o
encontro (ameaças e quantidades) e vê:

- P(TPK) e P(pelo menos uma morte) previstas pelo modelo, com os fatores SHAP que mais pesam;
- a classificação do livro (p. 177): soma de VD / soma de NEX como fácil, equilibrado ou difícil;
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
tpk             rulebook               0.865   0.890   0.142    0.443     0.222
tpk             logistic               0.958   0.968   0.077    0.255     0.072
tpk             random_forest          0.964   0.976   0.073    0.238     0.062
tpk             boosting_calibrated    0.967   0.978   0.071    0.229     0.055
any_agent_death rulebook               0.835   0.919   0.132    0.421     0.189
any_agent_death logistic               0.950   0.978   0.075    0.246     0.053
any_agent_death random_forest          0.958   0.984   0.071    0.229     0.048
any_agent_death boosting_calibrated    0.961   0.985   0.068    0.220     0.041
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
- **Mecânicas que faltam.** O simulador tem um recorte dos poderes e um ritual de dano por
  círculo (ADR 0008), mas não tem trilhas, cura, Sanidade, posicionamento, fuga e reações: o
  risco tende a sair alto demais contra ameaças físicas e baixo demais contra ameaças que ferem
  com dano mental ou habilidades não modeladas.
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
