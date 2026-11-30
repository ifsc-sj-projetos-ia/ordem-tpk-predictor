# Contrato da API

A interface React (`web/`) fala com o backend Python (`src/ordem_tpk/api/`) só por estes
endpoints. Chaves JSON em inglês; textos para o mestre (`label`, `message`, `text`) em português.
Todo endpoint responde em menos de 1 s, exceto `/simulate` (alvo: menos de 3 s para 1.000
simulações).

## Tipos

```jsonc
// AgentSheet: a ficha de um agente
{
  "name": "Agente 1",
  "class": "combatant",            // combatant | specialist | occultist
  "nex": 10,
  "attributes": {"agility": 2, "strength": 3, "intellect": 1, "presence": 1, "vigor": 2},
  "grades": {"melee": 5, "ranged": 0, "fortitude": 0, "initiative": 0},  // 0, 5, 10, 15
  "weapon": "sword",
  "protection": "light",           // ou null
  "trail": "annihilator",          // opcional: trilha da classe (configs/trails.yaml), só a
                                   // partir do NEX 10; ausente ou null = sem trilha
  "powers": ["heavy_blow"],        // opcional: poderes de classe de configs/powers.yaml
                                   // (class_powers), contados pelo NEX e com pré-requisitos;
                                   // outros nomes ficam só declarados
  "modifications": ["energetic", "defense"],  // opcional: modificações e maldições de arma e
                                   // proteção e maldições do acessório (configs/powers.yaml);
                                   // maldições só a partir do NEX 30
  "overrides": {                   // opcional (RF02); cada ajuste com observação
    "max_hit_points": {"value": 40, "note": "Trilha Tropa de Choque"}
  },
  "portrait": "/art/agents/joui_jouki.webp"   // opcional, só exibição: vem nas parties icônicas
}                                  // de /api/presets e pode voltar no corpo; não muda a simulação

// ThreatPick: uma ameaça escolhida
{"id": "blood_zombie", "count": 2}

// Problem: um erro de validação para mostrar perto do campo (sempre em português)
{"field": "party[0].attributes.strength", "message": "Força acima de 3 só com aumento de NEX."}

// Probability: probabilidade com intervalo (Monte Carlo) ou sem (modelo)
{"value": 0.18, "low": 0.16, "high": 0.20}   // low/high ausentes no modelo
```

## Endpoints

### `GET /api/catalog`

Tudo que a interface precisa para montar os formulários.

```jsonc
{
  "source": "real",                // real | generic (ADR 0001)
  "nex_levels": [5, 10, 15, 20, 25, 30, 35, 40, 45, 50],   // só até o máximo do treino
  "classes": [{"id": "combatant", "label": "Combatente", "weapons": ["sword", "..."], "protections": ["light"],
               "trails": [{"id": "annihilator", "label": "Aniquilador"}],      // configs/trails.yaml
               "powers": [{"id": "heavy_blow", "label": "Golpe Pesado"}]}],   // poderes de classe, configs/powers.yaml
  "weapons": [{"id": "sword", "label": "Espada", "damage": "1d8", "critical": "19/x2", "kind": "melee"}],
  "protections": [{"id": "light", "label": "Proteção leve", "defense": 5}],
  // modificações e maldições: item = weapon | protection | accessory; element só nas maldições;
  // applies_to: tipos de arma (melee, firing, firearm, bullets) ou ids de proteção, sem acessório
  "modifications": [{"id": "accurate", "label": "Certeira", "item": "weapon", "applies_to": ["firing", "melee"]},
                    {"id": "vitality", "label": "Vitalidade", "item": "accessory", "element": "blood"}],
  "threats": [{"id": "blood_zombie", "label": "Zumbi de Sangue", "challenge_value": 20, "category": "creature", "element": "blood",
               "portrait": "/art/threats/blood_zombie.webp"}],   // portrait: só se web/public/art/threats/<id>.webp existir (ADR 0006)
  "limits": {"max_threats": 12, "party_size": [1, 5],
             "trail_from_nex": 10, "curse_from_nex": 30},   // trilha e itens amaldiçoados a partir desses NEX
  "balance": {"easy": 0.5, "balanced": 1.0, "hard": 1.5}
}
```

### `POST /api/agents/suggest`

Uma ficha legal pronta para a classe e o NEX pedidos. Corpo: `{"class": "combatant", "nex": 10}`.
Resposta: `AgentSheet` (nome "Agente 1"). Classe ou NEX inexistente: 422 com `problems`.

### `POST /api/encounter/predict`

Resposta instantânea do modelo para um encontro. Corpo:
`{"party": [AgentSheet], "threats": [ThreatPick], "surprise": "none"}`.

`surprise` é opcional e vale nos três endpoints de encontro (`predict`, `simulate`, `sweep`):
`none` (padrão), `party` (os agentes começam surpreendidos) ou `threats` (as ameaças). O lado
surpreendido perde a 1ª rodada, fica desprevenido até o primeiro turno e não reage (ADR 0009).
O modelo e a simulação levam a surpresa em conta: ela vira as features `party_surprised` e
`threats_surprised` (ADR 0014). No treino, 5% dos combates começam com cada lado surpreendido.

`party_tactics` e `gm_tactics` também são opcionais nos três: o nível de jogo dos agentes e do
mestre, a precisão λ com que cada lado escolhe alvo, ataque, ritual, PE e reação (ADR 0013).
Número de 1 a 20, padrão 5 ("atenta"). A interface usa 2 (casual), 5 (atenta) e 15
(otimizada) para os agentes. Fora da faixa: 422 com `problems`. O modelo e a simulação usam os
dois.

`gm_tactics` aceita também 0 (as ameaças escolhem ao acaso) e vai até 50, que vale λ = ∞ (o
argmax de antes, sempre no agente com menos PV). `gm_mercy`, também opcional nos três, é quanto o
mestre poupa os agentes ao escolher o alvo, de 0 a 1, padrão 0,5 (ADR 0019): espalha os ataques
entre quem ainda não apanhou na rodada, evita quem já está machucado e revida em quem mais feriu
a ameaça. Muda só a escolha do alvo, nunca dado, ficha ou regra. A interface mostra três estilos
de mestre:

| Estilo | `gm_tactics` | `gm_mercy` |
|---|---|---|
| aleatório | 0 | 0 |
| equilibrado (padrão) | 5 | 0,5 |
| otimizado | 50 | 0 |

```jsonc
{
  "valid": true,
  "problems": [],                  // Problem[]; com problemas, os outros campos podem faltar
  "book": {"vd_sum": 40, "nex_sum": 40, "ratio": 1.0, "band": "balanced", "label": "Equilibrado"},
  "model": {
    "available": true,             // false sem o arquivo do modelo
    "p_tpk": {"value": 0.18},
    "p_any_death": {"value": 0.52},
    "verdict": {"id": "deadly", "label": "Mortal"},   // calm | tense | dangerous | deadly
    "factors": [{"text": "A ameaça mais forte tem VD 60: aumenta um pouco o perigo", "direction": "up"}],
    "ood_score": 0.42              // distância ao treino; acima de 1, fora do treino
  },                               // sem modelo: "model": {"available": false} e um aviso
  "in_training_range": true,
  "notices": [{"id": "book_disagrees", "text": "O livro diz equilibrado, mas a simulação mostra risco alto."}]
}
```

Ids de `notices`: `model_unavailable` (sem arquivo do modelo, ou só o modelo do outro catálogo),
`model_failed` (o modelo falhou neste encontro), `outside_training` (fora do que o modelo viu no
treino: vale a simulação), `simulator_approximates` (alguma ameaça escolhida tem habilidades que o
simulador só aproxima; vale para o modelo e para a simulação, e o texto traz os nomes) e
`book_disagrees`. Com `valid: false` a resposta é 200 e traz só `valid` e `problems`.

`in_training_range` vem do detector de fora do treino salvo com o modelo (`model/ood.py`): a
distância do vetor de features do encontro, padronizado, ao 5º vizinho mais próximo entre os
encontros de treino. `model.ood_score` é essa distância dividida pelo limiar; o limiar é o
percentil 99 da mesma distância nos encontros de teste, então cerca de 1% dos encontros sorteados
como o treino passa de 1. Um modelo salvo antes do detector não manda `ood_score`, e aí valem as
faixas por feature de `configs/training_region.yaml` e o limite de mistura de NEX.

As ameaças aproximadas vêm de `configs/encounters.yaml`, na chave `approximated_threats` (id →
motivo, ou lista de ids; ADR 0011).

### `POST /api/encounter/simulate`

Monte Carlo ao vivo. Corpo: `{"party": [...], "threats": [...], "n": 1000, "seed": 42}`
(`n` de 1 a 10.000, padrão 1.000; `seed` padrão 42). Encontro inválido: 422 com `problems`.

```jsonc
{
  "n": 1000,
  "elapsed_ms": 140,
  "p_tpk": {"value": 0.17, "low": 0.15, "high": 0.19},       // intervalo de Wilson 95%
  "p_any_death": {"value": 0.50, "low": 0.47, "high": 0.53},
  "rounds": {"median": 4, "p10": 2, "p90": 7},
  "model_disagrees": false,       // true quando |modelo - Monte Carlo| > 10 p.p.
  "agents": [                     // um por agente, na ordem da party
    {"index": 0, "name": "Agente 1", "p_down": 0.42, "p_dead": 0.11}
  ],
  "threats": [                    // um por id de ameaça, cópias somadas
    {"id": "blood_zombie", "damage_share": 0.73}
  ]
}
```

`p_down` é a fração dos combates em que o agente caiu (morrendo ou morto) e `p_dead` a fração em
que ele morreu. `damage_share` é a parte de todo o dano que o grupo sofreu vinda daquela ameaça,
medida em PV perdidos; as partes somam 1, ou ficam todas em 0 se ninguém levou dano.

### `GET /api/presets`

Parties e cenários prontos (RF03): `{"parties": [{"id", "label", "nex", "party": [AgentSheet], "iconic"}],
"scenarios": [{"id", "label", "threats": [ThreatPick]}]}`.

Todas as parties são icônicas (agentes oficiais das campanhas, ADR 0006): vêm com `"iconic": true`
e cada ficha com `"portrait"` (`/art/agents/<id>.webp`). A primeira é a do encontro inicial da
calculadora.

### `POST /api/encounter/random`

Um encontro sorteado pelo mesmo sorteador do dataset (`dataset/sampling.py`, configurações em
`configs/encounters.yaml`): sempre dentro do que o modelo viu no treino e com fichas legais.
Corpo opcional:

```jsonc
{"seed": 7}                                          // sem seed: um sorteio novo a cada chamada
{"keep_party": true, "party": [AgentSheet], "seed": 7}   // mantém o grupo, sorteia só as ameaças
{"party_tactics": 2, "gm_tactics": 15, "gm_mercy": 0}   // opcionais (padrão 5, 5 e 0,5); voltam na resposta
```

Resposta no formato de `/predict`: `{"party": [AgentSheet], "threats": [ThreatPick], "surprise":
"none", "party_tactics": 5, "gm_tactics": 5, "gm_mercy": 0.5}`. O nível de jogo e o estilo do
mestre não são sorteados: são os da mesa, e voltam como vieram.
Cada agente sorteado leva o nome e o `portrait` de um agente oficial diferente da mesma classe,
tirado das parties prontas; a ficha é a do sorteio, no NEX sorteado. Com `keep_party` o grupo
volta como veio (com `portrait`, se tinha). As ameaças com retrato (`/art/threats/<id>.webp`) têm
preferência: o sorteio usa só elas quando conseguem preencher o orçamento de VD, senão o
catálogo inteiro. Com `keep_party` o orçamento é a razão VD/NEX sorteada vezes a soma dos NEX do
grupo, e nunca fica abaixo da ameaça mais barata. `surprise` também é sorteado.
`keep_party` sem `party`: 422 com `problems`.

### `GET /api/model`

O que o modelo aprendeu e como ele se sai, para a tela de estatísticas. Vem de
`reports/metrics.json` e `reports/experiments/summary.json` do catálogo ativo (no genérico,
`reports/generic/...`), lidos uma vez ao subir o servidor; um bloco cujo arquivo não existe, ou
cujo relatório (de um treino antigo) não traz a parte que ele lê, é omitido. Sem nenhum
relatório a resposta é `{}`.

```jsonc
{
  "trained_on": {"train_encounters": 39700, "test_encounters": 9927},
  "metrics": [   // rótulo TPK, conjunto de teste; um item por modelo do relatório, na ordem dele
    {"model": "rulebook", "label": "Regra do livro", "roc_auc": 0.78, "brier": 0.20, "mae_vs_mc": 0.34},
    {"model": "boosting_calibrated", "label": "Gradient Boosting", "roc_auc": 0.97, "brier": 0.07, "mae_vs_mc": 0.05}
  ],               // (rulebook, logistic, random_forest, boosting_calibrated); mae_vs_mc ausente se não medido
  "calibration": {   // pontos (previsto, observado) por faixa, uma chave por modelo de "metrics"
    "rulebook": [{"predicted": 0.1, "observed": 0.02, "count": 812}],
    "boosting_calibrated": [{"predicted": 0.1, "observed": 0.11, "count": 840}]
  },
  "importance": [{"feature": "rounds_for_threats_to_drop_party", "label": "Rodadas para as ameaças derrubarem o grupo", "value": 1.93}],
  "learning_curve": [{"rows": 1000, "model": 0.93, "logistic": 0.94}]   // ROC-AUC por tamanho do treino
}
```

`importance` é o |SHAP| médio do rótulo TPK, maior primeiro. `learning_curve` vem em ordem
crescente de `rows`, com a média entre sementes quando há mais de uma.

### `POST /api/encounter/sweep`

O modelo respondendo várias versões do encontro de uma vez (o que só um modelo instantâneo
consegue). Corpo: o encontro mais `vary`:

```jsonc
{"party": [...], "threats": [...], "vary": {"kind": "threat_count", "id": "blood_zombie", "max": 8}}
// ou {"kind": "nex"}: a party inteira em cada NEX do treino
```

Resposta: `{"points": [{"x": 1, "p_tpk": 0.04, "p_any_death": 0.2, "in_training_range": true}], "notices": []}`,
um ponto por valor de `x` (contagem da ameaça ou NEX), `x` crescente. Todas as versões vão ao
modelo numa única chamada, sem SHAP.

- `threat_count`: a contagem de `id` vai de 1 a `max` e as outras ameaças ficam como estão; `id`
  pode ser uma ameaça que ainda não está no encontro (entra com a contagem de `x`). `id` e `max`
  são obrigatórios, `id` precisa existir no catálogo ativo e `max` vai de 1 a
  `limits.max_threats` (12). O total pode passar de 12 somando as outras ameaças: aí o ponto
  vem com `in_training_range: false`, não com erro.
- `nex`: `x` percorre `nex_levels` de `/api/catalog` (só os NEX do treino), com cada ficha igual
  e só o NEX trocado; a ficha não é revalidada nesse NEX. `id` e `max` são ignorados.
- `in_training_range` de cada ponto usa a mesma regra de `/predict` (o detector, quando o modelo
  tem um).
- Encontro inválido ou `vary` inválido: 422 com `problems` (como `/simulate`; `field` começa com
  `vary.` para o `vary`).
- Sem modelo, ou com o modelo falhando: os pontos vêm só com `x` e `in_training_range`, e
  `notices` traz `model_unavailable` ou `model_failed` (mesmos ids e textos de `/predict`).

### Campos extras

- `/predict` → `model.contributions`: `[{"feature": "...", "label": "...", "shap": 0.84, "value": 3}]`,
  todas as features com a contribuição SHAP (log-odds) daquele encontro, maior módulo primeiro,
  e o valor da feature (`value`) nesse encontro.
- `/predict` → `model.base_log_odds` e `model.raw_p_tpk`, para a cascata SHAP: `base_log_odds` é o
  valor esperado do SHAP (log-odds) do boosting explicado, onde a cascata começa;
  `raw_p_tpk = sigmoid(base_log_odds + soma dos shap)` é a probabilidade desse boosting. Sem
  calibração isotônica (ver `docs/relatorio.md`), `p_tpk` é ela mesma, só limitada a [0,005; 0,995]
  (e, para P(morte), nunca abaixo de P(TPK)); a chave `boosting_calibrated` fica pelo contrato.
- `/predict` → `model.trajectory`: `[{"trees": 1, "p_tpk": 0.26}, …, {"trees": 300, "p_tpk": 0.047}]`,
  a P(TPK) do boosting depois das primeiras `trees` árvores (`staged_predict_proba`), em até 32
  pontos espaçados do 1º ao último; o último ponto é o modelo inteiro e vale `p_tpk`. Mesmos
  limites de `p_tpk`. A interface usa para mostrar o modelo somando árvores. Custa de 4 a 20 ms por
  pedido; se falhar, o campo não vem e o resto da resposta fica igual.
- `/predict` → `model.tree_paths`: o caminho do encontro em 3 árvores do próprio boosting (a 1ª, a
  do meio e a última), `[{"tree": 1, "steps": [{"feature": "rounds_for_threats_to_drop_party",
  "label": "Rodadas para as ameaças derrubarem o grupo", "threshold": 3.0, "went_left": false}, …],
  "leaf_value": -0.059}, …]`. Cada passo é um corte da árvore: `went_left` diz que o valor do
  encontro ficou em `threshold` ou abaixo (o limiar já vem na escala da feature, não no bin).
  `leaf_value` é o log-odds que a folha soma, já com a taxa de aprendizado. A interface desenha a
  árvore e acende o caminho antes de contar o número. Custo desprezível (<1 ms); se falhar, o campo
  não vem.
- Sem modelo, `model` continua só `{"available": false}`: nenhum desses campos vem (nem como `null`).
- `/simulate` → `rounds_histogram`: `[{"rounds": 3, "count": 212}]` e `downed_histogram`:
  `[{"downed": 2, "count": 140}]` (quantos agentes terminaram caídos, morrendo ou mortos), das
  mesmas simulações. Valor crescente; um valor que não aconteceu fica de fora (não vem com
  `count: 0`), e a soma dos `count` é `n`.

## Erros

Em todas as respostas, um campo opcional sem valor fica de fora (nunca `null`): uma ficha sem
proteção volta sem a chave `protection`.


Corpo que não é JSON, campo faltando, tipo errado ou campo desconhecido: **422** com
`{"valid": false, "problems": [Problem]}`, o mesmo formato em todos os endpoints. `field` é o
caminho no corpo (`party[0].attributes.strength`, `threats[1].count`). Nunca 500 por entrada
inválida.

## Servir a interface

O mesmo processo serve a API em `/api` e a interface já construída (`web/dist`) em `/`, para a
demo rodar em qualquer máquina só com `uv run` e sem Node: `make serve` (ou `uv run python -m ordem_tpk.api`)
abre em <http://127.0.0.1:8000>. Qualquer caminho fora de `/api` que não seja arquivo devolve
`index.html`, para recarregar uma rota da interface. Sem `web/dist`, `/` mostra um aviso para
rodar `make web-build`.

Os retratos (`/art/...`) vêm de `web/public/art`, que o build copia para `web/dist/art`. Enquanto
`web/dist/art` não existir, o servidor serve `/art/` direto de `web/public/art`.
