# ordem-tpk-predictor

Preditor da probabilidade de TPK em encontros de Ordem Paranormal RPG (1ª edição). O mestre
informa a party e as criaturas e recebe a chance de o encontro matar todos os agentes, para
balancear o combate antes da sessão.

> Em construção.

## Problema e motivação

## Dados

## Modelo e resultados

## Como executar

Requisitos: [uv](https://docs.astral.sh/uv/).

```sh
uv sync          # instala as dependências
make hooks       # ativa os hooks do git
make verify      # lint, tipos e testes
```

## Demo

O mestre monta a party (classe, NEX, atributos, arma, proteção e grau de ataque) e o
encontro (ameaças e quantidades) e vê:

- P(TPK) e P(pelo menos uma morte) previstas pelo modelo, com os fatores SHAP que mais pesam;
- a classificação do livro (p. 177): soma de VD / soma de NEX como fácil, equilibrado ou difícil;
- um botão que confirma com 1000 simulações Monte Carlo ao vivo, lado a lado com o modelo e
  com o tempo gasto.

Atributos, arma e proteção são validados pelas regras de criação; os erros aparecem em
português na tela. Tudo roda em CPU, num único núcleo.

### Rodar localmente

Não precisa de permissão de administrador: o uv instala no diretório do usuário e baixa o
Python certo sozinho.

```sh
# Linux/macOS (no Windows: powershell -c "irm https://astral.sh/uv/install.ps1 | iex")
curl -LsSf https://astral.sh/uv/install.sh | sh
uv sync
make demo        # ou: uv run streamlit run app/streamlit_app.py
```

Abra <http://localhost:8501>. Sem `models/tpk_predictor.joblib` (gerado por
`scripts/train_model.py`), a demo avisa e segue só com a simulação Monte Carlo. A barra
lateral mostra qual catálogo de ameaças está ativo: `livro/creatures.yaml` se existir na
máquina, senão `configs/generic_threats.yaml`.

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

## Estrutura

| Caminho | Conteúdo |
|---|---|
| `src/ordem_tpk/rules/` | Regras de combate e simulação Monte Carlo |
| `src/ordem_tpk/dataset/` | Sorteio de encontros e geração do dataset simulado |
| `src/ordem_tpk/model/` | Features, treino, avaliação e predição |
| `configs/` | Números de regra, com a página do livro de cada um |
| `data/raw/` | Saída do simulador |
| `data/processed/` | Dataset com features, pronto para o treino |
| `data/reference/` | Encontros simulados muitas vezes, usados como referência na avaliação |
| `models/` | Modelos treinados |
| `notebooks/` | Experimentos e análises |
| `reports/figures/` | Gráficos dos resultados |
| `app/` | Demo para o mestre |
| `docs/adr/` | Decisões de arquitetura |

Arquivos de `data/` e `models/` não são versionados: são reproduzíveis pelos scripts com
semente fixa.

## Licença

MIT. Ordem Paranormal é propriedade de Rafael Lange (Cellbit) e da Jambô Editora. Este
repositório contém apenas código e números de regra com referência de página, não o
conteúdo do livro.
