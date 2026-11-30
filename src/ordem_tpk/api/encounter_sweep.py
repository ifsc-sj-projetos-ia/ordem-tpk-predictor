"""POST /api/encounter/sweep: the model's answer for many versions of one encounter at once.

Every variant is built and featurized like a single prediction, then all of them are scored in
one batched model call, without SHAP; only an instant model makes this cheap.
"""

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import replace

from ordem_tpk.api import schemas
from ordem_tpk.api.answers import training_reasons
from ordem_tpk.api.context import ApiContext
from ordem_tpk.api.problems import ProblemsError
from ordem_tpk.dataset.sampling import EncounterSpec
from ordem_tpk.demo.encounter_form import assess_encounter, threat_lineup


def sweep(context: ApiContext, spec: EncounterSpec, vary: schemas.Vary) -> schemas.Sweep:
    """One point per value of ``vary``; ProblemsError when ``vary`` breaks a rule.

    ``sweep(context, spec, schemas.Vary(kind="nex")).points[0].x == 5``
    """
    assessed = [
        (x, variant, assess_encounter(context.demo.catalog, variant).features)
        for x, variant in sweep_variants(context, spec, vary)
    ]
    risks, notices = sweep_risks(context, [features for _, _, features in assessed])
    pairs: Sequence[tuple[float | None, float | None]] = risks or [(None, None)] * len(assessed)
    points = [
        schemas.SweepPoint(
            x=x,
            p_tpk=p_tpk,
            p_any_death=p_any_death,
            in_training_range=not training_reasons(context, variant, features),
        )
        for (x, variant, features), (p_tpk, p_any_death) in zip(assessed, pairs, strict=True)
    ]
    return schemas.Sweep(points=points, notices=notices)


def sweep_variants(
    context: ApiContext, spec: EncounterSpec, vary: schemas.Vary
) -> list[tuple[int, EncounterSpec]]:
    """``(x, encounter)`` for each value of ``vary``, smallest x first.

    ``threat_count`` sets that threat's count to 1..max and keeps the other threats; ``nex``
    puts the whole party at each NEX the model was trained on, keeping every sheet otherwise.
    ``sweep_variants(context, spec, Vary(kind="threat_count", id="zombie", max=3))[2][0] == 3``
    """
    if vary.kind == "nex":
        return [
            (nex, replace(spec, party=tuple(replace(agent, nex=nex) for agent in spec.party)))
            for nex in training_nex_levels(context)
        ]
    threat_id, top = threat_count_target(context, vary)
    counts = Counter(spec.threat_ids)
    return [
        (
            count,
            replace(
                spec, threat_ids=threat_lineup(context.demo.catalog, counts | {threat_id: count})
            ),
        )
        for count in range(1, top + 1)
    ]


def training_nex_levels(context: ApiContext) -> list[int]:
    """The catalog's NEX levels up to the highest the dataset sampled (GET /api/catalog)."""
    settings = context.demo.settings
    return [nex for nex in context.demo.catalog.nex_levels if nex <= settings.max_nex]


def threat_count_target(context: ApiContext, vary: schemas.Vary) -> tuple[str, int]:
    """The threat id and largest count of a ``threat_count`` sweep; ProblemsError if invalid.

    ``threat_count_target(context, schemas.Vary(kind="threat_count", id="zombie", max=8))``
    """
    problems = _vary_id_problems(context, vary.id) + _vary_max_problems(context, vary.max)
    if problems or vary.id is None or vary.max is None:
        raise ProblemsError(problems)
    return vary.id, vary.max


def _vary_id_problems(context: ApiContext, threat_id: str | None) -> list[schemas.Problem]:
    if threat_id is None:
        return [schemas.Problem(field="vary.id", message="Campo obrigatório.")]
    if threat_id not in context.demo.catalog.sampleable_threats:
        message = f"Ameaça '{threat_id}' não existe no catálogo ativo."
        return [schemas.Problem(field="vary.id", message=message)]
    return []


def _vary_max_problems(context: ApiContext, top: int | None) -> list[schemas.Problem]:
    limit = context.demo.settings.max_threats
    if top is None:
        return [schemas.Problem(field="vary.max", message="Campo obrigatório.")]
    if top > limit:
        return [schemas.Problem(field="vary.max", message=f"Deve ser no máximo {limit}.")]
    return []


def sweep_risks(
    context: ApiContext, encounters: Sequence[Mapping[str, float]]
) -> tuple[list[tuple[float, float]] | None, list[schemas.Notice]]:
    """``(p_tpk, p_any_death)`` per encounter from one model call, or None with the notice.

    ``sweep_risks(context, [features])[0][0][0]``
    """
    status = context.predictor
    if status.predictor is None:
        return None, [schemas.Notice(id="model_unavailable", text=status.notice or "")]
    try:
        return list(status.predictor.predict_many(encounters)), []
    except Exception as error:  # noqa: BLE001 - a failing model leaves the points without risk
        text = (
            f"O modelo falhou nestes encontros ({type(error).__name__}: {error}). "
            "Os pontos vêm sem a previsão."
        )
        return None, [schemas.Notice(id="model_failed", text=text)]
