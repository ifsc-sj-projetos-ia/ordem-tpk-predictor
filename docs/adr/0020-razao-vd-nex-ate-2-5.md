# 0020 — Razão VD/NEX sorteada até 2,5

**Status:** proposta

## Contexto

No dataset de 50 mil combates da ADR 0011 nenhuma linha passa de razão VD/NEX 1,49. A faixa
sorteada ia até 1,5, o "difícil" do livro (p. 177, `encounter_balance` em
`configs/rules.yaml`), e o orçamento enche por baixo: as ameaças entram enquanto cabem, então a
razão realizada fica abaixo da sorteada (mediana 0,95). Encontro difícil quase não aparecia, e
acima dele nenhum. O mesmo teto esvaziava o canto de NEX baixo contra VD alto: com NEX médio
abaixo de 20%, 29 encontros tinham ameaça de VD acima de 80 e nenhum passava de 140.

A coluna de VD 141 a 160 fica vazia em qualquer NEX por outro motivo. As duas ameaças de VD 160
do catálogo, Escutado e Sukkalgir, estão fora do sorteio (ADR 0003), e entre as sorteáveis o
catálogo pula de 140 para 180. Nenhuma ameaça foi inventada para cobrir o buraco. Com o catálogo
genérico (ADR 0004), que para em VD 140, tudo acima de 140 fica vazio.

## Decisão

A faixa da razão vai para [0,05; 2,5] (`challenge_ratio_by_nex` em `configs/encounters.yaml`).
O sorteio pela fronteira da ADR 0011 continua decidindo o que fica, sem mudança.

O teto saiu de um piloto de 4.000 combates por valor (semente 0, catálogo real):

| Teto | Taxa de TPK | Massacres (x < −1,5) | Fáceis (x > 1,5) | Razão > 1,5 | Razão > 2 | NEX < 20% com VD > 40 | VD ≥ 180 |
|---|---|---|---|---|---|---|---|
| 1,5 | 0,17 | 5% | 25% | 0% | 0% | 27 | 12% |
| 2,25 | 0,31 | 14% | 17% | 29% | 6% | 50 | 17% |
| 2,5 | 0,33 | 16% | 16% | 35% | 10% | 71 | 18% |
| 3,0 | 0,42 | 23% | 13% | 45% | 22% | 91 | 23% |

O sorteio pela fronteira trata as duas caudas igual, com 20% de chance de ficar para cada uma.
O teto sobe até onde as duas caudas do dataset têm o mesmo tamanho, e isso acontece em 2,5. Em
3,0 há quase dois massacres para cada encontro fácil e a taxa de TPK chega a 0,42: o sorteio a
mais cai quase todo em encontro decidido antes do primeiro turno.

O sorteador de ameaças não mudou. Ele já escolhe uniforme entre as que cabem no orçamento
restante, então a razão maior basta: quatro agentes de NEX 10% têm orçamento de até 100 e podem
tirar uma ameaça de VD 100. Uma ameaça de VD 180 contra NEX 5% pediria razão acima de 9 e segue
fora do treino, com o aviso de distância da ADR 0010.

Para o buraco aparecer depois de cada geração, `scripts/generate_dataset.py` imprime no fim a
tabela NEX × VD da maior ameaça, a faixa de razão e a taxa de TPK
(`src/ordem_tpk/dataset/coverage.py`). `scripts/audit_coverage.py` imprime o mesmo para um
parquet já gerado.

## Consequências

- A taxa de TPK do dataset sobe (0,17 para 0,33 no piloto) e as métricas do modelo deixam de
  ser comparáveis com as anteriores. Os números do dataset completo, a região de treino
  (`configs/training_region.yaml`) e o data card saem da próxima geração.
- A aceitação do sorteio pela fronteira caiu de 45% para 43% e `MAX_BOUNDARY_ATTEMPTS` continua
  com folga. Cada encontro tem um pouco mais de ameaças (média 3,7 para 4,0), e o tempo de CPU
  por combate gerado subiu 7% (99 para 107 ms, medido intercalando os tetos num processo só);
  com teto 3,0 subiria 39%.
- O botão de encontro aleatório da API (`src/ordem_tpk/api/random_encounter.py`) usa a mesma
  faixa sem o sorteio pela fronteira e passa a sortear encontros mais pesados.
- A faixa [0,05; 1,5] da ADR 0011 sai; o resto daquela ADR segue.
