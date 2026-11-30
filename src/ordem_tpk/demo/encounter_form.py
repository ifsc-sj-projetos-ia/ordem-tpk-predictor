"""The demo's encounter: chosen threats and counts, its features and its rulebook balance."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from ordem_tpk.catalog.model import Catalog
from ordem_tpk.dataset.generate import build_encounter
from ordem_tpk.dataset.sampling import EncounterSpec
from ordem_tpk.dataset.settings import CharacterRules
from ordem_tpk.demo.party_form import AgentChoice, build_from_choice, choice_problems
from ordem_tpk.model.features import encounter_features


@dataclass(frozen=True)
class ThreatOption:
    """One threat the GM can pick: its id, display name and VD."""

    threat_id: str
    display_name: str
    challenge_value: int

    @property
    def option_label(self) -> str:
        """Name plus VD, without repeating a VD the name already states.

        >>> ThreatOption("zombie", "Zumbi", 20).option_label
        'Zumbi (VD 20)'
        >>> ThreatOption("generic_vd_20", "Ameaça genérica VD 20", 20).option_label
        'Ameaça genérica VD 20'
        """
        if f"VD {self.challenge_value}" in self.display_name:
            return self.display_name
        return f"{self.display_name} (VD {self.challenge_value})"


@dataclass(frozen=True)
class BalanceVerdict:
    """The rulebook p. 177 reading of an encounter: summed VD over summed NEX, and its band."""

    ratio: float
    category: str


@dataclass(frozen=True)
class EncounterAssessment:
    """Everything the demo shows before any simulation: model features and rulebook verdict."""

    features: dict[str, float]
    balance: BalanceVerdict


def threat_display_names(threats_doc: object) -> dict[str, str]:
    """``id -> display_name`` from a parsed creatures document; ids without a name map to id.

    ``threat_display_names(yaml.safe_load(text))["generic_vd_20"] == "Ameaça genérica VD 20"``
    """
    creatures = threats_doc.get("creatures", []) if isinstance(threats_doc, dict) else []
    entries = [entry for entry in creatures if isinstance(entry, dict) and "id" in entry]
    return {str(entry["id"]): str(entry.get("display_name", entry["id"])) for entry in entries}


def threat_options(catalog: Catalog, display_names: Mapping[str, str]) -> list[ThreatOption]:
    """Threats the calculator offers as picker options, weakest VD first, then by name.

    ``threat_options(catalog, names)[0].option_label``
    """
    options = [
        ThreatOption(threat_id, display_names.get(threat_id, threat_id), spec.challenge_value)
        for threat_id, spec in catalog.selectable_threats.items()
    ]
    return sorted(options, key=lambda option: (option.challenge_value, option.display_name))


def threat_lineup(catalog: Catalog, counts: Mapping[str, int]) -> tuple[str, ...]:
    """Each chosen threat id repeated by its count, in the order given; zero counts drop out.

    >>> threat_lineup(tiny_catalog(), {"zombie": 2, "caiman": 0})  # doctest: +SKIP
    ('zombie', 'zombie')
    """
    selectable = catalog.selectable_threats
    unknown = sorted(threat_id for threat_id in counts if threat_id not in selectable)
    if unknown:
        raise ValueError(
            f"threats {unknown} are not selectable; expected ids in {sorted(selectable)}"
        )
    negative = {threat_id: count for threat_id, count in counts.items() if count < 0}
    if negative:
        raise ValueError(f"threat counts {negative} are negative; expected ints >= 0")
    return tuple(threat_id for threat_id, count in counts.items() for _ in range(count))


def form_problems(
    catalog: Catalog,
    rules: CharacterRules,
    choices: Sequence[AgentChoice],
    threat_ids: Sequence[str],
    max_threats: int,
) -> list[str]:
    """Why the whole form cannot be assessed yet, in Portuguese; empty when it can.

    Agent problems are prefixed with the agent's number, as the form shows them. More than
    ``max_threats`` threats (sampling.max_threats) is refused to keep the live simulation
    fast; whether the model saw that many is ``training_range``'s question, not this one.
    ``form_problems(catalog, rules, [], ("zombie",), 12) == ["Adicione pelo menos um agente."]``
    """
    problems = [
        f"Agente {number}: {problem}"
        for number, choice in enumerate(choices, start=1)
        for problem in choice_problems(catalog, rules, choice)
    ]
    if not choices:
        problems.append("Adicione pelo menos um agente.")
    if not threat_ids:
        problems.append("Adicione pelo menos uma ameaça.")
    return problems + threat_count_problems(len(threat_ids), max_threats)


def threat_count_problems(count: int, max_threats: int) -> list[str]:
    """The simulation-time cap on threats per encounter, in Portuguese; empty within it.

    >>> threat_count_problems(13, 12)
    ['O encontro tem 13 ameaças; o limite é 12, para a simulação terminar a tempo.']
    """
    if count <= max_threats:
        return []
    return [
        f"O encontro tem {count} ameaças; o limite é {max_threats}, "
        "para a simulação terminar a tempo."
    ]


def encounter_from_form(
    catalog: Catalog,
    rules: CharacterRules,
    choices: Sequence[AgentChoice],
    threat_ids: Sequence[str],
    max_threats: int,
) -> EncounterSpec:
    """The EncounterSpec of a valid form; ValueError listing ``form_problems`` otherwise.

    Agents are named agent1, agent2... like sampled encounters.
    ``encounter_from_form(catalog, rules, [choice], ("zombie",), 12).threat_ids == ("zombie",)``
    """
    problems = form_problems(catalog, rules, choices, threat_ids, max_threats)
    if problems:
        raise ValueError(
            f"demo form is incomplete or illegal; expected no problems, got {problems}"
        )
    party = tuple(
        build_from_choice(catalog, rules, choice, f"agent{number}")
        for number, choice in enumerate(choices, start=1)
    )
    return EncounterSpec(party, tuple(threat_ids))


def classify_balance(balance: Mapping[str, float], ratio: float) -> str:
    """The rulebook p. 177 band of a VD/NEX ratio.

    Within [easy, hard] the nearest anchor wins; outside it the book warns the fight is
    probably too easy or too hard, which the demo shows as very_easy / very_hard.

    >>> classify_balance({"easy": 0.5, "balanced": 1.0, "hard": 1.5}, 0.8)
    'balanced'
    """
    if ratio < balance["easy"]:
        return "very_easy"
    if ratio > balance["hard"]:
        return "very_hard"
    return min(("easy", "balanced", "hard"), key=lambda band: abs(balance[band] - ratio))


def assess_encounter(catalog: Catalog, spec: EncounterSpec) -> EncounterAssessment:
    """Model features of fresh beings plus the rulebook verdict of one encounter.

    ``assess_encounter(catalog, EncounterSpec(party, ("zombie",))).balance.category``
    """
    features = encounter_features(*build_encounter(catalog, spec))
    ratio = features["challenge_to_nex_ratio"]
    return EncounterAssessment(
        features, BalanceVerdict(ratio, classify_balance(catalog.encounter_balance, ratio))
    )
