import pytest

from ordem_tpk.model.trajectory import stage_marks


def test_stage_marks_span_first_to_last_tree() -> None:
    assert stage_marks(300, 4) == [1, 101, 200, 300]


def test_stage_marks_never_exceed_the_tree_count() -> None:
    assert stage_marks(3, 32) == [1, 2, 3]
    assert stage_marks(1, 32) == [1]


@pytest.mark.parametrize(("trees", "points"), [(0, 32), (10, 1)])
def test_stage_marks_reject_degenerate_requests(trees: int, points: int) -> None:
    with pytest.raises(ValueError, match="expected trees >= 1"):
        stage_marks(trees, points)
