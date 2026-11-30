"""Everything the API answers from, loaded once at startup and injected into ``create_app``.

Tests build an ApiContext by hand with the tiny catalog and a fake predictor; the server
loads the real files with ``load_api_context``.
"""

import json
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ordem_tpk.catalog.files import read_yaml
from ordem_tpk.demo.files import load_demo_context
from ordem_tpk.demo.risk import PredictorStatus, RiskPredictor, load_catalog_predictor
from ordem_tpk.demo.sources import DemoContext, catalog_source
from ordem_tpk.presentation.script import (
    PresentationScript,
    catalog_kind,
    parse_presentation_script,
)
from ordem_tpk.sheets.files import (
    load_party_presets,
    load_scenario_presets,
    load_training_region,
)
from ordem_tpk.sheets.presets import PartyPreset, ScenarioPreset
from ordem_tpk.sheets.training_region import TrainingRegion

PRESENTATION_SCRIPT = Path("configs/presentation.yaml")
WEB_DIST = Path("web/dist")
# The art's source of truth; Vite copies it into web/dist/art on a build.
WEB_ART = Path("web/public/art")

# threat id -> (category, element) as the creatures file states them; absent fields are None.
type ThreatTags = Mapping[str, tuple[str | None, str | None]]


@dataclass(frozen=True)
class ApiContext:
    """The active catalog, its model, presets, the presentation script and the built interface."""

    demo: DemoContext
    predictor: PredictorStatus
    region: TrainingRegion
    threat_tags: ThreatTags
    parties: tuple[PartyPreset, ...]
    scenarios: tuple[ScenarioPreset, ...]
    script: PresentationScript
    # reports/metrics.json of the active catalog's model; None before it was trained.
    metrics: Mapping[str, Any] | None
    # reports/experiments/summary.json under the same reports folder; None before it was run.
    experiments: Mapping[str, Any] | None
    web_dist: Path
    # web/public/art: the wiki portraits (docs/adr/0006).
    art_dir: Path


def threat_tags(threats_doc: object) -> dict[str, tuple[str | None, str | None]]:
    """``id -> (category, element)`` from a parsed creatures document.

    The catalog keeps only what the simulator needs, so these labels come from the file.
    >>> threat_tags({"creatures": [{"id": "zombie", "category": "creature", "element": "blood"}]})
    {'zombie': ('creature', 'blood')}
    """
    creatures = threats_doc.get("creatures", []) if isinstance(threats_doc, dict) else []
    return {
        str(entry["id"]): (entry.get("category"), entry.get("element"))
        for entry in creatures
        if isinstance(entry, dict) and "id" in entry
    }


def load_api_context(repo_root: Path, load_model: Callable[[Path], RiskPredictor]) -> ApiContext:
    """Read every config and the active catalog's model under ``repo_root``.

    ``create_app(load_api_context(Path("."), TpkPredictor.load))``
    """
    demo = load_demo_context(catalog_source(repo_root))
    kind = catalog_kind(demo.source.is_real)
    script_text = (repo_root / PRESENTATION_SCRIPT).read_text(encoding="utf-8")
    return ApiContext(
        demo=demo,
        predictor=load_catalog_predictor(demo.source, load_model),
        region=load_training_region(repo_root),
        threat_tags=threat_tags(read_yaml(demo.source.threats_path)),
        parties=load_party_presets(repo_root),
        scenarios=load_scenario_presets(repo_root),
        script=parse_presentation_script(script_text, kind),
        metrics=_read_report(demo.source.reports_path / "metrics.json"),
        experiments=_read_report(demo.source.reports_path / "experiments" / "summary.json"),
        web_dist=repo_root / WEB_DIST,
        art_dir=repo_root / WEB_ART,
    )


def _read_report(path: Path) -> Any:
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def training_nex_levels(context: ApiContext) -> list[int]:
    """The catalog's NEX levels up to the highest the dataset sampled.

    ``training_nex_levels(context)[-1] == context.demo.settings.max_nex``
    """
    settings = context.demo.settings
    return [nex for nex in context.demo.catalog.nex_levels if nex <= settings.max_nex]
