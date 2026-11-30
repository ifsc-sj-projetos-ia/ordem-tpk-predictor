# 0019 — Estilo do mestre: aleatório, equilibrado, otimizado

**Status:** proposta

## Contexto

A ADR 0013 deu ao mestre um λ (`gm_tactics`), mas só a precisão do softmax. A função de valor
continuava a mesma: a ameaça quer o agente de pé com menos PV. Qualquer λ sorteava entre opções
que querem dizer "matar alguém", e por isso a P(TPK) quase não se mexia com o λ do mestre. No
Calamidade contra dois Carniçais Pretos da Morte, λ de 1 a 20 dava o mesmo TPK dentro do ruído.

Na mesa o mestre não joga assim. Ele espalha os ataques, não gosta de dar o golpe final em quem
já está quase caído, faz a criatura revidar em quem a machucou, e às vezes ataca ao acaso
quando não tem motivo para escolher um alvo. Tudo isso sem mexer em dado nem nos números da
ficha.

## O que a pesquisa diz

- **Mestres mudam o resultado, e muitos admitem.** O estudo etnográfico de Fine (1983) é citado
  como tendo achado que praticamente todo mestre altera resultados (o livro não foi lido, só as
  citações). Enquetes de fórum falam em mais de 90% de mestres que "roubam" atrás do escudo, sem
  amostra controlada. Nenhum desses números serve para calibrar nada. O que sobra é a direção: a
  mesa real é menos letal que a jogada ótima.
- **Escolha de alvo é o lugar natural para isso.** Os conselhos de mestre separam o "monstro
  esperto" (foca fogo, termina quem caiu) do monstro que derruba um e segue para o próximo, e
  pedem que a mesa combine antes como lida com isso (Shea, *Choosing targets*). Quando não há
  motivo para preferir um alvo, o conselho é rolar um dado (Shea, *Roll to target*). Ammann
  (2019) parte do contrário, de cada criatura jogando o melhor que o instinto dela permite, que
  aqui é o nível otimizado. Os dois extremos e o meio são posturas que os próprios mestres
  descrevem.
- **Em jogos digitais, a dificuldade se ajusta mudando a política do adversário, não as
  regras.** Spronck, Sprinkhuizen-Kuyper & Postma (2004, 2006) deixam a IA do oponente "jogar
  pior" de propósito com *top culling*, tirando as táticas fortes demais do sorteio, para chegar
  a um jogo equilibrado. Hunicke & Chapman (2004) mexem nos recursos do jogo, e a literatura
  de ajuste dinâmico pede que a mudança não apareça para o jogador (o efeito "elástico"). Aqui
  vale o primeiro jeito: a ficha fica intacta e muda o que a ameaça prefere.

## Decisão

**Três estilos na tela, dois números no modelo.** A interface mostra três níveis de mestre ao
lado do nível de jogo dos agentes, com o equilibrado como padrão:

| Estilo | `gm_tactics` (λ) | `gm_mercy` | O que a criatura faz |
|---|---|---|---|
| aleatório | 0 | 0 | escolhe alvo e ataque ao acaso entre os legais |
| equilibrado | 5 | 0,5 | pondera como o mestre de mesa: espalha, poupa quem está machucado, revida |
| otimizado | ∞ (50 na API) | 0 | foca sempre o agente com menos PV, o simulador de antes |

O nível de jogo dos agentes (casual, atenta, otimizada) passa a valer só para os agentes.

**Piedade muda a utilidade do alvo, nunca a regra.** `gm_mercy` (m, de 0 a 1) mistura a
utilidade do foco de fogo com três termos (`src/ordem_tpk/rules/gm_style.py`):

    u(alvo) = (1 − m) · (−PV) + m · H · (espalhar − poupar + 0,5 · rancor)

- **espalhar** (peso 1): o agente que nenhuma ameaça atacou nesta rodada;
- **poupar** (peso 1): o agente machucado, com metade dos PV ou menos (livro p. 311);
- **rancor** (peso 0,5): o dano que esse agente causou nesta ameaça, dividido pelo de quem mais
  a feriu.

H é o maior PV máximo entre os candidatos, para os termos pesarem o mesmo que o foco em qualquer
NEX. O λ continua decidindo com que precisão o mestre segue essa utilidade. Com o argmax, um
empate vai para o agente com mais PV. A memória do mestre (quem já apanhou na rodada, quem feriu
qual ameaça) é uma só por combate, compartilhada pelas ameaças.

**m = 0 é o simulador de antes.** Sem piedade nenhum estilo é posto, nenhum dado a mais é rolado,
e o teste `test_optimal_tactics_reproduce_the_greedy_simulator_exactly` dá a mesma impressão
digital de antes.

**Dividir os ataques de uma ação ficou de fora.** A primeira versão fazia o mestre piedoso
escolher um alvo para cada ataque de uma ação (as duas Garras da Morte em dois agentes). Medido
no Monte Carlo, isso **subia** o TPK: dividir deixa todos os agentes perto de cair juntos em vez
de derrubar um por vez, o que é pior para o grupo. A ação inteira continua indo num alvo. Escolher
de propósito um ataque mais fraco também ficou de fora: a maioria das fichas tem um ataque só.

**Monotonia medida, não suposta.** Com λ fixo, mais piedade não pode subir o TPK. O teste
`test_more_mercy_never_raises_the_tpk_at_a_fixed_precision` joga 30 encontros sorteados do
catálogo genérico, 10 combates cada, com m = 0, 0,5 e 1, e exige a P(TPK) caindo. Por isso
`gm_mercy` entra no modelo com direção monotônica −1. O λ do mestre continua livre (0), e o
aleatório não é necessariamente o menos letal: atacar ao acaso também acerta quem está quase
caindo.

**Sorteio do dataset.** `tactics_sampling` em `configs/encounters.yaml` ganha dois campos.
Depois dos dois λ, se a mesa não for a ótima, em 10% dos encontros o mestre joga ao acaso (λ = 0,
piedade 0). Nos outros a piedade sai de uma Beta(2, 2): média 0,5, perto de 70% das mesas entre
0,25 e 0,75, poucas nos extremos. Nos 10% de mesas ótimas a piedade fica em 0. O sorteio vem
depois do resto do encontro, então a mesma semente dá a mesma party e as mesmas ameaças.

## Consequências

- O dataset precisa ser gerado de novo e o modelo treinado com a coluna nova `gm_mercy`. O
  modelo salvo hoje não tem a coluna.
- `configs/training_region.yaml` ganhou a faixa de `gm_mercy` (0 a 1) à mão, só para os testes. A
  faixa de `gm_tactics` ainda começa em 1: até o novo treino recalcular a região, o mestre
  aleatório (λ = 0) cai fora do treino na regra por feature.
- A API aceita `gm_tactics` de 0 a 50 (50 = ∞) e `gm_mercy` de 0 a 1, padrão 0,5, nos endpoints
  de encontro e no sorteio (docs/api.md).
- As features de dano e de rodadas para derrubar o grupo continuam supondo o foco de fogo. A
  piedade como feature é o que deixa o modelo corrigir isso.

## Referências

- Fine, G. A. (1983). *Shared Fantasy: Role-Playing Games as Social Worlds*. University of
  Chicago Press.
- Shea, M. (Sly Flourish). *Choosing targets*. https://slyflourish.com/choosing_targets.html
- Shea, M. (Sly Flourish). *Roll to target*. https://slyflourish.com/roll_to_target.html
- Ammann, K. (2019). *The Monsters Know What They're Doing*. Saga Press.
- Spronck, P.; Sprinkhuizen-Kuyper, I.; Postma, E. (2004). *Difficulty Scaling of Game AI*.
  GAME-ON 2004.
- Spronck, P. et al. (2006). *Adaptive game AI with dynamic scripting*. Machine Learning 63,
  217–248. https://doi.org/10.1007/s10994-006-6205-6
- Hunicke, R.; Chapman, V. (2004). *AI for Dynamic Difficulty Adjustment in Games*. AAAI
  Workshop on Challenges in Game AI. https://users.cs.northwestern.edu/~hunicke/pubs/Hamlet.pdf
- McKelvey, R. D.; Palfrey, T. R. (1995), via ADR 0013.
