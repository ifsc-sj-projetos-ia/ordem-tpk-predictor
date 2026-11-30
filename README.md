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
- **Sorteio**: party de 1 a 5 agentes, NEX 5% a 50%, fichas legais pelas regras de criação,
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

Quatro modelos, o mesmo split e o mesmo teste (9.932 encontros nunca vistos). O modelo final é
um gradient boosting com restrições monotônicas (mais dano das ameaças nunca diminui o risco)
e calibração isotônica, com hiperparâmetros escolhidos por validação cruzada agrupada.

**TPK**

| Modelo | ROC-AUC | PR-AUC | Brier | MAE vs Monte Carlo |
|---|---|---|---|---|
| Regra do livro (só a razão VD/NEX, p. 177) | 0,773 | 0,644 | 0,206 | 0,338 |
| Regressão logística | 0,966 | 0,955 | 0,072 | 0,060 |
| Random forest | 0,967 | 0,957 | 0,071 | 0,060 |
| **Boosting calibrado (final)** | **0,967** | **0,955** | **0,071** | **0,054** |

**Pelo menos uma morte**

| Modelo | ROC-AUC | PR-AUC | Brier | MAE vs Monte Carlo |
|---|---|---|---|---|
| Regra do livro | 0,755 | 0,743 | 0,210 | 0,348 |
| Regressão logística | 0,961 | 0,970 | 0,078 | 0,045 |
| Random forest | 0,962 | 0,971 | 0,078 | 0,051 |
| **Boosting calibrado (final)** | **0,962** | **0,969** | **0,077** | **0,042** |

MAE vs Monte Carlo é o erro médio absoluto entre a probabilidade prevista e a estimada com 500
simulações em cada encontro de referência. Leitura honesta:

- O aprendizado de máquina vence a regra do livro com folga: o erro médio contra o simulador
  cai de 34 para 5 pontos percentuais.
- A regressão logística fica quase empatada com o boosting. O sinal está nas features
  engenheiradas (dano esperado por rodada, rodadas para cada lado derrubar o outro), não na
  complexidade do modelo; o
  boosting ganha um pouco no erro contra o Monte Carlo e garante as direções monotônicas.
- O modelo imita o simulador. Nada aqui mostra quanto um encontro mata numa mesa real.

Curva de aprendizado, ablação de features e estabilidade entre sementes
([reports/experiments/summary.md](reports/experiments/summary.md), `make experiments`):

- **Curva de aprendizado**: a logística chega a ROC-AUC 0,965 com só 1.000 combates; o boosting
  empata com 10.000 e só passa dela com 25.000 ou mais (MAE 0,055 contra 0,061).
- **Ablação**: só a razão do livro dá MAE 0,290 mesmo no boosting; somar PV e Defesa leva a
  0,132 e somar o dano esperado por rodada leva a 0,064. Sem as duas features de rodadas, o
  boosting quase não perde (0,055), mas a logística vai de 0,060 a 0,071: ela depende das
  features engenheiradas, o boosting consegue recombiná-las.
- **Estabilidade**: em 3 sementes (split, dobras e modelo novos) o boosting varia ±0,001 em
  todas as métricas, e as 5 features mais importantes no SHAP são as mesmas, na mesma ordem
  (correlação de Spearman média 0,965 entre as ordens completas).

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
| `make demo` | Abre a demo para o mestre em <http://localhost:8501> |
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
049f6d52ab78918c574a3b2ef41faa68982d5cff36cee5c8b72e91bbf4de0c11 data/raw/small.parquet
87bd3428098f7472e5c7f1af1cf2acbcf98fc822d3c21ea041ebbe8f4a02d59a data/reference/small.parquet

label           model                ROC-AUC  PR-AUC   Brier log loss MAE vs MC
tpk             rulebook               0.809   0.754   0.191    0.568     0.318
tpk             logistic               0.965   0.963   0.076    0.242     0.052
tpk             random_forest          0.965   0.962   0.075    0.243     0.056
tpk             boosting_calibrated    0.964   0.957   0.075    0.274     0.052
any_agent_death rulebook               0.792   0.817   0.185    0.563     0.300
any_agent_death logistic               0.963   0.976   0.077    0.241     0.038
any_agent_death random_forest          0.959   0.974   0.080    0.251     0.047
any_agent_death boosting_calibrated    0.961   0.972   0.078    0.244     0.043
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
do outro. Os modelos não são versionados; antes da apresentação, gere os dois:

```sh
make data reference train                            # catálogo real (precisa de livro/)
make data-generic reference-generic train-generic    # catálogo genérico, ~1 min em 12 núcleos
make demo-check                                      # confere o modelo do catálogo ativo
```

Métricas do modelo genérico (50.000 combates, 300 encontros de referência × 500 simulações):

```text
label           model                ROC-AUC  PR-AUC   Brier log loss MAE vs MC
tpk             rulebook               0.827   0.776   0.184    0.556     0.315
tpk             logistic               0.969   0.969   0.071    0.227     0.047
tpk             random_forest          0.968   0.968   0.071    0.226     0.046
tpk             boosting_calibrated    0.970   0.967   0.070    0.223     0.036
any_agent_death rulebook               0.806   0.838   0.176    0.545     0.292
any_agent_death logistic               0.964   0.979   0.073    0.235     0.035
any_agent_death random_forest          0.962   0.977   0.075    0.244     0.038
any_agent_death boosting_calibrated    0.964   0.978   0.073    0.235     0.030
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
make demo        # ou: uv run streamlit run app/streamlit_app.py
```

Abra <http://localhost:8501>. Sem o modelo do catálogo ativo (veja acima), a demo avisa e segue só com a simulação Monte Carlo. A barra
lateral mostra qual catálogo de ameaças está ativo: `livro/creatures.yaml` se existir na
máquina, senão `configs/generic_threats.yaml`.

### Interface web (React)

A interface nova fica em `web/` (Vite, React, TypeScript, Tailwind) e tem duas telas: a
calculadora em `/` e o modo apresentação em `/apresentacao` (setas, PageUp/PageDown ou os
botões; o passo fica no endereço, `#passo-7`, então recarregar a página volta ao mesmo ponto).
Ela fala com o backend só pelos endpoints de `docs/api.md`.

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

### Streamlit Community Cloud

1. Crie o app apontando para este repositório e para `app/streamlit_app.py`, com Python 3.13
   nas configurações avançadas; as dependências vêm do `pyproject.toml`.
2. A nuvem só tem o que está versionado: roda com o catálogo genérico, nunca com as fichas
   reais (ADR 0001).
3. `models/` não é versionado; sem o modelo, a demo fica só com Monte Carlo. Para mostrar a
   previsão, publique um modelo treinado com o catálogo genérico.

### Plano B: Google Colab

Se a máquina não deixar instalar nada, abra um notebook no Colab e rode:

```sh
!pip install -q uv
!git clone <url-do-repositório> && cd ordem-tpk-predictor && uv sync
!cd ordem-tpk-predictor && nohup uv run streamlit run app/streamlit_app.py --server.headless true --server.port 8501 &
```

e exponha a porta 8501 com um túnel (por exemplo `npx localtunnel --port 8501`). Se o túnel
falhar, as funções de `ordem_tpk.demo` rodam direto numa célula do notebook.

## Limitações e uso responsável

- **O número é do simulador.** O modelo foi validado contra o mesmo simulador que gerou os
  dados; não houve validação com mesas reais.
- **Mecânicas que faltam.** Sem rituais, poderes de classe, Sanidade, posicionamento, fuga e
  reações, o risco tende a sair alto demais contra ameaças físicas e baixo demais contra
  ameaças que ferem com ritual ou dano mental. Em NEX 40% ou mais isso pesa mais.
- **Fora do treino.** O modelo só viu NEX 5% a 50%, 1 a 5 agentes e as 28 ameaças sorteáveis.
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
| `app/` | Demo para o mestre (Streamlit) |
| `docs/` | Relatório, data card, requisitos, figuras e ADRs (`docs/adr/`) |

Arquivos de `data/` e `models/` não são versionados: são reproduzíveis pelos scripts com
semente fixa.

## Licença

MIT, só para o código. Ordem Paranormal é propriedade de Rafael Lange (Cellbit) e da Jambô
Editora. Este repositório contém apenas código e números de regra com referência de página,
não o conteúdo do livro nem as fichas das criaturas (ADR 0001).
