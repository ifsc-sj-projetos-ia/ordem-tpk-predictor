"""Contract sheets (grades as bonuses 0/5/10/15) to and from the adventure sheet format.

``sheets.AgentSheet`` names grades ("trained"); the contract sends the bonus, which reads
better in a form. Rules checks stay in ``sheets.legality``.
"""

from collections.abc import Mapping, Sequence

from ordem_tpk.api import schemas
from ordem_tpk.api.problems import ProblemsError
from ordem_tpk.api.schemas import Problem
from ordem_tpk.catalog.model import Catalog
from ordem_tpk.dataset.characters import (
    TRAIL_FROM_NEX,
    outfit,
    raised_grade,
    usable_weapons,
    weapon_strength,
    wearable_protection,
)
from ordem_tpk.dataset.sampling import EncounterSpec
from ordem_tpk.dataset.settings import CharacterRules, item_limits_at
from ordem_tpk.demo.encounter_form import threat_count_problems, threat_lineup
from ordem_tpk.demo.party_form import ATTACK_GRADES, suggested_attributes
from ordem_tpk.demo.sources import DemoContext
from ordem_tpk.model.features import TACTICS_FEATURE_CAP
from ordem_tpk.rules.agents import AgentBuild
from ordem_tpk.rules.being import Side
from ordem_tpk.rules.policy import OPTIMAL
from ordem_tpk.sheets.legality import build_from_sheet, sheet_field_problems
from ordem_tpk.sheets.sheet import Adjustment, AgentSheet, SheetOverrides


def grade_bonuses(rules: CharacterRules) -> dict[str, int]:
    """Grade name -> bonus, untrained first (configs/rules.yaml, rulebook p. 11).

    ``grade_bonuses(rules) == {"untrained": 0, "trained": 5, "veteran": 10, "expert": 15}``
    """
    return dict(zip(ATTACK_GRADES, (0, *rules.grade_bonuses), strict=True))


def to_sheet(
    body: schemas.AgentSheet, rules: CharacterRules, where: str
) -> tuple[AgentSheet, list[Problem]]:
    """The adventure sheet of a contract sheet, plus a problem per unknown grade bonus.

    ``to_sheet(body, rules, "party[0]")[0].grades == {"melee": "trained"}``
    """
    names = {bonus: name for name, bonus in grade_bonuses(rules).items()}
    problems = [
        Problem(
            field=f"{where}.grades.{skill}",
            message=f"Grau {bonus} não existe; use um de {sorted(names)}.",
        )
        for skill, bonus in body.grades.items()
        if bonus not in names
    ]
    sheet = AgentSheet(
        name=body.name,
        class_name=body.class_name,
        nex=body.nex,
        attributes=dict(body.attributes),
        weapon=body.weapon,
        protection=body.protection,
        # Untrained is the default, so a 0 bonus adds nothing to the sheet.
        grades={skill: names[bonus] for skill, bonus in body.grades.items() if bonus in names},
        overrides=_overrides(body.overrides),
        trail=body.trail,
        powers=tuple(body.powers or ()),
        modifications=tuple(body.modifications or ()),
    )
    return sheet, problems


def _overrides(body: schemas.Overrides | None) -> SheetOverrides:
    if body is None:
        return SheetOverrides()
    return SheetOverrides(
        **{
            name: Adjustment(adjustment.value, adjustment.note)
            for name, adjustment in body
            if adjustment is not None
        }
    )


def from_sheet(sheet: AgentSheet, rules: CharacterRules) -> schemas.AgentSheet:
    """A preset's adventure sheet in the contract format, grades as bonuses.

    ``from_sheet(preset.agents[0], rules).grades == {"melee": 5, "fortitude": 5}``
    """
    bonuses = grade_bonuses(rules)
    overrides = sheet.overrides
    return schemas.AgentSheet.model_validate(
        {
            "name": sheet.name,
            "class": sheet.class_name,
            "nex": sheet.nex,
            "attributes": dict(sheet.attributes),
            "grades": {skill: bonuses[grade] for skill, grade in sheet.grades.items()},
            "weapon": sheet.weapon,
            "protection": sheet.protection,
            "trail": sheet.trail,
            "powers": list(sheet.powers) or None,
            "modifications": list(sheet.modifications) or None,
            "overrides": {
                name: {
                    "value": getattr(overrides, name).value,
                    "note": getattr(overrides, name).note,
                }
                for name in overrides.set_fields()
            },
        }
    )


def from_build(build: AgentBuild) -> schemas.AgentSheet:
    """A simulator build in the contract format: grades as bonuses, gear and powers as ids.

    ``from_build(outfit(catalog, build, limits)).modifications`` -> its mods and curses
    """
    ids = [mod.mod_id for mod in build.weapon_modifications]
    ids += [mod.mod_id for mod in build.protection_modifications]
    ids += [curse.curse_id for curse in build.accessory_curses]
    return schemas.AgentSheet.model_validate(
        {
            "name": build.name,
            "class": build.class_rules.name,
            "nex": build.nex,
            "attributes": dict(build.attributes),
            "grades": dict(build.grades),
            "weapon": build.weapon.name,
            "protection": build.protection.name if build.protection else None,
            "trail": build.trail.trail_id if build.trail else None,
            "powers": [power.power_id for power in build.class_powers] or None,
            "modifications": ids or None,
        }
    )


# What a sensible player of each class aims at (rulebook p. 24-35): the weapon kind it
# attacks with and the trail it takes at NEX 10. Gear, curses and class powers then come
# from the dataset sampler's helpers (dataset.characters.outfit).
SUGGESTED_BUILDS = {
    "combatant": ("melee", "annihilator"),
    "specialist": ("firing", "sniper"),
    "occultist": ("melee", "graduate"),
}
# Trained beside the attack skill, in this order: block, then dodge (rulebook p. 88).
SUGGESTED_SAVES = ("fortitude", "reflexes")


def suggested_sheet(demo: DemoContext, class_name: str, nex: int) -> schemas.AgentSheet:
    """A legal, strong ``class_name`` agent at ``nex``: the class's build above with its
    strongest weapon of that kind, the attack skill and both saves raised as far as the
    grade raises allow, then the sampler's modifications, curses and class powers within the
    rank's item limits.

    Raises ProblemsError for an unknown class or NEX.
    ``suggested_sheet(demo, "combatant", 10).trail == "annihilator"``
    """
    catalog, settings = demo.catalog, demo.settings
    _require_class_and_nex(catalog, class_name, nex)
    class_rules, rules = catalog.classes[class_name], settings.character_rules
    kind, trail_id = SUGGESTED_BUILDS.get(class_name, ("melee", ""))
    limits = item_limits_at(settings, nex)
    protection = wearable_protection(catalog, settings, class_rules, limits, nex)
    worn = (protection.category,) if protection else ()
    weapons = usable_weapons(catalog, settings, class_rules, nex, worn)
    weapon = max([w for w in weapons if w.kind == kind] or weapons, key=weapon_strength)
    focus = "strength" if weapon.kind == "melee" else "agility"
    attributes = suggested_attributes(
        rules, nex, settings.focus_attribute_by_class.get(class_name, focus)
    )
    skill = "melee" if weapon.kind == "melee" else "ranged"
    # A caster fights with rituals, so Vontade (Presença Perturbadora) outranks its weapon.
    skills = (
        (*SUGGESTED_SAVES, "will", skill)
        if class_rules.powers.rituals
        else (skill, *SUGGESTED_SAVES)
    )
    build = AgentBuild(
        "Agente 1",
        class_rules,
        nex,
        attributes,
        weapon,
        protection,
        suggested_grades(rules, skills, nex, attributes),
        trail=catalog.trails.get(class_name, {}).get(trail_id) if nex >= TRAIL_FROM_NEX else None,
    )
    return from_build(outfit(catalog, build, limits))


def suggested_grades(
    rules: CharacterRules, skills: Sequence[str], nex: int, attributes: Mapping[str, int]
) -> dict[str, int]:
    """``skills`` trained, the first ones raised at each grade raise while the raises' skill
    count (base + Intellect, rulebook p. 26) has room.

    ``suggested_grades(rules, ("melee", "fortitude"), 40, {"intellect": 0, ...})``
    -> ``{"melee": 10, "fortitude": 10}``
    """
    allowed = rules.grade_raise_skill_base + attributes[rules.grade_raise_skill_attribute]
    raised = raised_grade(rules, nex)
    return {
        skill: raised if index < allowed else rules.grade_bonuses[0]
        for index, skill in enumerate(skills)
    }


def _require_class_and_nex(catalog: Catalog, class_name: str, nex: int) -> None:
    problems = []
    if class_name not in catalog.classes:
        problems.append(
            Problem(
                field="class",
                message=f"Classe '{class_name}' não existe; use uma de {sorted(catalog.classes)}.",
            )
        )
    if nex not in catalog.nex_levels:
        problems.append(
            Problem(
                field="nex", message=f"NEX {nex}% não existe; use um de {list(catalog.nex_levels)}."
            )
        )
    if problems:
        raise ProblemsError(problems)


def encounter_problems(demo: DemoContext, body: schemas.Encounter) -> list[Problem]:
    """Every rules problem of an encounter request, with the field path of each.

    ``encounter_problems(demo, body) == []`` before ``encounter_spec``.
    """
    rules = demo.settings.character_rules
    problems = _party_size_problems(demo, len(body.party))
    for index, agent in enumerate(body.party):
        where = f"party[{index}]"
        sheet, grade_problems = to_sheet(agent, rules, where)
        problems += grade_problems
        problems += [
            Problem(field=f"{where}.{field}", message=message)
            for field, message in sheet_field_problems(demo.catalog, demo.settings, sheet)
        ]
    return problems + _threat_problems(demo, body.threats)


def _party_size_problems(demo: DemoContext, size: int) -> list[Problem]:
    largest = max(demo.settings.party_size_weights)
    if size <= largest:
        return []
    return [Problem(field="party", message=f"O grupo tem {size} agentes; o limite é {largest}.")]


def _threat_problems(demo: DemoContext, threats: Sequence[schemas.ThreatPick]) -> list[Problem]:
    selectable = demo.catalog.selectable_threats
    problems = [
        Problem(
            field=f"threats[{index}].id",
            message=f"Ameaça '{pick.id}' não existe no catálogo ativo.",
        )
        for index, pick in enumerate(threats)
        if pick.id not in selectable
    ]
    total = sum(pick.count for pick in threats)
    problems += [
        Problem(field="threats", message=message)
        for message in threat_count_problems(total, demo.settings.max_threats)
    ]
    return problems


def encounter_spec(demo: DemoContext, body: schemas.Encounter) -> EncounterSpec:
    """The simulator's encounter of a request without problems; ProblemsError otherwise.

    ``encounter_spec(demo, body).threat_ids == ("generic_vd_20", "generic_vd_20")``
    """
    problems = encounter_problems(demo, body)
    if problems:
        raise ProblemsError(problems)
    rules = demo.settings.character_rules
    party = tuple(
        build_from_sheet(demo.catalog, demo.settings, to_sheet(agent, rules, "")[0])
        for agent in body.party
    )
    counts: dict[str, int] = {}
    for pick in body.threats:
        counts[pick.id] = counts.get(pick.id, 0) + pick.count
    surprise = None if body.surprise == "none" else Side(body.surprise)
    lineup = threat_lineup(demo.catalog, counts)
    gm_tactics = OPTIMAL if body.gm_tactics >= TACTICS_FEATURE_CAP else body.gm_tactics
    return EncounterSpec(party, lineup, surprise, body.party_tactics, gm_tactics, body.gm_mercy)
