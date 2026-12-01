# Glossário

Cada termo do jogo tem um único nome em inglês no código. Um termo novo entra aqui no mesmo
commit em que é usado pela primeira vez.

## Encontro

| Termo no livro | Nome no código | Significado |
|---|---|---|
| TPK | `tpk` | Todos os agentes fora de combate ao mesmo tempo |
| Agente | `agent` | Personagem jogador |
| Grupo | `party` | Os agentes que enfrentam o encontro juntos |
| Party icônica | `iconic` (party pronta) | Party pronta com agentes oficiais das campanhas e seus retratos da wiki (ADR 0006) |
| Retrato | `portrait` | Arte de um agente ou ameaça, servida em `/art/` (ADR 0006) |
| Criatura | `creature` | Inimigo paranormal controlado pelo mestre |
| Ameaça | `threat` | Qualquer inimigo: criatura, pessoa ou animal |
| Encontro | `encounter` | Uma party contra um grupo de ameaças |
| VD (valor de desafio) | `challenge_value` | Força de uma ameaça, comparada com o NEX |
| NEX | `nex` | Nível de exposição paranormal do agente (5% a 99%) |
| Ficha | `stat block` (`ThreatSpec`) | Estatísticas impressas de uma ameaça |
| Fácil, equilibrado, difícil | `easy`, `balanced`, `hard` | Faixas do combate pela razão soma de VD / soma de NEX (livro p. 177) |
| Muito fácil, muito difícil | `very_easy`, `very_hard` | Razão abaixo de fácil ou acima de difícil; o livro manda evitar |
| Ameaça aproximada | `approximated_threats` | Ameaça sorteada como as outras, mas com habilidades especiais que o simulador só aproxima (ADR 0011) |
| Ameaça genérica | `generic_threat` | Ameaça sintética de um VD, derivada das fichas reais (ADR 0004) |
| Nível de jogo da mesa (casual, atenta, otimizada) | `party_tactics`, `gm_tactics` (λ, `DecisionPolicy`) | Precisão do softmax com que os agentes e o mestre escolhem entre as opções; ∞ (`OPTIMAL`) sempre escolhe a melhor (ADR 0013) |
| Estilo do mestre (aleatório, equilibrado, otimizado) | `gm_tactics` + `gm_mercy` (`GmStyle`) | Como o mestre joga as ameaças: ao acaso (λ 0), poupando os agentes (piedade de 0 a 1: espalha os ataques, evita quem está machucado, revida em quem mais o feriu) ou focando quem tem menos PV (λ ∞, piedade 0) (ADR 0019) |

## Personagem

| Termo no livro | Nome no código | Significado |
|---|---|---|
| Combatente | `combatant` | Classe |
| Especialista | `specialist` | Classe |
| Ocultista | `occultist` | Classe |
| Agilidade, Força, Intelecto, Presença, Vigor | `agility`, `strength`, `intellect`, `presence`, `vigor` | Atributos |
| PV (pontos de vida) | `hit_points` | Vida; em 0 o agente fica morrendo |
| PE (pontos de esforço) | `effort_points` | Recurso para habilidades de classe |
| SAN (sanidade) | `sanity` | Resistência mental |
| Defesa | `defense` | DT dos ataques contra o ser |
| DT | `dc` | Dificuldade de um teste |
| Leigo, treinado, veterano, expert | `untrained`, `trained`, `veteran`, `expert` | Graus de perícia |
| Luta | `melee` | Perícia de ataque corpo a corpo (Força) |
| Pontaria | `ranged` | Perícia de ataque à distância (Agilidade) |
| Fortitude, Reflexos, Vontade | `fortitude`, `reflexes`, `will` | Perícias de resistência |
| Ocultismo | `occultism` | Perícia (Intelecto); o teste ao conjurar decide se o ritual custa SAN |
| Diplomacia | `diplomacy` | Perícia (Presença) que Acalmar pede treinada |
| Medicina | `medicine` | Perícia (Intelecto) dos primeiros socorros; o simulador supõe que só quem é treinado leva o kit, e sem kit o teste tem –5 |
| Perícias da classe | `trained_grades` | Perícias que a classe sempre treina (ocultista: Ocultismo e Vontade), mesmo fora da ficha |
| Patente | `rank` | Posição na Ordem; limita itens por categoria (`item_limits_by_nex`, ADR 0005) |
| Ataque especial | `special_attack` | Poder do combatente: PE por +5 em ataque ou dano |
| Limite de PE | `effort_limit` | Máximo de PE gasto por turno, fixado pelo NEX (`effort_limit_per_turn`) |
| Transcender, Sangue de Ferro | `iron_blood` (`sanity_bonus`) | Poder de classe que dá um poder paranormal sem ganhar SAN naquele NEX; o único modelado é Sangue de Ferro, +2 PV por NEX (ADR 0017) |
| Perito | `expert` | Poder do especialista: PE por um dado extra num teste de perícia escolhida, nunca Luta ou Pontaria |
| Ritual | `ritual` | Efeito paranormal conjurado com PE; acerta sem teste de ataque, o alvo faz teste de resistência |
| Círculo | `circle` | Nível de um ritual (1º a 4º); o NEX do ocultista libera cada círculo e fixa o custo em PE |
| Área (de ritual) | `area` (`all_in_area`) | Ritual que atinge todos os inimigos; o que atinge aliados (`hits_allies`) só é conjurado sem aliado de pé |
| Sustentado | `sustained` | Ritual que se mantém pagando 1 PE no início de cada turno do conjurador |
| Trilha | `trail` | Especialização da classe escolhida em NEX 10%; dá poderes em NEX 10, 40, 65 e 99% (`configs/trails.yaml`) |
| Efeito (de poder de trilha) | `effect` (`kind`) | Mudança tipada que um poder de trilha faz na conta do combate; `modeled: false` quando não muda nada sem mapa |
| PE temporários | `temporary_effort` | PE extras que somem no fim da cena |
| Orçamento de PE do turno | `effort_budget` (`spent`, `limit_left`) | O que ainda cabe no limite de PE neste turno; o simulador segue comprando habilidades da trilha até ele acabar |
| Opção de gasto | `Option` (`best_option`) | Algo que o turno pode comprar com PE, pontuado em PV esperados (dano causado ou PV mantidos); compra-se a de maior nota |
| Valor de luta | `fight_worth` | O que vale manter um agente na luta: 3 turnos do dano esperado dele; pontua primeiros socorros, Acalmar e Reanimação |
| Opção de cuidado | `care_options` (`CareTurn`) | Curar, estabilizar, acalmar ou reanimar um aliado; o turno troca o ataque por ela quando vale mais |
| Reanimação | `revive` | Poder do Médico de Campo: uma vez por cena traz de volta, com 1 PV, um aliado morto que não caiu por dano massivo |
| Reação de trilha | `taunt`, `halve_damage`, `reroll` | Cai Dentro puxa o ataque para quem provoca; Duro de Matar e Abraçar a Dor dividem um golpe por dois; Inspirar Confiança deixa um aliado rolar de novo o ataque que errou |
| Ação padrão extra | `extra_action` (`granted_actions`) | Mais uma ação padrão no turno (Surto de Adrenalina, Sempre Alerta) ou no próximo turno de cada aliado (Oficial Comandante) |
| Ataque extra | `extra_attack` | Mais um ataque depois da ação (Ataque Extra, Amplo, Brecha na Guarda, Conjuração Marcial) |
| Arma favorita | `favorite_weapon` | Arma escolhida pelo Aniquilador; conta categorias abaixo para a patente |
| Ataque furtivo | `sneak_attack` | Dados extras contra alvo desprevenido, uma vez por rodada |
| Ritual de Medo | `fear_ritual` | Ritual do elemento Medo; criaturas são imunes e conjurar sempre custa SAN |
| Ritual de cura | `healing_ritual` | Ritual que devolve PV (Cicatrização, Transfusão Vital); acorda o inconsciente, mas não encerra morrendo |
| Forma discente, verdadeira | `discente`, `verdadeiro` (`form`) | Versão avançada de um ritual: custa PE a mais e pede círculo mínimo |
| Elemento (de ritual ou criatura) | `element` | Sangue, Morte, Conhecimento, Energia ou Medo; pessoas e ameaças genéricas não têm |
| Elemento opressor | `oppresses` (`element_save_dice`) | Ritual do elemento que oprime o da criatura tira 2 dados do teste de resistência dela; do mesmo elemento, dá 2 |
| Ritual de buff | `buff_ritual` | Ritual que melhora os números de um membro da party pela cena (Arma Atroz, Aprimorar Físico, Armadura de Sangue, Ódio Incontrolável); custa a ação padrão do ocultista |
| Ritual de debuff | `hex_ritual` (`Hex`) | Ritual que enfraquece um inimigo pela cena (Espirais da Perdição, Definhar): dados a menos no ataque e em Fortitude e Reflexos, Defesa a menos; custa a ação padrão do ocultista |
| Fraco, debilitado, vulnerável, fatigado, exausto | `physical_save_dice`, `attack_dice`, `defense` (`Hex`) | Condições que um ritual de debuff deixa: –1d20 ou –2d20 em testes de Agilidade, Força e Vigor; –2 na Defesa; fatigado = fraco + vulnerável; exausto = debilitado + lento + vulnerável |
| Resistência parcial | `partial` (`pass_damage`) | Quem passa no teste sofre um dano menor fixo do ritual, em vez da metade (Inexistir) |

## Combate

| Termo no livro | Nome no código | Significado |
|---|---|---|
| Agredir | `attack` | Ação padrão de atacar |
| Margem de ameaça | `threat_range` | Menor valor do d20 que causa crítico |
| Multiplicador | `multiplier` | Quantas vezes os dados de dano multiplicam no crítico |
| Morrendo | `dying` | Em 0 PV; morre ao iniciar 3 turnos assim na cena |
| Caído | `down` (`agents_down`, `downed`) | Morrendo, morto ou insano, fora da luta; TPK é a party inteira caída ao mesmo tempo |
| Insano | `insane` (`Status.INSANE`) | Três turnos enlouquecendo: o agente vira NPC do mestre e conta como fora da luta |
| Cuidado (SAN e cura) | `care` (`CareRules`, `CareState`) | Regras de SAN e cura do combate, e o que a cena conta de cada ser (vezes acalmado, estabilizado) |
| Dano massivo | `massive_damage` | Dano ≥ metade dos PV de uma vez exige Fortitude |
| Primeiros socorros | `first_aid` | Medicina DT 20 (+5 por vez na cena), ação padrão: o aliado morrendo fica com 1 PV |
| Dano mental | `mental_damage` | Dano que reduz a SAN, nunca os PV |
| Presença Perturbadora | `disturbing_presence` | Ao ver a criatura: Vontade contra a DT dela ou dano mental (metade se passar); NEX alto é imune |
| Origem Paranormal | `paranormal_origin` | Criatura sem SAN, imune a dano mental e a rituais de Medo |
| Perturbado | `perturbed` | SAN abaixo da metade; só efeito de interpretação |
| Enlouquecendo | `going_insane` | Em SAN 0; ao iniciar 3 turnos assim na cena fica insano (`insane`), fora da luta |
| Acalmar | `calm` | Diplomacia DT 20 (+5 por vez na cena) deixa um aliado enlouquecendo com SAN 1 |
| Proteção | `protection` | Armadura: soma Defesa |
| Proteção leve | `light` | Proteção de +5 Defesa, exige proficiência em proteção leve |
| Proteção pesada | `heavy` | Proteção de +10 Defesa e RD 2 física; o combatente ganha a proficiência (`heavy_protection`) no NEX do poder Proteção Pesada |
| Modificação de arma | `weapon_modification` | Melhoria que sobe a categoria da arma em I (certeira, cruel, mira laser…) |
| Modificação de proteção | `protection_modification` | Melhoria que sobe a categoria da proteção em I (reforçada, blindada) |
| Maldição | `curse` | Modificação paranormal de arma, proteção ou acessório com elemento (`element`); a 1ª sobe a categoria em II, as seguintes em I (livro p. 144) |
| Acessório amaldiçoado | `accessory_curses` | Utensílio ou vestimenta (categoria I) com maldições: Defesa, PV, PE, DT ou +1 em atributo |
| Elemento opressor | `oppresses` | Sangue > Conhecimento > Energia > Morte > Sangue; um item não junta maldições de elementos assim |
| Armas pesadas | `heavy_weapons` | Bazuca, lança-chamas e metralhadora; só com o poder Armamento Pesado |
| Proficiência | `proficiency` | Categoria de arma ou proteção que a classe usa sem penalidade |
| Categoria (de item) | `category` | 0 a IV: quão raro e poderoso é um item; a patente limita quantos de cada |
| Munição | `ammo` | Item à parte que a arma de disparo ou de fogo precisa (`ammo_category`); ocupa vaga no limite da patente |
| Flechas, balas curtas, balas longas, cartuchos | `arrows`, `short_bullets`, `long_bullets`, `shells` | Tipo de munição (`ammo`); as modificações de munição (`bullets`) servem só em balas |
| Ataque desarmado | `unarmed` | Golpe sem arma, 1d3 de dano não letal |
| RD (resistência a dano) | `resistance` | Reduz o dano de um tipo |
| Arma de disparo/fogo | `firing` | Não soma Força ao dano |
| Arremesso | `thrown` | Soma Força ao dano |
| Surpreendido | `surprise` (`surprised`) | Lado que não percebeu o inimigo: desprevenido e sem turno na 1ª rodada; sem bloqueio nem esquiva |
| Desprevenido | `flat_footed` | –5 na Defesa e –1 dado em Reflexos |
| Indefeso | `helpless` | Desprevenido com –10 na Defesa no lugar de –5 |
| Inconsciente | `unconscious` | Indefeso, sem ações nem reações; cura de 1+ PV encerra |
| Machucado | `hurt` | Com metade dos PV ou menos; alguns poderes de trilha dependem disso |
| Reação defensiva | `defensive_reaction` | Bloqueio, contra-ataque ou esquiva: uma por rodada, exige a perícia treinada |
| Bloqueio | `block` | Reação contra ataque corpo a corpo: RD igual ao bônus de Fortitude |
| Contra-ataque | `counterattack` | Reação a um ataque corpo a corpo que errou: um ataque contra o atacante |
| Esquiva | `dodge` | Reação contra ataque: soma o bônus de Reflexos na Defesa |
| Mirar | `aimed` | Ação de movimento de quem treinou Pontaria; sem mapa, todo tiro de quem é treinado sai mirado |
| Corpo Fechado | `aimed_shot_ignores_immunities` (`aimed_ignores`) | Imunidades que um tiro mirado ignora (Carniçal Preto da Morte, livro p. 211) |

## Tipos de dano e elementos

| Termo no livro | Nome no código |
|---|---|
| Balístico, corte, impacto, perfuração | `ballistic`, `slashing`, `impact`, `piercing` |
| Fogo, frio, eletricidade, químico, mental | `fire`, `cold`, `electricity`, `chemical`, `mental` |
| Sangue, Morte, Conhecimento, Energia, Medo | `blood`, `death`, `knowledge`, `energy`, `fear` |

## Fora do simulador

Mecânicas que o simulador não modela; a demo as lista no aviso fixo (RF01.e).

| Termo no livro | Nome no código | Significado |
|---|---|---|
| Poder de classe | `class_power` | Poderes escolhidos a cada 15% de NEX (mais um na Versatilidade, NEX 50%); só os do bloco `class_powers` de `configs/powers.yaml` entram, com efeitos no vocabulário das trilhas; os outros ficam de fora (ADR 0008). As trilhas estão em `configs/trails.yaml` (ADR 0009) |
| Posicionamento, cobertura, fuga | `positioning` | Onde cada ser está na cena; a simulação não tem mapa |
| Habilidade especial (de criatura) | `special_ability` | Poder da ficha da criatura além dos ataques |

## Demo

| Termo na tela | Nome no código | Significado |
|---|---|---|
| Tranquilo, tenso, perigoso, mortal | `calm`, `tense`, `dangerous`, `deadly` | Veredito por P(TPK): < 5%, 5–15%, 15–35%, > 35% (RF01.b) |
| Fora do que o modelo viu no treino | `outside_training` | Encontro cujo vetor de features fica longe dos encontros de treino: `ood_score` acima de 1 (ADR 0010) |
| Escore de distância ao treino | `ood_score` | Distância ao 5º vizinho de treino dividida pelo limiar do detector (ADR 0010) |
| Habilidades aproximadas | `simulator_approximates` | Ameaça com habilidades que o simulador só aproxima; o aviso vale para modelo e simulação |
| Resposta principal | `monte_carlo_leads` | Qual número a tela destaca: o modelo, ou a simulação quando o modelo não serve |
| Veredito (tranquilo, tenso, perigoso, mortal) | `verdict` | Palavra e cor da faixa de P(TPK): <5%, 5–15%, 15–35%, >35% (RF01.b) |
| "x em 100 combates" | `natural_frequency` | Probabilidade dita como frequência (RF01.a) |

## Features de mecânica

Resumos das mecânicas que PV, dano e VD não mostram, calculados da ficha sem simular (ADR 0014).

| Termo | Nome no código | Significado |
|---|---|---|
| Regras da mesa | `TableRules` | Lado surpreendido e regras de reação e cuidado do catálogo que as features leem |
| Dano extra das trilhas | `party_trail_damage_per_round_min` | Dano esperado que as compras de trilha somam à rodada depois da ação principal, dentro do limite de PE, na ameaça em que rendem menos |
| Cura na cena | `party_healing_per_scene` | PV esperados que rituais de cura e Paramédico devolvem em `SCENE_ROUNDS` rodadas |
| Chance de primeiros socorros | `party_first_aid_chance` | Chance do melhor socorrista do grupo passar na DT base |
| Dano evitado por reação | `reaction_damage_saved_per_round_min` | Dano esperado que esquiva e bloqueio tiram por rodada, cada agente contra a ameaça que ele menos consegue evitar |
| Lado surpreendido | `party_surprised`, `threats_surprised` | 1 para o lado que começa surpreendido |

## Features contra as ameaças

Cada feature que olha as ameaças só pode piorar quando entra mais uma ameaça (ADR 0015).

| Termo | Nome no código | Significado |
|---|---|---|
| Ameaça mais resistente | sufixo `_min` | O valor do grupo contra a ameaça em que ele rende menos, cada uma tomada sozinha |
| Dano do grupo na ameaça mais resistente | `party_damage_per_round_min` | Dano esperado do grupo por rodada contra a ameaça que ele menos fere |
| Maior Defesa das ameaças | `threat_defense_max` | A Defesa mais alta entre as ameaças |
| Rodadas para derrubar as ameaças | `rounds_for_party_to_drop_threats` | Tempo para o grupo tirar os PV de cada ameaça, a de menos PV primeiro, com o dano dos turnos prévios dos agentes que ainda estão de pé; teto em `ROUNDS_CAP` (ADR 0018) |
| Rodadas para derrubar o grupo | `rounds_for_threats_to_drop_party` | Soma, agente por agente, dos PV dele sobre a pressão das ameaças nele, nunca menos de um turno de ameaça; teto em `ROUNDS_CAP` (ADR 0018) |
| Turno prévio | `party_damage_schedule` | Dano esperado de cada um dos primeiros `PREVIEW_ROUNDS` turnos de cada agente contra uma ameaça, jogado pelo código do simulador sem rolar dado |
| Pressão das ameaças | `_pressure` | Dano esperado por rodada de todas as ameaças num agente, menos a reação que mais salva |
| Vantagem de iniciativa | `initiative_edge` | Chance do agente agir antes da ameaça mais rápida |

## Registro de runs

| Termo | Nome no código | Significado |
|---|---|---|
| Run | `run` | Uma execução registrada no MLflow: geração de dataset, treino ou experimento |
| Run filho | child run | Run aberto dentro de outro: um por modelo no treino, um por experimento |
| Versão do simulador | `simulator_version` | SHA-256 de `configs/` e `src/ordem_tpk/rules`; muda quando uma regra muda |
| Combates por encontro | `simulations`, `combats` | Quantas vezes o treino luta o mesmo encontro (`SIMS`); `combats` conta os de mesmo desfecho numa linha compactada (ADR 0021) |
| Simulações equivalentes | `equivalent_simulations` | Quantos combates novos de Monte Carlo erram o mesmo que o modelo contra a referência (E2, ADR 0021) |
| Faixa de NEX | `nex_band` | NEX médio da party em faixas de 20 (`nex_00_19` ... `nex_80_99`), para a taxa de TPK do dataset |
