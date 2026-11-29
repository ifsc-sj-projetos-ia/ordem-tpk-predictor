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
  "overrides": {                   // opcional (RF02); cada ajuste com observação
    "max_hit_points": {"value": 40, "note": "Trilha Tropa de Choque"}
  }
}

// ThreatPick: uma ameaça escolhida
{"id": "blood_zombie", "count": 2}

// Problem: um erro de validação para mostrar perto do campo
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
  "classes": [{"id": "combatant", "label": "Combatente", "weapons": ["sword", "..."], "protections": ["light"]}],
  "weapons": [{"id": "sword", "label": "Espada", "damage": "1d8", "critical": "19/x2", "kind": "melee"}],
  "protections": [{"id": "light", "label": "Proteção leve", "defense": 5}],
  "threats": [{"id": "blood_zombie", "label": "Zumbi de Sangue", "challenge_value": 20, "category": "creature", "element": "blood"}],
  "limits": {"max_threats": 12, "party_size": [1, 5]},
  "balance": {"easy": 0.5, "balanced": 1.0, "hard": 1.5}
}
```

### `POST /api/agents/suggest`

Uma ficha legal pronta para a classe e o NEX pedidos. Corpo: `{"class": "combatant", "nex": 10}`.
Resposta: `AgentSheet`.

### `POST /api/encounter/predict`

Resposta instantânea do modelo para um encontro. Corpo:
`{"party": [AgentSheet], "threats": [ThreatPick]}`.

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
    "factors": [{"text": "As ameaças derrubam a party em ~3 rodadas.", "direction": "up"}]
  },
  "in_training_range": true,
  "notices": [{"id": "book_disagrees", "text": "O livro diz equilibrado, mas a simulação mostra risco alto."}]
}
```

### `POST /api/encounter/simulate`

Monte Carlo ao vivo. Corpo: `{"party": [...], "threats": [...], "n": 1000, "seed": 0}`.

```jsonc
{
  "n": 1000,
  "elapsed_ms": 140,
  "p_tpk": {"value": 0.17, "low": 0.15, "high": 0.19},       // intervalo de Wilson 95%
  "p_any_death": {"value": 0.50, "low": 0.47, "high": 0.53},
  "rounds": {"median": 4, "p10": 2, "p90": 7},
  "model_disagrees": false        // true quando |modelo - Monte Carlo| > 10 p.p.
}
```

### `GET /api/presentation`

Os encontros roteirizados do modo apresentação, para o catálogo ativo: party, ameaças e o papel
de cada um na história (`book_says_balanced_but_deadly`, `easy`, `near_certain_tpk`), mais as
métricas do modelo contra o livro (de `reports/metrics.json`) quando existirem.

### `GET /api/presets`

Parties e cenários prontos (RF03): `{"parties": [{"id", "label", "nex", "party": [AgentSheet]}],
"scenarios": [{"id", "label", "threats": [ThreatPick]}]}`.

## Servir a interface

O mesmo processo serve a API em `/api` e a interface já construída (`web/dist`) em `/`, para a
demo rodar em qualquer máquina só com `uv run` e sem Node.
