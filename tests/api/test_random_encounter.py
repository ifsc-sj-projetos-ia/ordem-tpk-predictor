"""POST /api/encounter/random: legal sampler draws in the contract's shapes."""

from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from ordem_tpk.api import schemas
from ordem_tpk.api.sheets import to_sheet
from ordem_tpk.sheets.legality import sheet_field_problems
from tests.api.fixtures import AGENT, DEMO, client
from tests.tiny_catalog import ZOMBIE

# A threat no party in the tiny settings can afford: its portrait alone cannot fill a draw.
TITAN = replace(ZOMBIE, threat_id="titan", challenge_value=100_000)
DEMO_WITH_TITAN = replace(
    DEMO, catalog=replace(DEMO.catalog, threats={**DEMO.catalog.threats, "titan": TITAN})
)


def art_with(tmp_path: Path, *threat_ids: str) -> Path:
    (tmp_path / "threats").mkdir()
    for threat_id in threat_ids:
        (tmp_path / f"threats/{threat_id}.webp").write_bytes(b"RIFF")
    return tmp_path


def sheet_problems_of(agent: dict[str, Any]) -> list[tuple[str, str]]:
    rules = DEMO.settings.character_rules
    sheet, grade_problems = to_sheet(schemas.AgentSheet.model_validate(agent), rules, "")
    assert grade_problems == []
    return sheet_field_problems(DEMO.catalog, DEMO.settings, sheet)


@pytest.mark.parametrize("seed", range(30))
def test_every_draw_is_legal_and_inside_the_sampler_limits(seed: int) -> None:
    body = client().post("/api/encounter/random", json={"seed": seed}).json()
    assert [sheet_problems_of(agent) for agent in body["party"]] == [[]] * len(body["party"])
    assert body["party"][0]["name"] == "Agente 1"
    assert {pick["id"] for pick in body["threats"]} <= set(DEMO.catalog.sampleable_threats)
    assert 1 <= sum(pick["count"] for pick in body["threats"]) <= DEMO.settings.max_threats
    assert body["surprise"] in {"none", "party", "threats"}


def test_the_draw_echoes_the_play_level() -> None:
    api = client()
    assert api.post("/api/encounter/random", json={"seed": 1}).json()["gm_tactics"] == 5.0
    body = api.post("/api/encounter/random", json={"seed": 1, "party_tactics": 2}).json()
    assert (body["party_tactics"], body["gm_tactics"]) == (2.0, 5.0)


def test_a_seed_fixes_the_draw_and_no_body_draws_anew() -> None:
    api = client()
    first, again = (api.post("/api/encounter/random", json={"seed": 3}).json() for _ in "ab")
    assert first == again
    assert api.post("/api/encounter/random").status_code == 200


def test_keep_party_returns_the_party_and_new_threats() -> None:
    party = [AGENT | {"portrait": "/art/agents/ana.webp"}]
    body = client().post(
        "/api/encounter/random", json={"seed": 1, "keep_party": True, "party": party}
    )
    assert body.json()["party"] == party
    # A NEX 5 solo agent's budget can fall under the cheapest threat; it is raised to it.
    assert body.json()["threats"]


def test_keep_party_without_a_party_is_a_problem() -> None:
    response = client().post("/api/encounter/random", json={"keep_party": True})
    assert response.status_code == 422
    assert response.json()["problems"][0]["field"] == "party"


@pytest.mark.parametrize("seed", range(5))
def test_threats_with_portraits_are_preferred(tmp_path: Path, seed: int) -> None:
    api = client(art_dir=art_with(tmp_path, "zombie"))
    body = api.post("/api/encounter/random", json={"seed": seed}).json()
    assert {pick["id"] for pick in body["threats"]} == {"zombie"}


def test_portraits_of_unsampled_threats_change_nothing(tmp_path: Path) -> None:
    pictured = client(art_dir=art_with(tmp_path, "ghost"))
    plain = client()
    request = {"json": {"seed": 2}}
    assert (
        pictured.post("/api/encounter/random", **request).json()
        == plain.post("/api/encounter/random", **request).json()
    )


def test_unaffordable_portrait_threats_fall_back_to_the_whole_catalog(tmp_path: Path) -> None:
    api = client(demo=DEMO_WITH_TITAN, art_dir=art_with(tmp_path, "titan"))
    drawn = api.post("/api/encounter/random", json={"seed": 4}).json()
    kept = api.post(
        "/api/encounter/random", json={"seed": 4, "keep_party": True, "party": [AGENT]}
    ).json()
    for body in (drawn, kept):
        assert "titan" not in {pick["id"] for pick in body["threats"]}
