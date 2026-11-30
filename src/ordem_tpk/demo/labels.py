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

# Class trails of configs/trails.yaml (rulebook p. 26-35).
TRAIL_LABELS: Mapping[str, str] = {
    "annihilator": "Aniquilador",
    "field_commander": "Comandante de Campo",
    "warrior": "Guerreiro",
    "special_operations": "Operações Especiais",
    "shock_trooper": "Tropa de Choque",
    "sniper": "Atirador de Elite",
    "infiltrator": "Infiltrador",
    "field_medic": "Médico de Campo",
    "negotiator": "Negociador",
    "technician": "Técnico",
    "conduit": "Conduíte",
    "flagellant": "Flagelador",
    "graduate": "Graduado",
    "intuitive": "Intuitivo",
    "paranormal_blade": "Lâmina Paranormal",
}

# Class powers of configs/powers.yaml (rulebook p. 25-34).
POWER_LABELS: Mapping[str, str] = {
    "heavy_blow": "Golpe Pesado",
    "sure_shot": "Tiro Certeiro",
    "hold_the_trigger": "Segurar o Gatilho",
    "heavy_protection": "Proteção Pesada",
    "defensive_reflexes": "Reflexos Defensivos",
    "war_tank": "Tanque de Guerra",
    "heavy_weapons": "Armamento Pesado",
    "advanced_ballistics": "Balística Avançada",
    "urban_ninja": "Ninja Urbano",
    "potent_ritual": "Ritual Potente",
    "element_specialist": "Especialista em Elemento",
}

# Modifications and curses of configs/powers.yaml (rulebook p. 60-62, 145-147).
MODIFICATION_LABELS: Mapping[str, str] = {
    "accurate": "Certeira",
    "cruel": "Cruel",
    "dangerous": "Perigosa",
    "long_barrel": "Alongada",
    "heavy_caliber": "Calibre Grosso",
    "laser_sight": "Mira Laser",
    "hollow_point": "Dum Dum",
    "explosive": "Explosiva",
    "reinforced": "Reforçada",
    "armored": "Blindada",
    "energetic": "Energética",
    "vibrant": "Vibrante",
    "predatory": "Predadora",
    "lancinating": "Lancinante",
    "antielement_blood": "Antielemento: Sangue",
    "antielement_death": "Antielemento: Morte",
    "antielement_knowledge": "Antielemento: Conhecimento",
    "antielement_energy": "Antielemento: Energia",
    "kinetic": "Cinética",
    "lethargic": "Letárgica",
    "defense": "Defesa",
    "vitality": "Vitalidade",
    "dexterity": "Destreza",
    "might": "Pujança",
    "disposition": "Disposição",
    "additional_effort": "Esforço Adicional",
    "potency": "Potência",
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
    "party_damage_per_round_min": "Dano do grupo na ameaça mais resistente",
    "threat_count": "Número de ameaças",
    "challenge_value_sum": "Soma de VD",
    "challenge_value_max": "Maior VD",
    "threat_hit_points_total": "PV totais das ameaças",
    "threat_defense_max": "Maior Defesa das ameaças",
    "threat_damage_per_round": "Dano esperado das ameaças por rodada",
    "challenge_to_nex_ratio": "Razão VD/NEX",
    "rounds_for_threats_to_drop_party": "Rodadas para as ameaças derrubarem o grupo",
    "rounds_for_party_to_drop_threats": "Rodadas para o grupo derrubar as ameaças",
    "party_tactics": "Nível de jogo dos agentes",
    "gm_tactics": "Nível de jogo do mestre",
    "gm_mercy": "Quanto o mestre poupa os agentes",
    "party_trail_damage_per_round_min": "Dano extra das trilhas na ameaça mais resistente",
    "party_healing_per_scene": "Cura do grupo na cena",
    "party_first_aid_chance": "Chance de primeiros socorros",
    "reaction_damage_saved_per_round_min": "Dano evitado por esquiva e bloqueio no pior golpe",
    "party_surprised": "Grupo surpreendido",
    "threats_surprised": "Ameaças surpreendidas",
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
