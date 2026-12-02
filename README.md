# ordem-tpk-predictor

Preditor da chance de TPK (a party inteira cair) em encontros de Ordem Paranormal RPG
(1ª edição). Projeto da disciplina de Inteligência Artificial do IFSC.

## Começo rápido

Precisa só do [uv](https://docs.astral.sh/uv/) (instala sem administrador, veja
[Rodar localmente](#rodar-localmente)) e do `make`. Não precisa do livro, de GPU nem de Node.

```sh
git clone https://github.com/ifsc-sj-projetos-ia/ordem-tpk-predictor && cd ordem-tpk-predictor
uv sync
make demo-model serve
```

Abra <http://127.0.0.1:8000>. Na primeira vez, `make demo-model` treina um modelo pequeno com
as ameaças genéricas, o que levou uns 3,5 minutos numa CPU de 12 núcleos, mais com ela ocupada;
depois a demo sobe na hora.

O mestre monta a party e as ameaças e recebe duas porcentagens: a chance de TPK e a de morrer
pelo menos um agente, com o que mais pesou em cada uma. Um simulador das regras de combate
jogou centenas de milhares de lutas, e um modelo treinado nelas responde em milissegundos. Um
botão confirma a previsão com 1.000 simulações ao vivo.

## Problema e Motivação

A única ferramenta que o livro dá ao mestre é uma conta: soma de VD das ameaças dividida pela
soma de NEX dos agentes (livro p. 177), que classifica o combate como fácil, equilibrado ou
difícil. Ela ignora quase tudo que decide uma luta: PV e Defesa de cada lado, quanto dano cada
um causa no outro, quantos agentes existem para dividir os golpes. Um encontro "equilibrado"
pode ser um passeio ou um TPK.

Em vez da etiqueta, o mestre recebe P(TPK) e P(pelo menos uma morte) para aquele encontro,
antes da sessão. Não existe base de dados de mesas reais, então um simulador Monte Carlo das
regras gera os combates, e um modelo de aprendizado de máquina treinado neles responde na hora,
sem simular de novo.

## Dados

Os dados saem do simulador, não de mesas reais nem de pessoas. A "limpeza" vira validação
(fichas legais pelas regras de criação, colunas e tipos conferidos) e o recorte da região de
treino. Detalhes, vieses e usos proibidos no
[data card](docs/data_card.md).

- **Fonte**: o simulador de `src/ordem_tpk/rules`, com os números de regra em `configs/` (cada
  um com a página do livro). As ameaças vêm do catálogo local com as fichas reais
  (`livro/creatures.yaml`, nunca versionado) ou, na versão pública, de ameaças genéricas por VD
  derivadas delas (`configs/generic_threats.yaml`, ADR 0004).
- **Sorteio**: party de 1 a 5 agentes, NEX 5% a 99%, 1 a 12 ameaças de VD 10 a 400. A maioria
  dos encontros sorteados fica perto do ponto em que a luta pode virar para qualquer lado, que é
  onde a pergunta importa; 32% ficam nos extremos. A razão VD/NEX vai até 2,5, além do "difícil"
  do livro (ADR 0020). Em 40% dos encontros as fichas das ameaças
  variam em torno das impressas, para o modelo aprender pela ficha e não só pelo VD. As 17
  ameaças que um combate só de ataques não representa ficam de fora (ADRs 0003, 0007 e 0011).
- **Variáveis**: 29 colunas conhecidas antes do combate: a party (tamanho, NEX, classes, PV,
  Defesa), as ameaças (VD, PV, Defesa, dano), combinações dos dois lados (dano esperado por
  rodada, rodadas para cada lado derrubar o outro), o quanto agentes e mestre jogam bem, o
  quanto o mestre poupa os agentes, e resumos de trilhas, cura, reações e surpresa. Rótulos:
  `tpk` e `any_agent_death`, 0 ou 1 para cada combate.
- **Tratamento**: 20.000 encontros lutados 20 vezes cada, 400.000 combates, 35% com TPK, sem
  rebalancear as classes. O treino conta os TPKs de cada encontro em vez de repetir linhas (ADR
  0021). Treino e teste em 80/20 **por encontro** (combates com as mesmas colunas ficam do mesmo
  lado), estratificado pelo rótulo.
  Um conjunto de referência à parte, 300 encontros simulados 500 vezes cada, dá a
  probabilidade "verdadeira" do simulador para comparar com o modelo.

## Modelo e Resultados

Quatro modelos com o mesmo treino e o mesmo teste (4.000 encontros nunca vistos, 80.000
combates). O final é
um gradient boosting com restrições monotônicas: mais dano das ameaças nunca diminui o risco, e
mais uma ameaça nunca alivia o encontro (ADR 0015).

**TPK, catálogo real** ([reports/metrics.json](reports/metrics.json))

| Modelo | ROC-AUC | PR-AUC | Brier | Log loss | MAE vs Monte Carlo | Simulações equivalentes |
|---|---|---|---|---|---|---|
| Regra do livro (só a razão VD/NEX, p. 177) | 0,817 | 0,682 | 0,165 | 0,495 | 0,245 | 1,0 |
| Regressão logística | 0,921 | 0,874 | 0,107 | 0,344 | 0,122 | 1,7 |
| Random forest | 0,939 | 0,903 | 0,096 | 0,306 | 0,105 | 2,2 |
| **Boosting (final)** | **0,946** | **0,913** | **0,089** | **0,280** | **0,078** | **4,1** |

Para pelo menos uma morte, o boosting fica em ROC-AUC 0,926, Brier 0,110, MAE 0,084 e 5,1
simulações equivalentes (regra do livro: 0,802, 0,182, 0,257 e 1,0). O modelo do catálogo
genérico, o que a versão pública usa, chega a números parecidos
([reports/generic/metrics.json](reports/generic/metrics.json)). Nenhum desses números se compara
com os de versões anteriores: o sorteio agora vai até lutas difíceis, e a referência também.

**Por que essas métricas e não acurácia.** O mestre quer saber se o risco é 5% ou 40%, e um
sim ou não não responde isso. Brier e log loss medem se as porcentagens batem com
o que acontece; ROC-AUC mede se o modelo ordena os encontros do mais seguro ao mais letal; e o
MAE vs Monte Carlo compara a previsão com a probabilidade que o simulador dá rodando o mesmo
encontro 500 vezes, o gabarito mais direto que temos. As simulações equivalentes traduzem esse
erro em quantas simulações novas do encontro errariam o mesmo (ADR 0021). Com 35% de TPK no
teste, chutar "nunca tem TPK" já acerta 65% dos combates.

**Hiperparâmetros.** Escolhidos por validação cruzada agrupada por encontro numa grade de 27
combinações. Qual ganhou, e por que a escolha pesa pouco, está no
[relatório](docs/relatorio.md#2-abordagem).

Contra o simulador, o erro médio cai de 25 pontos percentuais na regra do livro para 8 no
modelo. O modelo vale umas 4 simulações novas, e o botão de 1.000 simulações continua sendo a
resposta de referência. O que ele traz é a explicação de cada número, as restrições monotônicas
e a resposta a muitas variações do encontro de uma vez ([relatório](docs/relatorio.md#3-resultados)).
Onde o erro se concentra está em [Limitações](#limitações-e-uso-responsável).

A análise completa, com os experimentos de ablação, ameaças nunca vistas, VD alto e a história
das decisões, está no [relatório](docs/relatorio.md).

![Curvas de calibração](docs/figures/calibration_curves.png)

![Importância SHAP para TPK](docs/figures/shap_importance_tpk.png)

## Instruções de Execução

Requisitos: [uv](https://docs.astral.sh/uv/). Tudo roda em CPU, sem internet depois do
`uv sync` e sem o livro.

```sh
uv sync          # instala as dependências
make hooks       # ativa os hooks do git
```

| Comando | O que faz |
|---|---|
| `make verify` | Lint, tipos, testes e cobertura de 100% (o mesmo que o CI roda) |
| `make data` | Gera o dataset de treino (`N=20000` encontros × `SIMS=20` combates, semente 0; [ADR 0021](docs/adr/0021-vinte-combates-por-encontro.md)) |
| `make reference` | Gera o conjunto de referência Monte Carlo (300 encontros × 500 simulações) |
| `make train` | Treina os modelos e grava `models/tpk_predictor.joblib`, `reports/metrics.json` e as figuras |
| `make experiments` | Curva de aprendizado, ablação e estabilidade (`reports/experiments/`); são 14 treinos completos do boosting, uns 20 s cada numa CPU de 12 núcleos livre |
| `make reproduce-small` | Pipeline inteiro em escala pequena, só com as ameaças genéricas |
| `make demo-model` | Copia o modelo de `reproduce-small` para `models/tpk_predictor_generic.joblib`, o que a demo carrega; não faz nada se esse arquivo já existe |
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

Gera 5.000 encontros × 20 combates e 100 encontros de referência × 200 simulações com
`configs/generic_threats.yaml`, imprime o SHA-256 dos dois arquivos, treina os quatro modelos e
imprime a tabela de métricas. Saídas em `data/raw/small.parquet`,
`data/reference/small.parquet`, `models/small/` e `reports/small/`, separadas do run completo.
Com as mesmas sementes, saem os mesmos hashes e as mesmas métricas. Resultado esperado (catálogo
genérico, escala pequena, então os números não são os da tabela acima):

```text
6827043788e8b6645a9e49363016c71a1261be4e459d2cc5b6a9b96308a321b2 data/raw/small.parquet
670ba7d2508a95740d22e017925b7377f23af02e678a2518ed3b0970707ecec1 data/reference/small.parquet

label           model                ROC-AUC  PR-AUC   Brier log loss MAE vs MC MC sims
tpk             rulebook               0.742   0.325   0.132    0.412     0.205     1.0
tpk             logistic               0.908   0.703   0.087    0.277     0.095     1.5
tpk             random_forest          0.919   0.728   0.085    0.270     0.096     1.5
tpk             boosting_calibrated    0.933   0.773   0.075    0.240     0.059     4.3
any_agent_death rulebook               0.743   0.501   0.183    0.534     0.252     1.0
any_agent_death logistic               0.880   0.772   0.128    0.395     0.128     2.1
any_agent_death random_forest          0.897   0.793   0.122    0.376     0.128     2.1
any_agent_death boosting_calibrated    0.910   0.824   0.112    0.345     0.088     4.5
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

### Demo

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

#### Um modelo por catálogo

Cada catálogo de ameaças tem o seu modelo: `models/tpk_predictor.joblib` (catálogo real, só
local) e `models/tpk_predictor_generic.joblib` (catálogo genérico). A demo e a API carregam o
modelo do catálogo ativo; se só existir o do outro catálogo, tratam o modelo como ausente e
seguem com o Monte Carlo, com um aviso. O modelo do catálogo real erra muito nas ameaças
genéricas (num encontro, 16,5% contra 69,6% do Monte Carlo), por isso nunca é usado no lugar
do outro. Os modelos não são versionados. `make demo-model` dá um modelo genérico pequeno em
poucos minutos; o modelo genérico completo, o de
[reports/generic/metrics.json](reports/generic/metrics.json), leva bem mais:

```sh
make data reference train                            # catálogo real (precisa de livro/)
make data-generic reference-generic train-generic    # catálogo genérico: tempos no data card, mais o treino
make demo-check                                      # confere o modelo do catálogo ativo
```

A tela de estatísticas mostra as métricas do catálogo ativo (`reports/generic/metrics.json` no
genérico), que são as do modelo completo mesmo quando o carregado é o de `make demo-model`.

#### API e interface React

`make serve` (ou `uv run python -m ordem_tpk.api`) sobe a API do [contrato](docs/api.md) e a
interface já construída (`web/dist`) em <http://127.0.0.1:8000>; na máquina da demo basta o uv, sem
Node. Medido num único núcleo (`taskset -c 0`, WSL2, catálogo genérico, 2026-11-29), pela rede
local: `/api/encounter/predict` em ~15 ms (mediana; máximo 58 ms) e
`/api/encounter/simulate` com 1.000 simulações em 0,15 a 0,26 s.

#### Rodar localmente

Não precisa de permissão de administrador: o uv instala no diretório do usuário e baixa o
Python certo sozinho.

```sh
# Linux/macOS (no Windows: powershell -c "irm https://astral.sh/uv/install.ps1 | iex")
curl -LsSf https://astral.sh/uv/install.sh | sh
```

Depois, os comandos do [começo rápido](#começo-rápido). Sem o modelo do catálogo ativo, a
interface avisa e segue só com a simulação Monte Carlo. O catálogo ativo é
`livro/creatures.yaml` se existir na máquina, senão `configs/generic_threats.yaml`.

#### Interface web (React)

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

#### Plano B: Google Colab

Se a máquina não deixar instalar nada, abra um notebook no Colab e rode:

```sh
!pip install -q uv
!git clone https://github.com/ifsc-sj-projetos-ia/ordem-tpk-predictor && cd ordem-tpk-predictor && uv sync && make demo-model
!cd ordem-tpk-predictor && nohup uv run python -m ordem_tpk.api &
```

e exponha a porta 8000 com um túnel (por exemplo `npx localtunnel --port 8000`). Se o túnel
falhar, as funções de `ordem_tpk.demo` rodam direto numa célula do notebook.

## Limitações e uso responsável

**Vieses.** O modelo herda tudo o que o simulador assume:

- **Aprende o simulador, não a mesa.** Foi treinado e validado com combates simulados; não
  houve comparação com mesas reais.
- **Jogadores e mestre de mentira.** No simulador, agentes e mestre escolhem alvos e ações por
  uma regra tática com um pouco de acaso, e o quanto o mestre poupa a party é sorteado. Gente
  de verdade erra, combina, foge e muda de ideia de um jeito que essa regra não cobre. O sorteio
  dos encontros também escolhe que lutas o modelo vê mais (as equilibradas).
- **O que o simulador deixa de fora.** Não há mapa, posicionamento, cobertura, manobras, fuga
  nem poderes sociais, e as habilidades das 22 ameaças de VD 180 a 400 (regeneração, auras,
  ações extras) são só aproximadas. Contra uma ameaça cuja força está numa habilidade não
  modelada, o risco tende a sair baixo demais.
- **Erro no meio e fora do treino.** Nos encontros com risco entre 10% e 90% o erro médio
  passava do dobro do geral no modelo anterior (14 contra 6 pontos,
  [evaluation.md](reports/experiments/evaluation.md), ainda não refeito). Fora da região de
  treino (NEX 5% a 99%, 1 a 5 agentes, as ameaças sorteáveis) a previsão não tem garantia.
  Nesses casos, confie no botão de Monte Carlo.
- **Catálogo público pequeno.** A versão pública usa 8 ameaças genéricas, de VD 10 a 140,
  derivadas das reais; elas não representam a variedade do livro.

A versão detalhada, com os números, está no [relatório, seção Vieses](docs/relatorio.md#vieses).

**Privacidade.** Os dados são sintéticos, gerados pelo simulador, sem nenhum dado pessoal de
jogador ou de mesa. A API não guarda estado nem registra os encontros enviados. As fichas
reais do livro ficam só na máquina local (`livro/`, fora do git); o que é publicado usa as
ameaças genéricas.

**Apoio, não veredito.** O número não substitui a conversa da mesa nem o combinado da sessão
zero sobre letalidade. Use para proteger a party, não para garantir mortes.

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

[MIT](LICENSE), só para o código. Ordem Paranormal é propriedade de Rafael Lange (Cellbit) e da Jambô
Editora. Este repositório contém apenas código e números de regra com referência de página,
não o conteúdo do livro nem as fichas das criaturas (ADR 0001).
