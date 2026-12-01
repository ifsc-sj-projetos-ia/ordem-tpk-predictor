"""POST /api/encounter/random: one draw of the dataset sampler, in the contract's shapes.

Party and threats come from ``dataset.sampling``, so every draw sits inside the training
distribution and every sheet is legal; each drawn agent takes the name and portrait of a
distinct canon agent of its class from the presets. Threats with a portrait are preferred when the
portrait threats alone can fill the draw; the UI shows them better.
"""

from collections import Counter
from collections.abc import Sequence
from dataclasses import replace
from random import Random

from ordem_tpk.api import schemas
from ordem_tpk.api.context import ApiContext
from ordem_tpk.api.problems import ProblemsError
from ordem_tpk.api.views import threat_portrait
from ordem_tpk.catalog.model import Catalog
from ordem_tpk.dataset.sampling import (
    lowest_challenge_value,
    sample_encounter,
    sample_surprise,
    sample_threat_ids,
)
from ordem_tpk.dataset.settings import SamplingSettings, challenge_ratio_range_at
from ordem_tpk.rules.agents import AgentBuild


def random_encounter(context: ApiContext, body: schemas.RandomRequest) -> schemas.RandomEncounter:
    """A random legal encounter; with ``keep_party`` only the threats (and surprise) are new.

    ``random_encounter(context, RandomRequest(seed=1)).threats[0].count >= 1``
    """
    rng = Random(body.seed)  # None seeds from the OS: a new encounter each click
    catalog = context.demo.catalog
    settings = capped_ratio(context.demo.settings, catalog.encounter_balance["hard"])
    pictured = _pictured(context, catalog)
    if body.keep_party:
        party = _kept_party(body)
        threat_ids = _threats_for(rng, pictured, catalog, settings, [a.nex for a in party])
        surprise = sample_surprise(rng, settings)
    else:
        try:
            spec = sample_encounter(rng, pictured, settings)
        except ValueError:  # the pictured threats are too dear for every party drawn
            spec = sample_encounter(rng, catalog, settings)
        party = _canon_party(rng, context, spec.party)
        threat_ids, surprise = spec.threat_ids, spec.surprise
    return schemas.RandomEncounter(
        party=party,
        threats=[schemas.ThreatPick(id=tid, count=n) for tid, n in Counter(threat_ids).items()],
        surprise=surprise.value if surprise else "none",
        party_tactics=body.party_tactics,
        gm_tactics=body.gm_tactics,
        gm_mercy=body.gm_mercy,
    )


def _canon_party(
    rng: Random, context: ApiContext, builds: Sequence[AgentBuild]
) -> list[schemas.AgentSheet]:
    """The drawn builds named after distinct preset agents of the same class.

    The build stays the sampler's, at the drawn NEX; only name and portrait are the canon
    agent's. The preset file keeps enough agents per class (tests/sheets/test_preset_files.py),
    so "Agente N" is left only for presets too small for the draw.
    """
    canon: dict[str, tuple[str, str | None]] = {}
    for preset in context.parties:
        portraits = preset.portraits or (None,) * len(preset.agents)
        for sheet, portrait in zip(preset.agents, portraits, strict=True):
            canon.setdefault(sheet.name, (sheet.class_name, portrait))
    party = []
    for index, build in enumerate(builds, 1):
        free = [name for name, (cls, _) in canon.items() if cls == build.class_rules.name]
        name = rng.choice(free) if free else f"Agente {index}"
        portrait = canon.pop(name, (None, None))[1]
        party.append(_sheet(build, name).model_copy(update={"portrait": portrait}))
    return party


def _kept_party(body: schemas.RandomRequest) -> list[schemas.AgentSheet]:
    if body.party is None:
        message = "Para manter o grupo, envie o grupo em party."
        raise ProblemsError([schemas.Problem(field="party", message=message)])
    return body.party


def _pictured(context: ApiContext, catalog: Catalog) -> Catalog:
    """The catalog cut to sampleable threats with a portrait, or the whole one if none has."""
    kept = {tid: spec for tid, spec in catalog.threats.items() if threat_portrait(context, tid)}
    if not set(kept) & set(catalog.sampleable_threats):
        return catalog
    return replace(catalog, threats=kept)


def capped_ratio(settings: SamplingSettings, hard: float) -> SamplingSettings:
    """The sampler's settings with the VD/NEX ratio capped at the rulebook's hard step.

    The dataset samples past it to cover hard fights (docs/adr/0020); a random draw at the
    table should stay a fight a GM would plan.

    ``capped_ratio(settings, 1.5).challenge_ratio_by_nex[0][1][1] <= 1.5``
    """
    steps = tuple(
        (nex, (low, min(high, hard))) for nex, (low, high) in settings.challenge_ratio_by_nex
    )
    return replace(settings, challenge_ratio_by_nex=steps)


def _threats_for(
    rng: Random,
    pictured: Catalog,
    catalog: Catalog,
    settings: SamplingSettings,
    levels: Sequence[int],
) -> tuple[str, ...]:
    """Threats for a given party: the sampler's VD budget (ratio x summed NEX) at its mean NEX.

    The sampler would redraw the party when the budget affords no threat; a kept party
    cannot be redrawn, so the budget is raised to the cheapest threat instead.
    """
    ratio = rng.uniform(*challenge_ratio_range_at(settings, sum(levels) / len(levels)))
    budget = ratio * sum(levels)
    pool = pictured if budget >= lowest_challenge_value(pictured) else catalog
    budget = max(budget, lowest_challenge_value(pool))
    return sample_threat_ids(rng, pool, budget, settings.max_threats)


def _sheet(build: AgentBuild, name: str) -> schemas.AgentSheet:
    """A sampled build as a contract sheet; its grades are already bonuses.

    Weapon modifications have no sheet field, so they drop here as in every sheet round trip.
    """
    return schemas.AgentSheet.model_validate(
        {
            "name": name,
            "class": build.class_rules.name,
            "nex": build.nex,
            "attributes": dict(build.attributes),
            "grades": dict(build.grades),
            "weapon": build.weapon.name,
            "protection": build.protection.name if build.protection else None,
            "trail": build.trail.trail_id if build.trail else None,
        }
    )
