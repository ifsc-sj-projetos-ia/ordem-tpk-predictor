from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path

import pytest

from ordem_tpk.demo.sources import CatalogSource, DemoContext
from ordem_tpk.sheets.matrix import (
    cell_text,
    danger_verdict,
    matrix_table,
    preset_matrix,
    sheet_encounter,
    sheet_risk,
)
from ordem_tpk.sheets.presets import parse_party_presets, parse_scenario_presets
from tests.sheets.preset_docs import party_doc, scenario_doc
from tests.tiny_catalog import tiny_catalog, tiny_settings

SOURCE = CatalogSource(Path("r"), Path("t"), Path("e"), is_real=False)
CONTEXT = DemoContext(SOURCE, tiny_catalog(), tiny_settings(), {})
WIDE_REGION = {"threat_count": (1.0, 12.0)}
NARROW_REGION = {"threat_count": (1.0, 1.0)}
PARTY = parse_party_presets({"parties": [party_doc()]})[0]
SCENARIO = parse_scenario_presets({"scenarios": [scenario_doc()]})[0]


@dataclass(frozen=True)
class FixedEstimate:
    p_tpk: float
    p_any_death: float
    top_factors: Sequence[tuple[str, float]] = field(default_factory=list)


class RatioPredictor:
    """A stand-in model whose TPK risk is a tenth of the VD/NEX ratio, capped below 1."""

    def predict(self, features: Mapping[str, float]) -> FixedEstimate:
        p_tpk = min(0.99, features["challenge_to_nex_ratio"] / 10)
        return FixedEstimate(p_tpk, min(1.0, p_tpk * 1.5))


def test_encounter_uses_the_sheet_names() -> None:
    spec = sheet_encounter(CONTEXT, PARTY.agents, ("zombie",))
    assert [build.name for build in spec.party] == ["Ana"]
    assert spec.threat_ids == ("zombie",)


def test_risk_inside_the_region_trusts_the_model() -> None:
    spec = sheet_encounter(CONTEXT, PARTY.agents, ("zombie",))
    risk = sheet_risk(CONTEXT, WIDE_REGION, RatioPredictor(), spec)
    assert risk.prediction is not None
    assert risk.prediction.p_tpk == pytest.approx(0.4)  # one zombie (VD 20) vs NEX 5: ratio 4
    assert risk.outside == []
    assert not risk.monte_carlo_is_main


def test_risk_outside_the_region_falls_back_to_monte_carlo() -> None:
    spec = sheet_encounter(CONTEXT, PARTY.agents, ("zombie", "zombie"))
    risk = sheet_risk(CONTEXT, NARROW_REGION, RatioPredictor(), spec)
    assert [item.feature for item in risk.outside] == ["threat_count"]
    assert risk.monte_carlo_is_main


def test_risk_without_a_model_falls_back_to_monte_carlo() -> None:
    spec = sheet_encounter(CONTEXT, PARTY.agents, ("zombie",))
    risk = sheet_risk(CONTEXT, WIDE_REGION, None, spec)
    assert risk.prediction is None
    assert risk.monte_carlo_is_main


@pytest.mark.parametrize(
    ("p_tpk", "verdict"),
    [(0.0, "tranquilo"), (0.05, "tenso"), (0.149, "tenso"), (0.15, "perigoso"), (0.35, "mortal")],
)
def test_danger_verdict_bands(p_tpk: float, verdict: str) -> None:
    assert danger_verdict(p_tpk) == verdict


def test_matrix_covers_every_pair() -> None:
    second = parse_party_presets({"parties": [party_doc("duo")]})[0]
    cells = preset_matrix(CONTEXT, WIDE_REGION, RatioPredictor(), [PARTY, second], [SCENARIO])
    assert [(cell.party_id, cell.scenario_id) for cell in cells] == [
        ("solo", "pack"),
        ("duo", "pack"),
    ]


def test_real_catalog_uses_the_real_version() -> None:
    real = DemoContext(
        CatalogSource(Path("r"), Path("t"), Path("e"), True), CONTEXT.catalog, CONTEXT.settings, {}
    )
    cells = preset_matrix(real, WIDE_REGION, RatioPredictor(), [PARTY], [SCENARIO])
    assert cells[0].risk.assessment.features["threat_count"] == 1.0  # one caiman


def test_cell_text_shows_percentage_verdict_and_mark() -> None:
    # Two zombies (VD 40) against NEX 5: ratio 8.
    cells = preset_matrix(CONTEXT, WIDE_REGION, RatioPredictor(), [PARTY], [SCENARIO])
    assert cell_text(cells[0]) == "80,0% (mortal)"
    narrow = preset_matrix(CONTEXT, NARROW_REGION, RatioPredictor(), [PARTY], [SCENARIO])
    assert cell_text(narrow[0]) == "80,0% (mortal) *"
    no_model = preset_matrix(CONTEXT, WIDE_REGION, None, [PARTY], [SCENARIO])
    assert cell_text(no_model[0]) == "—"


def test_table_has_a_row_per_party_and_a_column_per_scenario() -> None:
    cells = preset_matrix(CONTEXT, WIDE_REGION, RatioPredictor(), [PARTY], [SCENARIO])
    assert matrix_table(cells, [PARTY], [SCENARIO]) == {
        "Party": ["Solo, NEX 5%"],
        "Matilha": ["80,0% (mortal)"],
    }
