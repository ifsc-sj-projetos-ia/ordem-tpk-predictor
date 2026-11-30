"""Every endpoint of docs/api.md over the tiny context: shapes, problems and fallbacks."""

from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from ordem_tpk.api.answers import model_trajectory, model_tree_paths
from ordem_tpk.demo.risk import PredictorStatus
from ordem_tpk.sheets.presets import parse_party_presets
from tests.api.fixtures import (
    AGENT,
    DEMO,
    ENCOUNTER,
    BrokenPredictor,
    FixedPredictor,
    StagelessPredictor,
    api_context,
    client,
)
from tests.project_trails import CATALOG as PROJECT
from tests.sheets.preset_docs import SHEET_DOC, party_doc


def test_catalog_lists_the_form_options() -> None:
    body = client().get("/api/catalog").json()
    assert body["source"] == "generic"
    assert body["nex_levels"][-1] == 50
    combatant = next(item for item in body["classes"] if item["id"] == "combatant")
    assert combatant["label"] == "Combatente"
    assert "sword" in combatant["weapons"]
    assert "unarmed" not in [weapon["id"] for weapon in body["weapons"]]
    sword = next(item for item in body["weapons"] if item["id"] == "sword")
    assert sword == {
        "id": "sword",
        "label": "Espada",
        "damage": "1d8",
        "critical": "19/x2",
        "kind": "melee",
    }
    assert body["protections"] == [{"id": "light", "label": "Proteção leve", "defense": 5}]
    assert body["threats"][0] == {
        "id": "zombie",
        "label": "Zumbi",
        "challenge_value": 20,
        "category": "creature",
        "element": "blood",
    }
    assert body["limits"] == {
        "max_threats": 12,
        "party_size": [1, 4],
        "trail_from_nex": 10,
        "curse_from_nex": 1000,
    }
    assert combatant["trails"] == combatant["powers"] == body["modifications"] == []
    assert body["balance"] == {"easy": 0.5, "balanced": 1.0, "hard": 1.5}


def test_catalog_lists_trails_powers_and_modifications() -> None:
    catalog = replace(
        DEMO.catalog,
        trails=PROJECT.trails,
        class_powers=PROJECT.class_powers,
        weapon_modifications=PROJECT.weapon_modifications,
        protection_modifications=PROJECT.protection_modifications,
        accessory_curses=PROJECT.accessory_curses,
        curse_rules=PROJECT.curse_rules,
    )
    body = client(demo=replace(DEMO, catalog=catalog)).get("/api/catalog").json()
    combatant = next(item for item in body["classes"] if item["id"] == "combatant")
    assert {"id": "annihilator", "label": "Aniquilador"} in combatant["trails"]
    assert {"id": "heavy_blow", "label": "Golpe Pesado"} in combatant["powers"]
    by_id = {item["id"]: item for item in body["modifications"]}
    assert by_id["accurate"] == {
        "id": "accurate",
        "label": "Certeira",
        "item": "weapon",
        "applies_to": ["firing", "melee"],
    }
    assert by_id["kinetic"]["item"] == "protection"
    assert by_id["kinetic"]["element"] == "energy"
    assert by_id["vitality"] == {
        "id": "vitality",
        "label": "Vitalidade",
        "item": "accessory",
        "element": "blood",
    }
    assert body["limits"]["curse_from_nex"] == 30


@pytest.mark.parametrize(("class_name", "nex"), [("combatant", 5), ("occultist", 40)])
def test_suggested_sheet_is_legal(class_name: str, nex: int) -> None:
    api = client()
    sheet = api.post("/api/agents/suggest", json={"class": class_name, "nex": nex}).json()
    assert sheet["class"] == class_name
    assert sheet["nex"] == nex
    encounter = {"party": [sheet], "threats": [{"id": "zombie", "count": 1}]}
    assert api.post("/api/encounter/predict", json=encounter).json()["problems"] == []


def test_suggested_occultist_focuses_the_configured_attribute() -> None:
    api = client()
    sheet = api.post("/api/agents/suggest", json={"class": "occultist", "nex": 5}).json()
    assert sheet["attributes"]["presence"] == 3


def test_suggestion_for_an_unknown_class_and_nex_is_a_problem() -> None:
    response = client().post("/api/agents/suggest", json={"class": "pilot", "nex": 7})
    assert response.status_code == 422
    assert [problem["field"] for problem in response.json()["problems"]] == ["class", "nex"]


def test_prediction_has_book_model_and_notices() -> None:
    body = client().post("/api/encounter/predict", json=ENCOUNTER).json()
    assert body["valid"] is True
    assert body["book"] == {
        "vd_sum": 20.0,
        "nex_sum": 5.0,
        "ratio": 4.0,
        "band": "very_hard",
        "label": "Muito difícil",
    }
    model = body["model"]
    assert model["available"] is True
    assert model["p_tpk"] == {"value": 0.5}
    assert model["verdict"] == {"id": "deadly", "label": "Mortal"}
    assert model["factors"][0] == {
        "text": "A ameaça mais forte tem VD 20: aumenta muito o perigo",
        "direction": "up",
    }
    assert model["factors"][1]["direction"] == "down"
    assert len(model["factors"]) == 2
    assert model["contributions"] == [
        {"feature": "challenge_value_max", "label": "Maior VD", "shap": 1.2, "value": 20.0},
        {"feature": "party_size", "label": "Tamanho do grupo", "shap": -0.3, "value": 1.0},
        {"feature": "nex_min", "label": "NEX mínimo", "shap": 0.1, "value": 5.0},
    ]
    assert (model["base_log_odds"], model["raw_p_tpk"]) == (-1.0, 0.4)
    assert body["in_training_range"] is True


def test_book_disagreement_is_a_notice() -> None:
    encounter = {**ENCOUNTER, "party": [AGENT, {**AGENT, "name": "Beto"}] * 2}
    body = client().post("/api/encounter/predict", json=encounter).json()
    assert body["book"]["band"] == "balanced"
    assert [notice["id"] for notice in body["notices"]] == ["book_disagrees"]


def test_outside_training_is_flagged_with_reasons() -> None:
    encounter = {**ENCOUNTER, "threats": [{"id": "zombie", "count": 2}]}
    body = client(region={"threat_count": (1.0, 1.0)}).post(
        "/api/encounter/predict", json=encounter
    )
    prediction = body.json()
    assert prediction["in_training_range"] is False
    outside = next(notice for notice in prediction["notices"] if notice["id"] == "outside_training")
    assert "Número de ameaças: 2 (no treino: de 1 a 1)" in outside["text"]


def test_mixed_nex_party_is_outside_training() -> None:
    veteran = {**AGENT, "name": "Beto", "nex": 50, "attributes": {**AGENT["attributes"]}}
    veteran["attributes"].update(strength=4, vigor=3)
    body = client().post("/api/encounter/predict", json={**ENCOUNTER, "party": [AGENT, veteran]})
    assert body.json()["in_training_range"] is False


def test_detector_decides_the_training_range_and_reports_its_score() -> None:
    # The bounds alone would flag two zombies; the detector overrides them.
    narrow = {"threat_count": (1.0, 1.0)}
    encounter = {**ENCOUNTER, "threats": [{"id": "zombie", "count": 2}]}
    near = PredictorStatus(FixedPredictor(0.5, ood=0.4), None)
    inside = client(predictor=near, region=narrow).post("/api/encounter/predict", json=encounter)
    assert inside.json()["in_training_range"] is True
    assert inside.json()["model"]["ood_score"] == 0.4
    far = PredictorStatus(FixedPredictor(0.5, ood=1.7), None)
    body = client(predictor=far).post("/api/encounter/predict", json=ENCOUNTER).json()
    assert body["in_training_range"] is False
    assert body["model"]["ood_score"] == 1.7
    outside = next(notice for notice in body["notices"] if notice["id"] == "outside_training")
    assert outside["text"].startswith("Este encontro fica longe dos combates simulados")


def test_prediction_carries_the_tree_by_tree_trajectory() -> None:
    body = client().post("/api/encounter/predict", json=ENCOUNTER).json()
    assert body["model"]["trajectory"] == [{"trees": 1, "p_tpk": 0.5}, {"trees": 40, "p_tpk": 0.5}]


def test_failing_trajectory_leaves_the_prediction_whole() -> None:
    status = PredictorStatus(StagelessPredictor(0.3), None)
    body = client(predictor=status).post("/api/encounter/predict", json=ENCOUNTER).json()
    assert body["model"]["p_tpk"] == {"value": 0.3}
    assert "trajectory" not in body["model"]
    assert "tree_paths" not in body["model"]


def test_no_model_has_no_trajectory() -> None:
    context = api_context(predictor=PredictorStatus(None, "Modelo não encontrado."))
    assert model_trajectory(context, {}) is None
    assert model_tree_paths(context, {}) is None


def test_prediction_carries_the_labelled_tree_paths() -> None:
    body = client().post("/api/encounter/predict", json=ENCOUNTER).json()
    step = {"feature": "challenge_value_max", "label": "Maior VD", "threshold": 2.5}
    path = {"tree": 1, "steps": [{**step, "went_left": True}], "leaf_value": 0.1}
    assert body["model"]["tree_paths"] == [path]


def test_without_a_detector_there_is_no_ood_score() -> None:
    body = client().post("/api/encounter/predict", json=ENCOUNTER).json()
    assert "ood_score" not in body["model"]


def test_approximated_threats_get_their_own_notice() -> None:
    threats = [{"id": "zombie", "count": 2}, {"id": "caiman", "count": 1}]
    api = client(approximated_threats=frozenset({"zombie"}))
    body = api.post("/api/encounter/predict", json={**ENCOUNTER, "threats": threats}).json()
    notice = next(notice for notice in body["notices"] if notice["id"] == "simulator_approximates")
    assert notice["text"] == "Simulação e modelo aproximam as habilidades especiais de Zumbi."


def test_missing_model_leaves_only_a_notice() -> None:
    status = PredictorStatus(None, "Modelo não encontrado.")
    body = client(predictor=status).post("/api/encounter/predict", json=ENCOUNTER).json()
    assert body["model"] == {"available": False}
    assert body["notices"][0] == {"id": "model_unavailable", "text": "Modelo não encontrado."}


def test_failing_model_becomes_a_notice_not_a_500() -> None:
    status = PredictorStatus(BrokenPredictor(), None)
    response = client(predictor=status).post("/api/encounter/predict", json=ENCOUNTER)
    assert response.status_code == 200
    assert response.json()["model"] == {"available": False}
    assert response.json()["notices"][0]["id"] == "model_failed"


@pytest.mark.parametrize(
    ("change", "field"),
    [
        ({"party": [{**AGENT, "nex": 7}]}, "party[0].nex"),
        ({"party": [{**AGENT, "grades": {"melee": 7}}]}, "party[0].grades.melee"),
        ({"party": [{**AGENT, "weapon": "lasergun"}]}, "party[0].weapon"),
        ({"party": [{**AGENT, "name": f"A{n}"} for n in range(5)]}, "party"),
        ({"threats": [{"id": "ghost", "count": 1}]}, "threats[0].id"),
        ({"threats": [{"id": "zombie", "count": 13}]}, "threats"),
    ],
)
def test_rules_problems_carry_their_field(change: dict[str, Any], field: str) -> None:
    body = client().post("/api/encounter/predict", json={**ENCOUNTER, **change}).json()
    assert body["valid"] is False
    assert field in [problem["field"] for problem in body["problems"]]
    assert "model" not in body


@pytest.mark.parametrize(
    ("payload", "field", "message"),
    [
        ({"threats": []}, "party", "Campo obrigatório."),
        ({**ENCOUNTER, "threats": []}, "threats", "Precisa de pelo menos 1 item(ns)."),
        ({**ENCOUNTER, "party": [{**AGENT, "nex": "dez"}]}, "party[0].nex", "Deve ser um número"),
        (
            {**ENCOUNTER, "party": [{**AGENT, "classe": "x"}]},
            "party[0].classe",
            "Campo desconhecido.",
        ),
        (
            {**ENCOUNTER, "threats": [{"id": "zombie", "count": 0}]},
            "threats[0].count",
            "pelo menos 1",
        ),
    ],
)
def test_shape_problems_are_portuguese_with_paths(
    payload: dict[str, Any], field: str, message: str
) -> None:
    response = client().post("/api/encounter/predict", json=payload)
    assert response.status_code == 422
    problems = {problem["field"]: problem["message"] for problem in response.json()["problems"]}
    assert message in problems[field]


def test_malformed_json_is_a_problem_too() -> None:
    response = client().post(
        "/api/encounter/simulate", content="{", headers={"content-type": "application/json"}
    )
    assert response.status_code == 422
    assert response.json()["problems"][0]["message"] == (
        "O corpo da requisição não é um JSON válido."
    )


def test_overrides_reach_the_simulation() -> None:
    sturdy = {**AGENT, "overrides": {"max_hit_points": {"value": 400, "note": "Teste"}}}
    api = client()
    plain = api.post("/api/encounter/simulate", json={**ENCOUNTER, "n": 50}).json()
    tough = api.post(
        "/api/encounter/simulate",
        json={"party": [sturdy], **{"threats": ENCOUNTER["threats"], "n": 50}},
    ).json()
    assert tough["p_tpk"]["value"] < plain["p_tpk"]["value"]


def test_surprise_reaches_the_simulation() -> None:
    api = client()
    plain = api.post("/api/encounter/simulate", json={**ENCOUNTER, "n": 200}).json()
    ambushed = {**ENCOUNTER, "n": 200, "surprise": "party"}
    surprised = api.post("/api/encounter/simulate", json=ambushed).json()
    assert surprised["p_any_death"]["value"] > plain["p_any_death"]["value"]


def test_predict_and_sweep_accept_surprise_and_refuse_an_unknown_side() -> None:
    api = client()
    body = {**ENCOUNTER, "surprise": "threats"}
    assert api.post("/api/encounter/predict", json=body).json()["valid"] is True
    sweep = api.post("/api/encounter/sweep", json={**body, "vary": {"kind": "nex"}})
    assert sweep.status_code == 200
    wrong = api.post("/api/encounter/predict", json={**ENCOUNTER, "surprise": "both"})
    assert wrong.status_code == 422


def test_tactics_reach_the_simulation_and_stay_in_the_sampled_range() -> None:
    api = client()
    sharp_gm = {**ENCOUNTER, "n": 300, "party_tactics": 1, "gm_tactics": 20}
    sharp_party = {**ENCOUNTER, "n": 300, "party_tactics": 20, "gm_tactics": 1}
    worse = api.post("/api/encounter/simulate", json=sharp_gm).json()["p_any_death"]["value"]
    better = api.post("/api/encounter/simulate", json=sharp_party).json()["p_any_death"]["value"]
    assert worse > better
    levels = {**ENCOUNTER, "party_tactics": 1, "gm_tactics": 20}
    assert api.post("/api/encounter/predict", json=levels).json()["valid"] is True
    wrong = api.post("/api/encounter/predict", json={**ENCOUNTER, "party_tactics": 0.5})
    assert wrong.status_code == 422


def test_gm_style_takes_random_and_optimal_and_mercy_reaches_the_simulation() -> None:
    api = client()
    for gm_tactics in (0, 50):
        body = {**ENCOUNTER, "gm_tactics": gm_tactics, "gm_mercy": 0}
        assert api.post("/api/encounter/predict", json=body).json()["valid"] is True
    party = [ENCOUNTER["party"][0], {**ENCOUNTER["party"][0], "name": "Outro"}]
    ruthless = {**ENCOUNTER, "party": party, "n": 300, "gm_tactics": 50, "gm_mercy": 0}
    merciful = {**ruthless, "gm_mercy": 1}
    worse = api.post("/api/encounter/simulate", json=ruthless).json()["p_any_death"]["value"]
    better = api.post("/api/encounter/simulate", json=merciful).json()["p_any_death"]["value"]
    assert worse != better
    for wrong in ({"gm_mercy": 1.5}, {"gm_tactics": -1}, {"gm_tactics": 51}):
        assert api.post("/api/encounter/predict", json={**ENCOUNTER, **wrong}).status_code == 422


def test_simulation_has_intervals_rounds_and_model_gap() -> None:
    body = client().post("/api/encounter/simulate", json={**ENCOUNTER, "n": 200, "seed": 3}).json()
    assert body["n"] == 200
    assert body["elapsed_ms"] >= 0
    tpk = body["p_tpk"]
    assert tpk["low"] <= tpk["value"] <= tpk["high"]
    assert body["rounds"]["p10"] <= body["rounds"]["median"] <= body["rounds"]["p90"]
    # A lone NEX 5 agent against a zombie: the 50% model is far from the simulation.
    assert body["model_disagrees"] is (abs(tpk["value"] - 0.5) > 0.10)


def test_simulation_histograms_count_every_combat() -> None:
    body = client().post("/api/encounter/simulate", json={**ENCOUNTER, "n": 200, "seed": 3}).json()
    rounds = [bar["rounds"] for bar in body["rounds_histogram"]]
    assert rounds == sorted(rounds)
    assert sum(bar["count"] for bar in body["rounds_histogram"]) == 200
    downed = {bar["downed"]: bar["count"] for bar in body["downed_histogram"]}
    assert sum(downed.values()) == 200
    # A lone agent is down after exactly the TPKs.
    assert downed.get(1, 0) == round(body["p_tpk"]["value"] * 200)


def test_simulation_says_who_falls_and_what_hurts() -> None:
    second = {**AGENT, "name": "Agente 2"}
    threats = [{"id": "zombie", "count": 2}, {"id": "caiman", "count": 1}]
    body = (
        client()
        .post("/api/encounter/simulate", json={"party": [AGENT, second], "threats": threats})
        .json()
    )
    assert [(a["index"], a["name"]) for a in body["agents"]] == [
        (0, AGENT["name"]),
        (1, "Agente 2"),
    ]
    assert all(0 <= a["p_dead"] <= a["p_down"] <= 1 for a in body["agents"])
    assert {t["id"] for t in body["threats"]} == {"zombie", "caiman"}
    assert sum(t["damage_share"] for t in body["threats"]) == pytest.approx(1)


def test_same_seed_gives_the_same_simulation() -> None:
    api = client()
    first = api.post("/api/encounter/simulate", json={**ENCOUNTER, "n": 30, "seed": 1}).json()
    again = api.post("/api/encounter/simulate", json={**ENCOUNTER, "n": 30, "seed": 1}).json()
    assert first["p_tpk"] == again["p_tpk"]


def test_single_combat_is_its_own_spread() -> None:
    body = client().post("/api/encounter/simulate", json={**ENCOUNTER, "n": 1}).json()
    rounds = body["rounds"]
    assert rounds["p10"] == rounds["median"] == rounds["p90"]


def test_simulation_without_model_never_disagrees() -> None:
    api = client(predictor=PredictorStatus(None, "sem modelo"))
    assert api.post("/api/encounter/simulate", json=ENCOUNTER).json()["model_disagrees"] is False


def test_simulation_close_to_the_model_agrees() -> None:
    api = client()
    simulated = api.post("/api/encounter/simulate", json=ENCOUNTER).json()["p_tpk"]["value"]
    close = client(predictor=PredictorStatus(FixedPredictor(simulated), None))
    assert close.post("/api/encounter/simulate", json=ENCOUNTER).json()["model_disagrees"] is False


def test_illegal_simulation_is_refused_with_problems() -> None:
    response = client().post(
        "/api/encounter/simulate", json={**ENCOUNTER, "party": [{**AGENT, "nex": 7}]}
    )
    assert response.status_code == 422
    assert response.json()["valid"] is False


def test_presets_use_the_active_catalog_version() -> None:
    body = client().get("/api/presets").json()
    (party,) = body["parties"]
    assert (party["id"], party["nex"]) == ("solo", 5)
    assert party["party"][0]["grades"] == {"melee": 5}
    assert body["scenarios"] == [
        {"id": "pack", "label": "Matilha", "threats": [{"id": "zombie", "count": 2}]}
    ]


def test_threat_portrait_comes_from_the_art_folder(tmp_path: Path) -> None:
    (tmp_path / "threats").mkdir()
    (tmp_path / "threats/zombie.webp").write_bytes(b"RIFF")
    threats = client(art_dir=tmp_path).get("/api/catalog").json()["threats"]
    portraits = {threat["id"]: threat.get("portrait") for threat in threats}
    assert portraits["zombie"] == "/art/threats/zombie.webp"
    # A threat without a file gets no key at all, never null.
    assert len([threat for threat in threats if "portrait" in threat]) == 1


def test_iconic_preset_sends_flag_and_portraits() -> None:
    doc = party_doc("iconic", [SHEET_DOC | {"portrait": "/art/agents/ana.webp"}])
    parties = parse_party_presets({"parties": [doc | {"iconic": True}, party_doc()]})
    iconic, generic = client(parties=parties).get("/api/presets").json()["parties"]
    assert iconic["iconic"] is True
    assert iconic["party"][0]["portrait"] == "/art/agents/ana.webp"
    assert "iconic" not in generic
    assert "portrait" not in generic["party"][0]


def test_preset_trail_is_sent_and_an_unknown_one_refused() -> None:
    doc = party_doc("trail", [SHEET_DOC | {"nex": 10, "trail": "annihilator"}])
    parties = parse_party_presets({"parties": [doc]})
    (party,) = client(parties=parties).get("/api/presets").json()["parties"]
    assert party["party"][0]["trail"] == "annihilator"
    body = ENCOUNTER | {"party": [AGENT | {"trail": "annihilator"}]}
    problems = client().post("/api/encounter/predict", json=body).json()["problems"]
    assert [problem["field"] for problem in problems] == ["party[0].trail"]


def test_sheet_modifications_and_powers_reach_the_rules() -> None:
    doc = party_doc("gear", [SHEET_DOC | {"powers": ["Sorte"], "modifications": ["accurate"]}])
    (party,) = (
        client(parties=parse_party_presets({"parties": [doc]}))
        .get("/api/presets")
        .json()["parties"]
    )
    assert (party["party"][0]["powers"], party["party"][0]["modifications"]) == (
        ["Sorte"],
        ["accurate"],
    )
    body = ENCOUNTER | {"party": [AGENT | {"modifications": ["laser"], "powers": ["Sorte"]}]}
    problems = client().post("/api/encounter/predict", json=body).json()["problems"]
    assert [problem["field"] for problem in problems] == ["party[0].modifications"]


def test_preset_sheet_with_portrait_is_accepted_back() -> None:
    body = ENCOUNTER | {"party": [AGENT | {"portrait": "/art/agents/ana.webp"}]}
    assert client().post("/api/encounter/predict", json=body).json()["valid"] is True
