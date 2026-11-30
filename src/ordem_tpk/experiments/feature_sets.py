"""Feature groups compared in the ablation, and how a group is switched off.

A dropped feature is replaced by a constant instead of removed: a tree never splits on a
constant and a scaled logistic gives it weight zero, so every model, the monotonic
constraints and the column contract stay exactly as in the reported run. Mask only after
splitting: the splits group rows by their feature vector, and masking merges vectors.
"""

from collections.abc import Collection, Mapping

import pandas as pd

from ordem_tpk.dataset.schema import FEATURE_COLUMNS

RULEBOOK_RATIO: tuple[str, ...] = ("challenge_to_nex_ratio",)
HIT_POINTS_AND_DEFENSE: tuple[str, ...] = (
    "party_hit_points_total",
    "party_hit_points_min",
    "party_defense_mean",
    "threat_hit_points_total",
    "threat_defense_max",
)
EXPECTED_DAMAGE: tuple[str, ...] = ("party_damage_per_round_min", "threat_damage_per_round")
ROUNDS_TO_DROP: tuple[str, ...] = (
    "rounds_for_threats_to_drop_party",
    "rounds_for_party_to_drop_threats",
)
# The mechanics features (docs/adr/0014); the first two read both sides of the fight.
CROSS_SIDE_MECHANICS: tuple[str, ...] = (
    "party_trail_damage_per_round_min",
    "reaction_damage_saved_per_round_min",
)
MECHANICS: tuple[str, ...] = (
    *CROSS_SIDE_MECHANICS,
    "party_healing_per_scene",
    "party_first_aid_chance",
    "party_surprised",
    "threats_surprised",
)
# Engineered features: everything computed from two sides of the fight at once.
ENGINEERED: tuple[str, ...] = (
    *RULEBOOK_RATIO,
    *EXPECTED_DAMAGE,
    *ROUNDS_TO_DROP,
    *CROSS_SIDE_MECHANICS,
)

# docs/requisitos.md RF17 asks for the ladder ratio -> + HP and Defense -> + expected
# damage -> all; the next two isolate the engineered features, the last the mechanics ones.
ABLATION_FEATURE_SETS: Mapping[str, tuple[str, ...]] = {
    "only_rulebook_ratio": RULEBOOK_RATIO,
    "ratio_hit_points_defense": (*RULEBOOK_RATIO, *HIT_POINTS_AND_DEFENSE),
    "ratio_hit_points_defense_damage": (
        *RULEBOOK_RATIO,
        *HIT_POINTS_AND_DEFENSE,
        *EXPECTED_DAMAGE,
    ),
    "only_raw_party_threat_stats": tuple(c for c in FEATURE_COLUMNS if c not in ENGINEERED),
    "without_rounds_to_drop": tuple(c for c in FEATURE_COLUMNS if c not in ROUNDS_TO_DROP),
    "without_mechanics": tuple(c for c in FEATURE_COLUMNS if c not in MECHANICS),
    "all_features": FEATURE_COLUMNS,
}

NEUTRAL_VALUE = 0.0


def mask_features(frame: pd.DataFrame, kept: Collection[str]) -> pd.DataFrame:
    """A copy of ``frame`` with every feature column outside ``kept`` set to a constant.

    >>> frame = pd.DataFrame({column: [1.0, 2.0] for column in FEATURE_COLUMNS})
    >>> masked = mask_features(frame, RULEBOOK_RATIO)
    >>> masked["challenge_to_nex_ratio"].tolist(), masked["party_size"].tolist()
    ([1.0, 2.0], [0.0, 0.0])
    """
    unknown = sorted(set(kept) - set(FEATURE_COLUMNS))
    if unknown:
        raise ValueError(f"unknown feature columns {unknown}; expected names from FEATURE_COLUMNS")
    dropped = [column for column in FEATURE_COLUMNS if column not in kept]
    return frame.assign(**dict.fromkeys(dropped, NEUTRAL_VALUE))
