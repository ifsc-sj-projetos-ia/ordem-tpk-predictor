"""Synthetic encounters with a known risk function, standing in for the simulated dataset.

Labels come from a logistic function of the rulebook ratio and party size, so a test can
check that a model recovers a pattern it was planted with. They nest like the real ones:
every TPK row is also an ``any_agent_death`` row.
"""

import numpy as np
import pandas as pd

from ordem_tpk.dataset.schema import FEATURE_COLUMNS


def true_tpk_logit(frame: pd.DataFrame) -> pd.Series:
    """Log-odds of TPK planted in the synthetic labels.

    >>> even_fight = pd.DataFrame({"challenge_to_nex_ratio": [1.0], "party_size": [4]})
    >>> float(true_tpk_logit(even_fight).iloc[0])
    -1.0
    """
    return 4.0 * (frame["challenge_to_nex_ratio"] - 1.0) - 0.5 * (frame["party_size"] - 2)


DEATH_LOGIT_OFFSET = 1.5  # a death without a TPK, drawn on top of the TPK draw


def planted_probability(frame: pd.DataFrame, offset: float) -> pd.Series:
    """Logistic of the planted log-odds shifted by ``offset``.

    >>> duo = pd.DataFrame({"challenge_to_nex_ratio": [1.0], "party_size": [2]})
    >>> float(planted_probability(duo, 0.0).iloc[0])
    0.5
    """
    probability: pd.Series = 1.0 / (1.0 + np.exp(-(true_tpk_logit(frame) + offset)))
    return probability


def synthetic_encounter_features(n_encounters: int, seed: int) -> pd.DataFrame:
    """One row of features per encounter, all positive, with the ratio derived like the real one.

    >>> len(synthetic_encounter_features(5, seed=0))
    5
    """
    rng = np.random.default_rng(seed)
    frame = pd.DataFrame(rng.uniform(1.0, 10.0, size=(n_encounters, len(FEATURE_COLUMNS))))
    frame.columns = list(FEATURE_COLUMNS)
    frame["party_size"] = rng.integers(2, 6, size=n_encounters)
    frame["nex_sum"] = frame["nex_mean"] * frame["party_size"]
    frame["challenge_value_sum"] = frame["nex_sum"] * rng.uniform(0.3, 1.8, size=n_encounters)
    frame["challenge_to_nex_ratio"] = frame["challenge_value_sum"] / frame["nex_sum"]
    return frame


def synthetic_dataset(n_encounters: int, combats_per_encounter: int, seed: int) -> pd.DataFrame:
    """Simulated-combat rows: features, labels and the encounter id that groups them.

    >>> synthetic_dataset(10, 3, seed=0).shape[0]
    30
    """
    rng = np.random.default_rng(seed + 1)
    encounters = synthetic_encounter_features(n_encounters, seed)
    encounters["encounter_id"] = np.arange(n_encounters)
    rows = encounters.loc[encounters.index.repeat(combats_per_encounter)].reset_index(drop=True)
    tpk = rng.random(len(rows)) < planted_probability(rows, 0.0)
    other_death = rng.random(len(rows)) < planted_probability(rows, DEATH_LOGIT_OFFSET)
    rows["tpk"] = tpk.astype(int)
    rows["any_agent_death"] = (tpk | other_death).astype(int)  # a TPK is also a death
    return rows


# Exact probabilities read as a reference simulated so often that its own noise vanishes.
EXACT_SIMULATIONS = 10**6


def synthetic_reference(n_encounters: int, seed: int) -> pd.DataFrame:
    """Per-encounter features with the exact planted probabilities as the Monte Carlo columns.

    >>> sorted(synthetic_reference(3, seed=0).columns)[-3:]
    ['p_any_death_mc', 'p_tpk_mc', 'simulations']
    """
    reference = synthetic_encounter_features(n_encounters, seed)
    p_tpk = planted_probability(reference, 0.0)
    p_other_death = planted_probability(reference, DEATH_LOGIT_OFFSET)
    reference["p_tpk_mc"] = p_tpk
    reference["p_any_death_mc"] = p_tpk + (1.0 - p_tpk) * p_other_death
    reference["simulations"] = EXACT_SIMULATIONS
    return reference
