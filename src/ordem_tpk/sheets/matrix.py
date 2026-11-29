"""Risk of a sheet party against threats, and the parties x scenarios matrix (RF03).

The model answers every cell at once; a cell outside the training region, or a demo without
a model, marks the Monte Carlo as the main answer, which the GM confirms per cell.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from ordem_tpk.dataset.sampling import EncounterSpec
from ordem_tpk.demo.encounter_form import EncounterAssessment, assess_encounter
from ordem_tpk.demo.formatting import format_probability
from ordem_tpk.demo.presentation import NOT_AVAILABLE
from ordem_tpk.demo.risk import RiskEstimate, RiskPredictor
from ordem_tpk.demo.sources import DemoContext
from ordem_tpk.sheets.legality import build_from_sheet
from ordem_tpk.sheets.presets import PartyPreset, ScenarioPreset, catalog_version, scenario_lineup
from ordem_tpk.sheets.sheet import AgentSheet
from ordem_tpk.sheets.training_region import OutOfRange, TrainingRegion, outside_training

# Upper P(TPK) bound of each verdict, in order (RF01.b): <5%, 5-15%, 15-35%, >35%.
DANGER_BANDS = ((0.05, "tranquilo"), (0.15, "tenso"), (0.35, "perigoso"), (1.0, "mortal"))
# Appended to a matrix cell outside the training region.
OUT_OF_TRAINING_MARK = " *"


@dataclass(frozen=True)
class SheetRisk:
    """What the demo knows of an encounter before simulating it."""

    assessment: EncounterAssessment
    prediction: RiskEstimate | None
    outside: list[OutOfRange]

    @property
    def monte_carlo_is_main(self) -> bool:
        """True without a model or outside the training region (RF02.f)."""
        return self.prediction is None or bool(self.outside)


@dataclass(frozen=True)
class MatrixCell:
    """One party against one scenario."""

    party_id: str
    scenario_id: str
    risk: SheetRisk


def sheet_encounter(
    context: DemoContext, sheets: Sequence[AgentSheet], threat_ids: Sequence[str]
) -> EncounterSpec:
    """The encounter of legal sheets against ``threat_ids``; ValueError on an illegal sheet.

    ``sheet_encounter(context, preset.agents, ("generic_vd_20",)).party[0].name``
    """
    party = tuple(build_from_sheet(context.catalog, context.settings, sheet) for sheet in sheets)
    return EncounterSpec(party, tuple(threat_ids))


def sheet_risk(
    context: DemoContext,
    region: TrainingRegion,
    predictor: RiskPredictor | None,
    spec: EncounterSpec,
) -> SheetRisk:
    """Rulebook verdict, model prediction (when there is a model) and training-region check.

    ``sheet_risk(context, region, predictor, spec).monte_carlo_is_main``
    """
    assessment = assess_encounter(context.catalog, spec)
    prediction = predictor.predict(assessment.features) if predictor else None
    return SheetRisk(assessment, prediction, outside_training(assessment.features, region))


def preset_matrix(
    context: DemoContext,
    region: TrainingRegion,
    predictor: RiskPredictor | None,
    parties: Sequence[PartyPreset],
    scenarios: Sequence[ScenarioPreset],
) -> list[MatrixCell]:
    """Every party against every scenario, in the version of the active catalog.

    ``len(preset_matrix(context, region, predictor, parties, scenarios)) == 12 * 4``
    """
    version = catalog_version(context.source.is_real)
    return [
        MatrixCell(
            party.preset_id,
            scenario.scenario_id,
            sheet_risk(
                context,
                region,
                predictor,
                sheet_encounter(
                    context, party.agents, scenario_lineup(context.catalog, scenario, version)
                ),
            ),
        )
        for party in parties
        for scenario in scenarios
    ]


def danger_verdict(p_tpk: float) -> str:
    """The verdict word of a TPK probability (RF01.b).

    >>> danger_verdict(0.04), danger_verdict(0.2), danger_verdict(0.9)
    ('tranquilo', 'perigoso', 'mortal')
    """
    return next(verdict for upper, verdict in DANGER_BANDS if p_tpk < upper or upper == 1.0)


def cell_text(cell: MatrixCell) -> str:
    """A matrix cell as text: model P(TPK) and verdict, marked when outside the region.

    ``cell_text(cell) == "12,0% (tenso)"``
    """
    prediction = cell.risk.prediction
    if prediction is None:
        return NOT_AVAILABLE
    text = f"{format_probability(prediction.p_tpk)} ({danger_verdict(prediction.p_tpk)})"
    return text + OUT_OF_TRAINING_MARK if cell.risk.outside else text


def matrix_table(
    cells: Sequence[MatrixCell],
    parties: Sequence[PartyPreset],
    scenarios: Sequence[ScenarioPreset],
) -> dict[str, list[str]]:
    """Columns for the matrix: one row per party, one column per scenario.

    ``matrix_table(cells, parties, scenarios)["Party"][0] == parties[0].label``
    """
    by_key = {(cell.party_id, cell.scenario_id): cell for cell in cells}
    table = {"Party": [party.label for party in parties]}
    for scenario in scenarios:
        table[scenario.label] = [
            cell_text(by_key[party.preset_id, scenario.scenario_id]) for party in parties
        ]
    return table
