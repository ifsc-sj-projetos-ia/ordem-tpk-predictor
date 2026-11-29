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
