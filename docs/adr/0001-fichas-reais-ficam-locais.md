# 0001 — Fichas reais de ameaças ficam locais

**Status:** aceita (29/11/2026)

## Contexto

O simulador precisa das estatísticas das ameaças do livro (Defesa, PV, ataques,
resistências). Transcritas em números, elas reproduzem praticamente a ficha inteira, que é
conteúdo protegido da Jambô/Cellbit.

## Decisão

- As fichas reais ficam em `livro/creatures.yaml`, que está no gitignore e nunca é versionado.
- O repositório recebe só referências por id (por exemplo, em `configs/encounters.yaml`) e uma
  tabela de ameaças genéricas por VD, derivada das reais, para o projeto ser reproduzível sem
  o livro.

## Consequências

- Quem clonar o repositório roda o projeto com as ameaças genéricas. Com o livro, pode gerar o
  catálogo real localmente.
- Resultados com ameaças reais e genéricas precisam ser comparados no relatório.
