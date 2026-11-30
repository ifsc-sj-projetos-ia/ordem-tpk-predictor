# 0007 — Ameaças acima de VD 160 só na calculadora

**Status:** aceita (29/11/2026); em parte substituída pela ADR 0009

## Contexto

O mestre quer escolher na calculadora as ameaças icônicas do livro, como O Diabo (VD 400), a
Aniquilação (VD 380) e o Kerberos (VD 340). O catálogo parava em VD 160. O modelo foi treinado
com ameaças até VD 140, e essas fichas usam muitas habilidades que o
simulador não tem (enigmas, regeneração, auras, ações extras, relíquias). Se entrassem no sorteio
do dataset, o modelo aprenderia com combates que não representam a ficha.

## Decisão

- As 30 ameaças acima de VD 160 (livro p. 186 a 282) entram no catálogo local
  (`livro/creatures.yaml`, ADR 0001), com as habilidades não modeladas anotadas.
- `configs/encounters.yaml` ganha `calculator_only_threats`: ids, com o motivo de cada um, que
  a calculadora oferece e o sorteador nunca usa. `Catalog.sampleable_threats` (dataset) os deixa
  de fora; `Catalog.selectable_threats` (calculadora e API) os inclui.
- Todo encontro com uma delas fica fora da região de treino, então a calculadora mostra a
  estimativa do Monte Carlo em primeiro lugar.
- Seguem em `excluded_threats`, como na ADR 0003, as que o simulador não consegue enfrentar:
  - imunes a todo dano até um enigma que o livro sabe resolver (Espreitador, EstrangEiro,
    Anfitrião, Degolificada, Anomalia);
  - sem ataques (Ocioso, Silhueta, Máscara do Desespero, Anomalia).
- Exceção: O Diabo é imune a todo dano, mas o enigma dele não tem solução conhecida no livro.
  Numa luta direta é isso que a mesa enfrenta, e o TPK certo da simulação é a resposta do livro.
  Por isso ele fica na calculadora.

## Consequências

- 22 ameaças novas na calculadora; o dataset e o modelo não mudam.
- Para essas ameaças o número é uma simulação simplificada: habilidades não modeladas (por
  exemplo os quatro ataques por rodada do Kerberos) deixam a ameaça mais fraca do que no livro.
- Se o simulador ganhar enigmas ou ataques automáticos, as excluídas podem passar para a
  calculadora.
