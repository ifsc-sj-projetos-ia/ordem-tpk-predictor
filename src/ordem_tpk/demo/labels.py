"""Portuguese text the demo shows for the English names used in code (see CONTEXT.md).

Lookups fall back to the code name, so a config entry without a label still shows up.
"""

from collections.abc import Mapping

CLASS_LABELS: Mapping[str, str] = {
    "combatant": "Combatente",
    "specialist": "Especialista",
    "occultist": "Ocultista",
}

ATTRIBUTE_LABELS: Mapping[str, str] = {
    "agility": "Agilidade",
    "strength": "Força",
    "intellect": "Intelecto",
    "presence": "Presença",
    "vigor": "Vigor",
}

SKILL_LABELS: Mapping[str, str] = {
    "melee": "Luta",
    "ranged": "Pontaria",
    "fortitude": "Fortitude",
    "reflexes": "Reflexos",
    "will": "Vontade",
    "initiative": "Iniciativa",
    "medicine": "Medicina",
    "occultism": "Ocultismo",
    "diplomacy": "Diplomacia",
}

GRADE_LABELS: Mapping[str, str] = {
    "untrained": "Leigo",
    "trained": "Treinado",
    "veteran": "Veterano",
    "expert": "Expert",
}

PROTECTION_LABELS: Mapping[str, str] = {
    "light": "Proteção leve",
    "heavy": "Proteção pesada",
    "shield": "Escudo",
}

WEAPON_LABELS: Mapping[str, str] = {
    "pistol_whip": "Coronhada",
    "knife": "Faca",
    "hammer": "Martelo",
    "dagger": "Punhal",
    "baton": "Bastão",
    "machete": "Machete",
    "spear": "Lança",
    "staff": "Bordão",
    "bow": "Arco",
    "crossbow": "Besta",
    "pistol": "Pistola",
    "revolver": "Revólver",
    "hunting_rifle": "Fuzil de caça",
    "hatchet": "Machadinha",
    "nunchaku": "Nunchaku",
    "chain": "Corrente",
    "sword": "Espada",
    "rapier": "Florete",
    "axe": "Machado",
    "mace": "Maça",
    "battleaxe": "Acha",
    "scythe": "Gadanha",
    "katana": "Katana",
    "sledgehammer": "Marreta",
    "greatsword": "Montante",
    "chainsaw": "Motosserra",
    "compound_bow": "Arco composto",
    "arbalest": "Balestra",
    "submachine_gun": "Submetralhadora",
    "shotgun": "Espingarda",
    "assault_rifle": "Fuzil de assalto",
    "sniper_rifle": "Fuzil de precisão",
    "bazooka": "Bazuca",
    "flamethrower": "Lança-chamas",
    "machine_gun": "Metralhadora",
    "unarmed": "Desarmado",
}

BALANCE_LABELS: Mapping[str, str] = {
    "very_easy": "Muito fácil",
    "easy": "Fácil",
    "balanced": "Equilibrado",
    "hard": "Difícil",
    "very_hard": "Muito difícil",
}

FEATURE_LABELS: Mapping[str, str] = {
    "party_size": "Tamanho do grupo",
    "nex_mean": "NEX médio",
    "nex_min": "NEX mínimo",
    "nex_sum": "Soma de NEX",
    "n_combatant": "Combatentes no grupo",
    "n_specialist": "Especialistas no grupo",
    "n_occultist": "Ocultistas no grupo",
    "party_hit_points_total": "PV totais do grupo",
    "party_hit_points_min": "Menor PV do grupo",
    "party_defense_mean": "Defesa média do grupo",
    "party_damage_per_round": "Dano esperado do grupo por rodada",
    "threat_count": "Número de ameaças",
    "challenge_value_sum": "Soma de VD",
    "challenge_value_max": "Maior VD",
    "threat_hit_points_total": "PV totais das ameaças",
    "threat_defense_mean": "Defesa média das ameaças",
    "threat_damage_per_round": "Dano esperado das ameaças por rodada",
    "challenge_to_nex_ratio": "Razão VD/NEX",
    "rounds_for_threats_to_drop_party": "Rodadas para as ameaças derrubarem o grupo",
    "rounds_for_party_to_drop_threats": "Rodadas para o grupo derrubar as ameaças",
    "party_tactics": "Nível de jogo dos agentes",
    "gm_tactics": "Nível de jogo do mestre",
}

# Model names as reports/metrics.json keys them; established ML names stay in English.
MODEL_LABELS: Mapping[str, str] = {
    "rulebook": "Regra do livro",
    "logistic": "Regressão logística",
    "random_forest": "Random Forest",
    "boosting_calibrated": "Gradient Boosting",
}


def label(labels: Mapping[str, str], name: str) -> str:
    """The Portuguese label of ``name``, or ``name`` itself when there is none.

    >>> label(CLASS_LABELS, "combatant"), label(CLASS_LABELS, "unknown_class")
    ('Combatente', 'unknown_class')
    """
    return labels.get(name, name)
