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
  1 a 12 ameaças cuja soma de VD segue uma razão VD/NEX sorteada numa faixa por NEX (ADR 0005).
  Nove ameaças que um combate só de ataques não representa ficam de fora (ADR 0003).
- **Variáveis**: 20 features conhecidas antes do combate (party, ameaças e features cruzadas
  como dano esperado por rodada e rodadas para cada lado derrubar o outro). Rótulos: `tpk` e
  `any_agent_death`, eventos 0/1 de um combate.
- **Tratamento**: 50.000 combates, taxa de TPK de 0,36 a 0,46 por faixa de NEX (balanceada no
  sorteio, sem pesos). Split treino/teste 80/20 **por encontro** (linhas com o mesmo vetor de
  features ficam do mesmo lado), estratificado pelo rótulo. Um conjunto de referência separado
  (300 encontros × 500 simulações) dá a probabilidade "verdadeira" do simulador.

## Modelo e resultados

Quatro modelos, o mesmo split e o mesmo teste (9.973 encontros nunca vistos). O modelo final é
um gradient boosting com restrições monotônicas (mais dano das ameaças nunca diminui o risco)
e calibração isotônica, com hiperparâmetros escolhidos por validação cruzada agrupada.

**TPK**

| Modelo | ROC-AUC | PR-AUC | Brier | MAE vs Monte Carlo |
|---|---|---|---|---|
| Regra do livro (só a razão VD/NEX, p. 177) | 0,788 | 0,649 | 0,203 | 0,372 |
| Regressão logística | 0,970 | 0,958 | 0,067 | 0,048 |
| Random forest | 0,970 | 0,957 | 0,067 | 0,057 |
| **Boosting calibrado (final)** | **0,972** | **0,958** | **0,066** | **0,048** |

**Pelo menos uma morte**

| Modelo | ROC-AUC | PR-AUC | Brier | MAE vs Monte Carlo |
|---|---|---|---|---|
| Regra do livro | 0,776 | 0,764 | 0,205 | 0,362 |
| Regressão logística | 0,973 | 0,980 | 0,065 | 0,039 |
| Random forest | 0,972 | 0,979 | 0,066 | 0,043 |
| **Boosting calibrado (final)** | **0,974** | **0,979** | **0,064** | **0,036** |

MAE vs Monte Carlo é o erro médio absoluto entre a probabilidade prevista e a estimada com 500
simulações em cada encontro de referência. Leitura honesta:

- O aprendizado de máquina vence a regra do livro com folga: o erro médio contra o simulador
  cai de 37 para 5 pontos percentuais.
- A regressão logística fica quase empatada com o boosting. O sinal está nas features
  engenheiradas (dano esperado por rodada, rodadas para cada lado derrubar o outro), não na
  complexidade do modelo; o
  boosting empata no erro contra o Monte Carlo em TPK, ganha um pouco em morte e garante as
  direções monotônicas.
- O modelo imita o simulador. Nada aqui mostra quanto um encontro mata numa mesa real.

Curva de aprendizado, ablação de features e estabilidade entre sementes
([reports/experiments/summary.md](reports/experiments/summary.md), `make experiments`):

- **Curva de aprendizado**: a logística chega a ROC-AUC 0,968 com só 1.000 combates; o boosting
  precisa de 5.000 para chegar perto e empata com ela em MAE (0,049) a partir de 25.000.
- **Ablação**: só a razão do livro dá MAE 0,296 mesmo no boosting; somar PV e Defesa leva a
  0,132 e somar o dano esperado por rodada leva a 0,065. Sem as duas features de rodadas, o
  boosting quase não perde (0,052), mas a logística vai de 0,048 a 0,059: ela depende das
  features engenheiradas, o boosting consegue recombiná-las.
- **Estabilidade**: em 3 sementes (split, dobras e modelo novos) o boosting varia ±0,001 em
  todas as métricas, e as 5 features mais importantes no SHAP são as mesmas, na mesma ordem
  (correlação de Spearman média 0,973 entre as ordens completas).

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
b5968289ff7b1ee5439812091eeca552ea5643d52a911ad74e1867e52c211740 data/raw/small.parquet
8d134545d422a6a3cf6a8d456ce27acd4836cba649c93763f738847e7bfc123c data/reference/small.parquet

label           model                ROC-AUC  PR-AUC   Brier log loss MAE vs MC
tpk             rulebook               0.828   0.759   0.184    0.558     0.340
tpk             logistic               0.977   0.975   0.059    0.195     0.047
tpk             random_forest          0.976   0.972   0.062    0.205     0.062
tpk             boosting_calibrated    0.976   0.970   0.061    0.199     0.050
any_agent_death rulebook               0.810   0.834   0.177    0.550     0.313
any_agent_death logistic               0.970   0.981   0.067    0.215     0.040
any_agent_death random_forest          0.966   0.978   0.068    0.229     0.049
any_agent_death boosting_calibrated    0.968   0.979   0.069    0.225     0.046
```

Para os números da tabela acima: `make data reference train` com o catálogo real (local) e
`make experiments` para o registro de experimentos.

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
tpk             rulebook               0.838   0.754   0.183    0.568     0.332
tpk             logistic               0.976   0.974   0.062    0.198     0.045
tpk             random_forest          0.976   0.973   0.061    0.197     0.048
tpk             boosting_calibrated    0.977   0.974   0.060    0.192     0.042
any_agent_death rulebook               0.815   0.829   0.178    0.562     0.314
any_agent_death logistic               0.973   0.984   0.064    0.205     0.031
any_agent_death random_forest          0.972   0.983   0.065    0.209     0.040
any_agent_death boosting_calibrated    0.973   0.983   0.064    0.204     0.029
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
- **Mecânicas que faltam.** Sem rituais, poderes de classe, Sanidade, posicionamento, fuga e
  reações, o risco tende a sair alto demais contra ameaças físicas e baixo demais contra
  ameaças que ferem com ritual ou dano mental. Quanto maior o NEX, mais isso pesa: o agente
  simulado de NEX alto não tem os poderes e rituais que fazem a força dele numa mesa, então o
  P(TPK) em NEX alto é pessimista.
- **Fora do treino.** O modelo só viu NEX 5% a 99%, 1 a 5 agentes e as 28 ameaças sorteáveis.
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
