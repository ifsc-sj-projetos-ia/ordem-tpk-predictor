"""The two risk answers of one encounter: the model's (instant) and the live Monte Carlo's.

Both are built from the demo's pure pieces; this module only arranges them in the contract.
"""

from collections import Counter
from collections.abc import Iterable, Sequence
from statistics import median, quantiles

from ordem_tpk.api import schemas
from ordem_tpk.api.context import ApiContext
from ordem_tpk.dataset.sampling import EncounterSpec
from ordem_tpk.demo.encounter_form import EncounterAssessment, assess_encounter
from ordem_tpk.demo.factors import factor_effect, factor_fact
from ordem_tpk.demo.labels import BALANCE_LABELS, FEATURE_LABELS, label
from ordem_tpk.demo.messages import (
    FAR_FROM_TRAINING_NOTICE,
    OUTSIDE_TRAINING_NOTICE,
    book_disagreement,
    model_disagreement,
    verdict_for,
    wilson_interval,
)
from ordem_tpk.demo.risk import RiskEstimate, predict_or_notice
from ordem_tpk.demo.simulation import estimate_by_simulation
from ordem_tpk.sheets.training_region import (
    nex_spread_reasons,
    out_of_training_lines,
    outside_training,
)


def ood_score(context: ApiContext, features: dict[str, float]) -> float | None:
    """The model's out-of-distribution score (above 1 is out), or None without a detector.

    ``ood_score(context, assessment.features) > 1`` means trust Monte Carlo here.
    """
    predictor = context.predictor.predictor
    if predictor is None:
        return None
    try:
        return predictor.ood_score(features)
    except Exception:  # noqa: BLE001 - a failing detector falls back to the feature bounds
        return None


def model_trajectory(
    context: ApiContext, features: dict[str, float]
) -> list[schemas.TrajectoryPoint] | None:
    """The TPK probability tree by tree, for the page to replay; None when it cannot be had.

    ``model_trajectory(context, assessment.features)[-1].p_tpk == predict(...).model.p_tpk.value``
    """
    predictor = context.predictor.predictor
    if predictor is None:
        return None
    try:
        stages = predictor.tpk_trajectory(features)
    except Exception:  # noqa: BLE001 - the replay is decoration over p_tpk; never fail predict
        return None
    return [schemas.TrajectoryPoint(trees=trees, p_tpk=p) for trees, p in stages]


def model_tree_paths(
    context: ApiContext, features: dict[str, float]
) -> list[schemas.TreePath] | None:
    """The route down a few of the booster's trees, labelled; None when it cannot be had.

    ``model_tree_paths(context, assessment.features)[0].tree == 1``
    """
    predictor = context.predictor.predictor
    if predictor is None:
        return None
    try:
        paths = predictor.tpk_tree_paths(features)
    except Exception:  # noqa: BLE001 - the drawing is decoration over p_tpk; never fail predict
        return None
    return [
        schemas.TreePath(
            tree=path.tree,
            steps=[
                schemas.PathStep(
                    feature=step.feature,
                    label=label(FEATURE_LABELS, step.feature),
                    threshold=step.threshold,
                    went_left=step.went_left,
                )
                for step in path.steps
            ],
            leaf_value=path.leaf_value,
        )
        for path in paths
    ]


def training_reasons(
    context: ApiContext, spec: EncounterSpec, features: dict[str, float], score: float | None
) -> list[str]:
    """Why the encounter is outside what the model saw, in Portuguese; empty when inside.

    ``score`` is ``ood_score``: the detector decides when there is one. Without it (no model,
    or an artifact older than the detector) the per-feature bounds and the NEX spread do.
    shortcut: configs/training_region.yaml is measured on the real catalog's dataset and serves
    the generic model too (same sampler, bounds within a few percent); give the generic model
    its own file if its region ever drifts.
    ``training_reasons(context, spec, assessment.features, 0.4) == []``
    """
    if score is not None:
        return [FAR_FROM_TRAINING_NOTICE] if score > 1 else []
    party_nex = [agent.nex for agent in spec.party]
    reasons = out_of_training_lines(outside_training(features, context.region))
    reasons += nex_spread_reasons(context.demo.catalog.nex_levels, party_nex)
    return [OUTSIDE_TRAINING_NOTICE, *reasons] if reasons else []


def approximation_notices(context: ApiContext, spec: EncounterSpec) -> list[schemas.Notice]:
    """``simulator_approximates`` naming the picked threats whose abilities are approximated.

    ``approximation_notices(context, spec)[0].text.endswith("Kerberos.")``
    """
    names = context.demo.display_names
    picked = [tid for tid in dict.fromkeys(spec.threat_ids) if tid in context.approximated_threats]
    if not picked:
        return []
    listed = ", ".join(names.get(threat_id, threat_id) for threat_id in picked)
    text = f"Simulação e modelo aproximam as habilidades especiais de {listed}."
    return [schemas.Notice(id="simulator_approximates", text=text)]


def model_estimate(
    context: ApiContext, assessment: EncounterAssessment
) -> tuple[RiskEstimate | None, list[schemas.Notice]]:
    """The model's estimate, or None with a notice saying why (missing, other catalog, failed).

    ``model_estimate(context, assessment)[0].p_tpk``
    """
    status = context.predictor
    if status.predictor is None:
        return None, [schemas.Notice(id="model_unavailable", text=status.notice or "")]
    outcome = predict_or_notice(status.predictor, assessment.features)
    if outcome.estimate is None:
        return None, [schemas.Notice(id="model_failed", text=outcome.notice or "")]
    return outcome.estimate, []


def predict(context: ApiContext, spec: EncounterSpec) -> schemas.Prediction:
    """Rulebook band, model answer, training-range check and notices of one valid encounter.

    ``predict(context, spec).model.p_tpk.value``
    """
    assessment = assess_encounter(context.demo.catalog, spec)
    estimate, notices = model_estimate(context, assessment)
    score = ood_score(context, assessment.features)
    reasons = training_reasons(context, spec, assessment.features, score)
    if reasons:
        notices.append(schemas.Notice(id="outside_training", text=" ".join(reasons)))
    notices += approximation_notices(context, spec)
    if estimate is not None:
        clash = book_disagreement(assessment.balance.category, estimate.p_tpk)
        notices += [schemas.Notice(id="book_disagrees", text=clash)] if clash else []
    return schemas.Prediction(
        valid=True,
        book=_book(assessment),
        model=_model_answer(estimate, assessment.features, score, context),
        in_training_range=not reasons,
        notices=notices,
    )


def _book(assessment: EncounterAssessment) -> schemas.Book:
    balance, features = assessment.balance, assessment.features
    return schemas.Book(
        vd_sum=features["challenge_value_sum"],
        nex_sum=features["nex_sum"],
        ratio=balance.ratio,
        band=balance.category,
        label=label(BALANCE_LABELS, balance.category),
    )


def _model_answer(
    estimate: RiskEstimate | None,
    features: dict[str, float],
    score: float | None,
    context: ApiContext,
) -> schemas.ModelAnswer:
    if estimate is None:
        return schemas.ModelAnswer(available=False)
    verdict = verdict_for(estimate.p_tpk)
    return schemas.ModelAnswer(
        available=True,
        p_tpk=schemas.Probability(value=estimate.p_tpk),
        p_any_death=schemas.Probability(value=estimate.p_any_death),
        verdict=schemas.Labelled(id=verdict.name, label=verdict.label),
        factors=[
            schemas.Factor(
                text=f"{factor_fact(feature, features[feature])}: {factor_effect(contribution)}",
                direction="up" if contribution > 0 else "down",
            )
            for feature, contribution in estimate.top_factors
        ],
        contributions=[
            schemas.Contribution(
                feature=feature,
                label=label(FEATURE_LABELS, feature),
                shap=shap,
                value=features[feature],
            )
            for feature, shap in estimate.contributions
        ],
        base_log_odds=estimate.base_log_odds,
        raw_p_tpk=estimate.raw_p_tpk,
        ood_score=score,
        trajectory=model_trajectory(context, features),
        tree_paths=model_tree_paths(context, features),
    )


def simulate(
    context: ApiContext, spec: EncounterSpec, runs: int, seed: int, names: Sequence[str]
) -> schemas.Simulation:
    """Monte Carlo of one valid encounter, with Wilson intervals and the model gap (RF01.g-h);
    ``names`` are the agents' sheet names, in party order.

    ``simulate(context, spec, 1000, 42, ["Agente 1"]).p_tpk.low``
    """
    estimate = estimate_by_simulation(context.demo.catalog, spec, runs, seed)
    assessment = assess_encounter(context.demo.catalog, spec)
    model, _ = model_estimate(context, assessment)
    disagrees = model is not None and model_disagreement(model.p_tpk, estimate.p_tpk) is not None
    rounds = estimate.rounds
    # Deciles need two values; a single combat is its own median, p10 and p90.
    deciles = quantiles(rounds, n=10, method="inclusive") if len(rounds) > 1 else [rounds[0]] * 9
    return schemas.Simulation(
        n=runs,
        elapsed_ms=round(estimate.seconds * 1000),
        p_tpk=_rate(estimate.p_tpk, runs),
        p_any_death=_rate(estimate.p_any_death, runs),
        rounds=schemas.Rounds(median=median(rounds), p10=deciles[0], p90=deciles[-1]),
        model_disagrees=disagrees,
        rounds_histogram=[
            schemas.RoundsCount(rounds=value, count=count) for value, count in histogram(rounds)
        ],
        downed_histogram=[
            schemas.DownedCount(downed=value, count=count)
            for value, count in histogram(estimate.downed)
        ],
        agents=[
            schemas.AgentRisk(index=index, name=name, p_down=down, p_dead=dead)
            for index, (name, down, dead) in enumerate(
                zip(names, estimate.p_down, estimate.p_dead, strict=True)
            )
        ],
        threats=[
            schemas.ThreatShare(id=threat_id, damage_share=share)
            for threat_id, share in estimate.damage_share
        ],
    )


def histogram(values: Iterable[int]) -> list[tuple[int, int]]:
    """``(value, count)`` of each value seen, smallest first; unseen values are left out.

    >>> histogram([3, 1, 3])
    [(1, 1), (3, 2)]
    """
    return sorted(Counter(values).items())


def _rate(rate: float, runs: int) -> schemas.Probability:
    low, high = wilson_interval(round(rate * runs), runs)
    return schemas.Probability(value=rate, low=low, high=high)
