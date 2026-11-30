# 0005 — Suposições do sorteio de encontros

**Status:** aceita (29/11/2026); em parte substituída pela ADR 0011

## Contexto

O gerador de dataset sorteia agentes e encontros, mas o livro deixa algumas escolhas ao grupo e
ao mestre. As que mudam a força do grupo ficam registradas aqui, com o valor em
`configs/encounters.yaml` (seção `sampling:`).

## Decisão

### Patente a partir do NEX

A patente limita quantos itens de cada categoria (I a IV) o agente leva por missão (livro
p. 52, Tabela 3.1); categoria 0 é livre (regra do limite de itens, livro p. 53). O livro liga
a patente a pontos de prestígio (PP), não ao NEX. Supomos:

- uma missão por nível de NEX (o grupo sobe de NEX a cada missão concluída, livro p. 170);
- 11 PP por missão: o caso resolvido (+10) e uma pista adicional (+2) a cada duas missões
  (livro p. 53, Tabela 3.2).

Mortes de inocentes ou do grupo (–2 e –5 PP) atrasam a patente; mais pistas adiantam.

Assim o nível k de NEX (NEX 5% = nível 0) tem 11k PP: recruta até NEX 10%, operador a partir
de 15% (22 PP), agente especial a partir de 30% (55 PP), oficial de operações a partir de 55%
(110 PP) e agente de elite em NEX 99% (209 PP). A tabela vai em `item_limits_by_nex`.

Antes a suposição era de 10 PP por missão (só o caso resolvido). As quatro primeiras patentes
caem nos mesmos NEX com 10 ou 11 PP; a diferença é que com 10 PP o NEX 99% fica em 190 PP e
nunca chega a agente de elite (3/3/3/2 itens de I a IV), o que deixava sem efeito as maldições
de categoria alta que o agente de NEX 99% leva numa mesa.

O equipamento inteiro conta no limite: arma, munição e proteção. Armas de fogo e de disparo
precisam de munição, que é um item à parte (o preço da arma não inclui munição, livro p. 55;
tabela de armas, p. 56-57): flechas são categoria 0, balas curtas (pistola, revólver,
submetralhadora) são 0, balas longas (fuzil de caça, de assalto e de precisão) e cartuchos
(espingarda) são I. Supomos um item de munição por missão. O sorteio decide a proteção
primeiro (com a probabilidade da classe, e só se couber na patente) e depois escolhe a arma
entre as que cabem junto com a munição no que sobrou. Um recruta (2 × I) de proteção leve
(I) fica então com arma de categoria I e munição 0, ou com arma 0; fuzil de caça ou
espingarda (arma I + munição I) só sem proteção.

O combatente que já pode usar proteção pesada (poder Proteção Pesada, ADR 0008) leva a pesada
(II) no lugar da leve quando ela cabe na patente. Depois da arma, o sorteio põe nela as
modificações de `configs/powers.yaml` que ainda cabem: cada uma sobe a categoria da arma em I
(ou a da munição, nas de bala, livro p. 60), e a arma modificada conta no limite pela categoria
final. A ordem de preferência é acertar primeiro (bônus de ataque), depois dados da arma, dano
fixo, dados extras, margem de ameaça e multiplicador. Proteção não recebe modificação no
sorteio. A partir do NEX 30% (agente especial, livro p. 144) as maldições de arma de
`configs/powers.yaml` entram antes das modificações, na ordem da config, e o que sobra da
patente vai num acessório amaldiçoado (ADR 0008).

### Atributo de ataque primeiro

Gastar todos os pontos de atributo ao acaso gerava agentes bem mais fracos que os de jogadores
reais. Com probabilidade `attack_attribute_focus_probability` (0,8), o agente escolhe Força ou
Agilidade como atributo de ataque, leva esse atributo ao máximo de criação (3) e depois sobe
ele primeiro nos aumentos de NEX 20/50/80/95 até 5 (livro p. 13-14 e p. 26); o resto vai ao
acaso. Quem foca nunca reduz a 0 o atributo de ataque. Toda ficha continua legal.

### Faixa de razão VD/NEX por NEX (substituída pela ADR 0011)

Com uma faixa única de razão (soma de VD / soma de NEX, livro p. 177) em [0,25; 2,25] e NEX até
50%, um piloto de 20 mil combates com o catálogo real deu taxa de TPK de 0,24 em NEX médio
até 10%, 0,59 em 10-20%, 0,74 em 20-30%, 0,80 em 30-40% e 0,85 em 40-50%. Na mesma razão o
encontro fica mais letal conforme o NEX sobe: o simulador não tem poderes de classe, rituais
nem reações, e os agentes ficam atrás das ameaças. A razão 1,0-1,25 ("equilibrado" no livro)
dava 25% de TPK em NEX até 10% e 100% em 40-50%.

Mantivemos NEX até 50% e trocamos a faixa única por uma faixa por degrau de NEX médio do grupo
(`challenge_ratio_by_nex`), calibrada no piloto para que cada degrau cubra a fronteira de
decisão: [0,75; 2,75] a partir de 5%, [0,3; 1,4] de 15%, [0,25; 1,1] de 25%, [0,2; 1,0] de
35% e [0,2; 0,9] de 45%. Reduzir o NEX máximo não resolveria: o desvio já aparece entre NEX
10% e 20%. Num piloto de 50 mil combates a taxa de TPK por faixa de NEX médio ficou entre 0,38
e 0,44 (0,46-0,51 com as ameaças genéricas).

### NEX até 99%

Depois o sorteio passou a cobrir a tabela de NEX inteira (`max_nex: 99`), para o modelo
responder também em NEX alto em vez de mandar tudo acima de 50% para o Monte Carlo. Só
estender o NEX com a faixa [0,2; 0,9] de 45% levava a taxa de TPK (piloto de 10 mil combates,
catálogo real) de 0,46 em NEX 45-50% a 0,50 em 55-60%, 0,58 em 65-70%, 0,62 em 75-80%, 0,67 em
85-90% e 0,69 em 95-99%: o mesmo desvio de antes, os agentes ficando para trás. Quatro degraus
novos, calibrados num piloto de 20 mil combates, trazem cada faixa de volta para perto de 0,4:
[0,15; 0,8] a partir de 55%, [0,15; 0,7] de 65%, [0,12; 0,65] de 75% e [0,1; 0,6] de 85%. No
dataset de 50 mil combates a taxa de TPK por faixa de NEX médio ficou entre 0,35 (85-90%) e
0,45 (5-10%), e entre 0,40 e 0,54 com as ameaças genéricas.

`max_threats` (12) não limita: com razões tão baixas a party de NEX alto atinge o orçamento
com uma mediana de 3 ameaças, e quase nenhum encontro chega a 12. A patente já cobria NEX
até 99% (oficial de operações a partir de 55% e elite em 99%, acima).

Limitação: o simulador não tem poderes de classe, trilhas nem rituais, e é aí que um agente de
NEX alto ganha a maior parte da força numa mesa real. As faixas de razão compensam isso só no
sorteio (encontros mais leves por NEX), não na ficha: o agente simulado de NEX 80% é muito mais
fraco que o de uma mesa, e o P(TPK) previsto em NEX alto é pessimista para um mesmo encontro.

Consequências:

- A razão do encontro deixa de ser independente do NEX no dataset; o modelo precisa aprender
  essa interação, e a regra do livro (só a razão) vira uma linha de base mais fraca, o que é
  justamente o que o projeto quer medir.
- Mudou o simulador ou o catálogo, a calibração precisa ser refeita com um novo piloto.
- Um orçamento de VD abaixo da ameaça mais barata agora sorteia de novo grupo e razão (até 100
  tentativas) em vez de forçar uma ameaça de VD 10, que distorcia a razão realizada.
- Esse novo sorteio é amostragem por rejeição e trunca a distribuição em NEX baixo. Medido
  com o catálogo real (VD mínimo 10, 200 mil sorteios): no geral 98,5% dos sorteios passam,
  mas um agente sozinho de NEX médio abaixo de 10% passa em só 37% (precisa de razão ≥ 2,0
  na faixa [0,75; 2,75]), sozinho em 10-20% em 76% e dupla abaixo de 10% em 92%; de três
  agentes para cima passa sempre. Assim, grupos de 1 agente caem de 7,7% para 6,5% do
  dataset, e os solos de NEX 5% só aparecem com razão entre 2,0 e 2,75. O modelo vê menos
  desses encontros e com razão mais alta do que a faixa configurada sugere.
