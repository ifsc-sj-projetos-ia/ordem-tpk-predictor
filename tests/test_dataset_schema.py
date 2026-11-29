from ordem_tpk.dataset.schema import (
    ANY_DEATH_RISK_DIRECTION,
    FEATURE_COLUMNS,
    LABEL_COLUMNS,
    METADATA_COLUMNS,
    REFERENCE_LABEL_COLUMNS,
    REFERENCE_METADATA_COLUMNS,
    RISK_DIRECTION_BY_LABEL,
    TPK_RISK_DIRECTION,
)


def test_every_label_has_a_direction_for_every_feature() -> None:
    assert set(RISK_DIRECTION_BY_LABEL) == set(LABEL_COLUMNS)
    for directions in RISK_DIRECTION_BY_LABEL.values():
        assert set(directions) == set(FEATURE_COLUMNS)


def test_column_groups_never_overlap() -> None:
    groups = [set(FEATURE_COLUMNS), set(LABEL_COLUMNS), set(METADATA_COLUMNS)]
    assert sum(len(group) for group in groups) == len(set().union(*groups))


def test_risk_directions_are_signs() -> None:
    for directions in RISK_DIRECTION_BY_LABEL.values():
        assert set(directions.values()) <= {-1, 0, 1}


def test_death_directions_leave_party_size_and_class_counts_free() -> None:
    differing = {f for f in FEATURE_COLUMNS if ANY_DEATH_RISK_DIRECTION[f] != TPK_RISK_DIRECTION[f]}
    assert differing <= {"party_size"}
    free = ("party_size", "n_combatant", "n_specialist", "n_occultist")
    assert all(ANY_DEATH_RISK_DIRECTION[feature] == 0 for feature in free)


def test_reference_columns_never_overlap_features() -> None:
    reference = set(REFERENCE_LABEL_COLUMNS) | set(REFERENCE_METADATA_COLUMNS)
    assert reference.isdisjoint(FEATURE_COLUMNS)
    assert len(reference) == len(REFERENCE_LABEL_COLUMNS) + len(REFERENCE_METADATA_COLUMNS)
