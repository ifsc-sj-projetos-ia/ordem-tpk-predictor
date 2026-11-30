"""Contract sheets (grades as bonuses 0/5/10/15) to and from the adventure sheet format.

``sheets.AgentSheet`` names grades ("trained"); the contract sends the bonus, which reads
better in a form. Rules checks stay in ``sheets.legality``.
"""

from collections.abc import Sequence

from ordem_tpk.api import schemas
from ordem_tpk.api.problems import ProblemsError
from ordem_tpk.api.schemas import Problem
from ordem_tpk.catalog.model import Catalog
from ordem_tpk.dataset.characters import usable_weapons, weapon_strength, wearable_protection
from ordem_tpk.dataset.sampling import EncounterSpec
from ordem_tpk.dataset.settings import CharacterRules, item_limits_at
from ordem_tpk.demo.encounter_form import threat_count_problems, threat_lineup
from ordem_tpk.demo.party_form import ATTACK_GRADES, AgentChoice, suggested_attributes
from ordem_tpk.demo.sources import DemoContext
from ordem_tpk.rules.being import Side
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


def from_choice(
    catalog: Catalog, rules: CharacterRules, choice: AgentChoice, name: str
) -> schemas.AgentSheet:
    """A form agent choice as a contract sheet; its attack skill follows the weapon.

    ``from_choice(catalog, rules, choice, "Agente 1").grades == {"melee": 5}``
    """
    skill = "melee" if catalog.weapons[choice.weapon_name].kind == "melee" else "ranged"
    sheet = AgentSheet(
        name=name,
        class_name=choice.class_name,
        nex=choice.nex,
        attributes=dict(choice.attributes),
        weapon=choice.weapon_name,
        protection=choice.protection_name,
        grades={skill: choice.attack_grade},
    )
    return from_sheet(sheet, rules)


def suggested_sheet(demo: DemoContext, class_name: str, nex: int) -> schemas.AgentSheet:
    """A legal fighter of ``class_name`` at ``nex``: Strength first, its strongest melee weapon.

    Raises ProblemsError for an unknown class or NEX. Built from the same pieces as the
    dataset sampler (suggested attributes, usable weapons within the rank's item limits).
    ``suggested_sheet(demo, "combatant", 10).weapon``
    """
    catalog, settings = demo.catalog, demo.settings
    _require_class_and_nex(catalog, class_name, nex)
    class_rules = catalog.classes[class_name]
    protection = wearable_protection(
        catalog, settings, class_rules, item_limits_at(settings, nex), nex
    )
    worn = (protection.category,) if protection else ()
    weapons = usable_weapons(catalog, settings, class_rules, nex, worn)
    melee = [weapon for weapon in weapons if weapon.kind == "melee"] or weapons
    weapon = max(melee, key=weapon_strength)
    raises = sum(nex >= mark for mark in settings.character_rules.grade_raise_at_nex)
    choice = AgentChoice(
        class_name,
        nex,
        suggested_attributes(
            settings.character_rules,
            nex,
            settings.focus_attribute_by_class.get(class_name, "strength"),
        ),
        weapon.name,
        protection.name if protection else None,
        ATTACK_GRADES[1 + raises],
    )
    return from_choice(catalog, settings.character_rules, choice, "Agente 1")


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
    return EncounterSpec(party, lineup, surprise, body.party_tactics, body.gm_tactics)
