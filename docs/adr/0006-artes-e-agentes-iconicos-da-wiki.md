# 0006 — Artes e agentes icônicos da wiki entram no repositório

**Status:** aceita (29/11/2026)

## Contexto

A interface fica mais clara com o retrato de cada ameaça e com parties prontas de agentes que o
público reconhece. A wiki oficial de Ordem Paranormal (ordemparanormal.fandom.com) tem as artes
das criaturas e dos personagens das campanhas. O uso dessas artes neste projeto escolar foi
confirmado.

## Decisão

- Os retratos entram no repositório já recortados (quadrado, 512 px, webp), em
  `web/public/art/threats/<id da ameaça>.webp` e `web/public/art/agents/<id do agente>.webp`. Os
  originais não entram.
- `scripts/fetch_wiki_art.py` baixa e recorta tudo de novo pela API MediaWiki da wiki e gera
  `docs/creditos-artes.md`, com a página e a URL de origem de cada imagem.
- As fichas dos agentes icônicos entram em `configs/presets/parties.yaml` como parties marcadas
  `iconic: true`. Classe e NEX vêm da wiki quando ela diz; o resto é estimado e marcado
  "estimado" no YAML. Toda ficha passa na checagem de regras como as outras.
- As parties prontas são só de agentes oficiais, agrupados por campanha ou equipe (A Ordem
  Paranormal, O Segredo na Floresta, Desconjuração, Calamidade, Sinais do Outro Lado). As parties
  genéricas do projeto (Helena, Caio, Rui, Lívia... em NEX 5, 10, 20 e 35) saíram em 30/11/2026:
  com tanto personagem oficial, nome inventado só tapava buraco.
- O sorteio de encontros e o grupo de reserva da calculadora também usam agentes oficiais: cada
  ficha sorteada leva o nome e o retrato de um agente diferente da mesma classe, no NEX sorteado.
  O agente personalizado continua: é a ficha do próprio mestre, não um preset.
- A ADR 0001 continua valendo: as estatísticas reais das ameaças seguem só em `livro/`. Da
  ameaça, o repositório recebe só o retrato, ligado pelo id.
- Ameaça sem página própria na wiki (pessoas e a maioria dos animais) fica sem retrato; não se
  usa arte de outra criatura no lugar.

## Consequências

- A API manda `portrait` só quando o arquivo existe; o catálogo genérico (`generic_vd_*`) não tem
  retratos.
- Trocar ou remover uma arte é rodar o script de novo ou apagar o arquivo; os créditos são
  regerados junto.
