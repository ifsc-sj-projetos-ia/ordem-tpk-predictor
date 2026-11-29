# 0003 — Ameaças fora do sorteio de encontros

**Status:** aceita (29/11/2026)

## Contexto

O simulador nível 1 resolve o combate só com ataques: sem rituais, enigmas, cenas especiais
ou dano automático. Algumas ameaças dependem justamente dessas mecânicas. Num combate só de
ataques, elas viram TPK garantido ou ficam bem mais fracas do que o VD indica, e o modelo
aprenderia padrões falsos.

## Decisão

Nove das 37 ameaças do catálogo ficam fora do sorteio. A lista e o motivo de cada uma estão em
`configs/encounters.yaml`:

- imunes a todo dano ou a quase todo (Escutado, Aracnasita, Sukkalgir);
- confronto que não é luta direta (Parasita de Culpa);
- VD que vem de rituais (Iniciado, Investido, Líder de Culto);
- sem ataques, com dano automático (enxames de abelhas e de ratos).

## Consequências

- Restam 28 ameaças para o sorteio, com VD de 10 a 140 (as duas de VD 160 estão entre as
  excluídas).
- O modelo não vale para essas nove ameaças, o que entra nas limitações do relatório.
- Elas podem voltar ao sorteio conforme o simulador ganhar as mecânicas que faltam.
