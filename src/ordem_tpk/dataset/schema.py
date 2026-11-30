"""Column contract of the simulated dataset, shared by the generator, the model and the demo.

Every feature is known before combat starts; nothing measured during combat (rounds,
damage dealt) may become a feature, or the model would leak the outcome.
"""

FEATURE_COLUMNS: tuple[str, ...] = (
    "party_size",
    "nex_mean",
    "nex_min",
    "nex_sum",
    "n_combatant",
    "n_specialist",
    "n_occultist",
    "party_hit_points_total",
    "party_hit_points_min",
    "party_defense_mean",
    # Threat-side summaries only ever get worse with one more threat (docs/adr/0015).
    "party_damage_per_round_min",  # expected, against the threat the party hurts least
    "threat_count",
    "challenge_value_sum",
    "challenge_value_max",
    "threat_hit_points_total",
    "threat_defense_max",  # max, not mean: a soft extra threat must not lower it
    "threat_damage_per_round",  # expected, against the agents' Defense and resistances
    "challenge_to_nex_ratio",  # challenge_value_sum / nex_sum, the rulebook p. 177 measure
    "rounds_for_threats_to_drop_party",  # party HP total / threat damage per round
    "rounds_for_party_to_drop_threats",  # Σ per threat of its HP / party damage on it
    "party_tactics",  # softmax precision λ of the agents' choices (docs/adr/0013), capped
    "gm_tactics",  # softmax precision λ of the threats' choices, capped; 0 plays at random
    "gm_mercy",  # 0 to 1: how far the GM spares the party when picking targets (docs/adr/0019)
    # Mechanics the HP and damage columns miss (model/mechanics_features, docs/adr/0014).
    "party_trail_damage_per_round_min",  # expected, of trail purchases, weakest threat
    "party_healing_per_scene",  # expected HP healing rituals and Paramédico put back
    "party_first_aid_chance",  # best chance to pass first aid against the base DC
    "reaction_damage_saved_per_round_min",  # expected, dodge and block vs the worst strike
    "party_surprised",  # 1 when the party starts surprised (rulebook p. 83)
    "threats_surprised",  # 1 when the threats start surprised
)

LABEL_COLUMNS: tuple[str, ...] = ("tpk", "any_agent_death")

# Recorded per simulated combat for analysis only; never used as features.
METADATA_COLUMNS: tuple[str, ...] = ("encounter_id", "seed", "rounds", "stalemate")

# Reference set for evaluating the model against the simulator: one row per encounter, its
# labels estimated by Monte Carlo over many simulations of that same encounter.
REFERENCE_LABEL_COLUMNS: tuple[str, ...] = ("p_tpk_mc", "p_any_death_mc")
REFERENCE_METADATA_COLUMNS: tuple[str, ...] = ("encounter_id", "seed", "simulations")

# Direction each feature pushes TPK risk, for monotonic constraints: +1 raises it, -1 lowers
# it, 0 leaves the direction to the model.
# Party size and NEX are left free: their effect only shows "all else fixed", and once the
# HP, damage and ratio features are held fixed the simulated data gives them a positive
# sign (the simulator lacks class powers, so higher NEX does not buy what it buys at a real
# table). Forcing -1 would impose the wrong sign.
TPK_RISK_DIRECTION: dict[str, int] = {
    "party_size": 0,
    "nex_mean": 0,
    "nex_min": 0,
    "nex_sum": 0,
    "n_combatant": 0,
    "n_specialist": 0,
    "n_occultist": 0,
    "party_hit_points_total": -1,
    "party_hit_points_min": -1,
    "party_defense_mean": -1,
    "party_damage_per_round_min": -1,
    "threat_count": 1,
    "challenge_value_sum": 1,
    "challenge_value_max": 1,
    "threat_hit_points_total": 1,
    "threat_defense_max": 1,
    "threat_damage_per_round": 1,
    "challenge_to_nex_ratio": 1,
    "rounds_for_threats_to_drop_party": -1,
    "rounds_for_party_to_drop_threats": 1,
    # Left to the model until the sensitivity pilot (reports/policy_sensitivity) settles a sign.
    "party_tactics": 0,
    "gm_tactics": 0,
    # Measured: sparing hurt agents and spreading attacks lowers the TPK (docs/adr/0019).
    "gm_mercy": -1,
    "party_trail_damage_per_round_min": -1,
    "party_healing_per_scene": -1,
    "party_first_aid_chance": -1,
    "reaction_damage_saved_per_round_min": -1,
    "party_surprised": 1,
    "threats_surprised": -1,
}

# "At least one agent dies" has its own directions: a bigger party gives the threats more
# targets and more chances to drop someone, so party size and the class counts are left
# to the model rather than pushed the TPK way (-1). Everything else pushes as for TPK.
ANY_DEATH_RISK_DIRECTION: dict[str, int] = {
    **TPK_RISK_DIRECTION,
    "party_size": 0,
    "n_combatant": 0,
    "n_specialist": 0,
    "n_occultist": 0,
}

RISK_DIRECTION_BY_LABEL: dict[str, dict[str, int]] = {
    "tpk": TPK_RISK_DIRECTION,
    "any_agent_death": ANY_DEATH_RISK_DIRECTION,
}
