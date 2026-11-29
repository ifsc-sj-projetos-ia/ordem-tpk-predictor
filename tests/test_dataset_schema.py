from ordem_tpk.dataset.schema import (
    FEATURE_COLUMNS,
    LABEL_COLUMNS,
    METADATA_COLUMNS,
    REFERENCE_LABEL_COLUMNS,
    REFERENCE_METADATA_COLUMNS,
    TPK_RISK_DIRECTION,
)


def test_every_feature_has_a_risk_direction() -> None:
    assert set(TPK_RISK_DIRECTION) == set(FEATURE_COLUMNS)


def test_column_groups_never_overlap() -> None:
    groups = [set(FEATURE_COLUMNS), set(LABEL_COLUMNS), set(METADATA_COLUMNS)]
    assert sum(len(group) for group in groups) == len(set().union(*groups))


def test_risk_directions_are_signs() -> None:
    assert set(TPK_RISK_DIRECTION.values()) <= {-1, 0, 1}


def test_reference_columns_never_overlap_features() -> None:
    reference = set(REFERENCE_LABEL_COLUMNS) | set(REFERENCE_METADATA_COLUMNS)
    assert reference.isdisjoint(FEATURE_COLUMNS)
    assert len(reference) == len(REFERENCE_LABEL_COLUMNS) + len(REFERENCE_METADATA_COLUMNS)
