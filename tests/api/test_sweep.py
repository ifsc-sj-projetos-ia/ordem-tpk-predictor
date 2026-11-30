"""POST /api/encounter/sweep: one batched model call, a point per x, and its problems."""

from typing import Any

import pytest

from ordem_tpk.demo.risk import PredictorStatus
from tests.api.fixtures import (
    ENCOUNTER,
    BrokenPredictor,
    CrowdPredictor,
    FixedPredictor,
    client,
)

NARROW_REGION = {"threat_count": (1.0, 2.0)}


def sweep_body(**vary: Any) -> dict[str, Any]:
    return {**ENCOUNTER, "vary": vary}


def test_threat_count_sweep_scores_every_count_in_one_call() -> None:
    model = CrowdPredictor()
    api = client(predictor=PredictorStatus(model, None), region=NARROW_REGION)
    body = api.post(
        "/api/encounter/sweep", json=sweep_body(kind="threat_count", id="zombie", max=4)
    ).json()
    assert model.batches == 1
    assert body["notices"] == []
    assert [point["x"] for point in body["points"]] == [1, 2, 3, 4]
    assert body["points"][3] == {
        "x": 4,
        "p_tpk": 0.2,
        "p_any_death": 0.4,
        "in_training_range": False,
    }
    assert [point["in_training_range"] for point in body["points"]] == [True, True, False, False]


def test_threat_count_sweep_keeps_the_other_threats() -> None:
    encounter = {**ENCOUNTER, "threats": [{"id": "zombie", "count": 2}]}
    api = client(predictor=PredictorStatus(CrowdPredictor(), None))
    vary = {"kind": "threat_count", "id": "caiman", "max": 2}
    points = api.post("/api/encounter/sweep", json={**encounter, "vary": vary}).json()["points"]
    # Two zombies stay; the caiman count runs 1..2, so 3 and 4 threats in all.
    assert [point["p_tpk"] for point in points] == [0.15, 0.2]


def test_nex_sweep_runs_over_the_training_levels() -> None:
    points = client().post("/api/encounter/sweep", json=sweep_body(kind="nex")).json()["points"]
    assert [point["x"] for point in points] == [5, 10, 15, 20, 25, 30, 35, 40, 45, 50]
    assert points[0] == {"x": 5, "p_tpk": 0.5, "p_any_death": 0.6, "in_training_range": True}


def test_sweep_without_model_has_points_without_risk() -> None:
    api = client(predictor=PredictorStatus(None, "sem modelo"))
    body = api.post("/api/encounter/sweep", json=sweep_body(kind="nex")).json()
    assert body["points"][0] == {"x": 5, "in_training_range": True}
    assert body["notices"] == [{"id": "model_unavailable", "text": "sem modelo"}]


def test_sweep_points_follow_the_detector() -> None:
    far = PredictorStatus(FixedPredictor(0.5, ood=2.0), None)
    points = client(predictor=far).post("/api/encounter/sweep", json=sweep_body(kind="nex"))
    assert {point["in_training_range"] for point in points.json()["points"]} == {False}


def test_sweep_with_a_failing_model_says_so() -> None:
    api = client(predictor=PredictorStatus(BrokenPredictor(), None))
    body = api.post("/api/encounter/sweep", json=sweep_body(kind="nex")).json()
    assert "p_tpk" not in body["points"][0]
    assert body["notices"][0]["id"] == "model_failed"
    assert "missing_go_to_left" in body["notices"][0]["text"]


@pytest.mark.parametrize(
    ("vary", "problems"),
    [
        (
            {"kind": "threat_count"},
            [("vary.id", "Campo obrigatório."), ("vary.max", "Campo obrigatório.")],
        ),
        (
            {"kind": "threat_count", "id": "dragon", "max": 13},
            [
                ("vary.id", "Ameaça 'dragon' não existe no catálogo ativo."),
                ("vary.max", "Deve ser no máximo 12."),
            ],
        ),
        (
            {"kind": "threat_count", "id": "zombie", "max": 0},
            [("vary.max", "Deve ser pelo menos 1.")],
        ),
        ({"kind": "age"}, [("vary.kind", "Deve ser um de 'threat_count' ou 'nex'.")]),
    ],
)
def test_invalid_vary_is_refused_with_problems(
    vary: dict[str, Any], problems: list[tuple[str, str]]
) -> None:
    response = client().post("/api/encounter/sweep", json={**ENCOUNTER, "vary": vary})
    assert response.status_code == 422
    found = [(problem["field"], problem["message"]) for problem in response.json()["problems"]]
    assert found == problems


def test_illegal_sweep_encounter_is_refused_with_problems() -> None:
    body = {**sweep_body(kind="nex"), "threats": [{"id": "dragon", "count": 1}]}
    response = client().post("/api/encounter/sweep", json=body)
    assert response.status_code == 422
    assert response.json()["problems"][0]["field"] == "threats[0].id"
