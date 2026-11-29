# 0004 — Ameaças genéricas derivadas por VD

**Status:** aceita (29/11/2026)

## Contexto

A ADR 0001 tira as fichas reais do repositório e promete uma tabela de ameaças genéricas por
VD, para o projeto rodar sem o livro. Essa tabela precisa ter a força de uma ameaça real do
mesmo VD sem copiar nenhuma ficha.

## Decisão

`scripts/build_generic_threats.py` lê o catálogo local (`livro/creatures.yaml`), usa só as
ameaças sorteáveis (ADR 0003) e grava `configs/generic_threats.yaml`, no mesmo esquema do
catálogo real. A derivação (`ordem_tpk.catalog.generic`) é:

- para cada traço da ficha, uma reta de mínimos quadrados em função do VD: Defesa, PV,
  Iniciativa e Fortitude (dados e bônus), dados e bônus do teste de ataque, número de ataques
  por ação, dano esperado por ação e RD física média (balístico, corte, impacto, perfuração);
- de cada ameaça real entra só o ataque de maior dano esperado (ADR 0002), contra uma Defesa
  de referência 17 (10 + Agilidade 2 + proteção leve, livro p. 36 e p. 62);
- uma ameaça `generic_vd_N` para cada VD 10, 20, 40, 60, 80, 100, 120 e 140, com os
  traços lidos nas retas e arredondados. Para no VD 140 porque é o maior VD entre as
  ameaças sorteáveis: as duas ameaças de VD 160 do livro estão fora do sorteio (ADR 0003), e
  uma genérica de VD 160 seria só extrapolação das retas, sem nenhuma ficha real por perto;
- nos dados de teste (Iniciativa, Fortitude e ataque), o "–2O" impresso nas fichas é a
  forma do livro de escrever atributo 0 (rola 2d20 e fica com o pior, livro p. 14): todo
  –2O impresso fica ao lado de um 0 na linha de atributos da mesma ficha (Fortitude e
  Vontade –2O com VIG 0 e PRE 0 na p. 268, Vontade –2O com PRE 0 na p. 257, Fortitude –2O
  do enxame com VIG 0). O leitor do catálogo converte –2 em 0, e esses pontos entram na reta
  como 0, o degrau logo abaixo de 1 na mesma escala de atributo. Qualquer outra quantidade
  negativa é rejeitada. No catálogo atual a troca abaixa um pouco a reta de dados de
  Fortitude (uma ficha sorteável com Fortitude –2O; o enxame está fora do sorteio, ADR 0003,
  e o –2O restante é de Vontade, que o simulador não usa), mas depois do arredondamento
  `configs/generic_threats.yaml` sai igual;
- um único ataque corpo a corpo de impacto, cujos dados, faces e bônus são escolhidos numa
  busca em grade para que o dano esperado contra a Defesa 17 fique a até meio ponto do valor
  da reta; nos empates, ganha a combinação com dados e bônus de peso parecido.

O arquivo só tem entradas `generic_vd_*`: nenhum nome, id ou linha de ficha real.

## Consequências

- Quem clona o repositório tem um catálogo jogável sem o livro.
- As genéricas não têm vulnerabilidades, imunidades, RD elemental nem habilidades: são a
  média do catálogo, não um retrato de cada criatura. A comparação real × genérica entra no
  relatório (ADR 0001).
- Como o dano é ajustado contra uma Defesa fixa, contra Defesas muito diferentes de 17 o dano
  das genéricas se afasta do das reais.
- Mudou o catálogo local ou a lista de excluídas, roda o script de novo e versiona o YAML.
