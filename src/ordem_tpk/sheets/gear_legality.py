"""A sheet's modifications, curses and class powers: what they are and the rules they break.

Ids come from configs/powers.yaml. Modifications and curses go on the weapon, the protection
or the one cursed accessory (rulebook p. 60-62, 144-147); class powers count against the
picks the NEX allows and need their prerequisites (p. 25-26, 29-30, 33-34).
"""

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass

from ordem_tpk.catalog.model import Catalog
from ordem_tpk.demo.labels import ATTRIBUTE_LABELS, PROTECTION_LABELS, SKILL_LABELS, WEAPON_LABELS
from ordem_tpk.demo.labels import label as pt_label
from ordem_tpk.rules.agents import (
    ProtectionModification,
    WeaponModification,
    modified_item_categories,
    weapon_modification_fits,
)
from ordem_tpk.rules.curses import AccessoryCurse, curses_clash, item_category
from ordem_tpk.rules.trails import ClassPower
from ordem_tpk.sheets.sheet import AgentSheet

UNTRAINED = "untrained"


@dataclass(frozen=True)
class SheetGear:
    """The sheet's modification ids split by the item they go on; ``unknown`` names none."""

    weapon: tuple[WeaponModification, ...] = ()
    protection: tuple[ProtectionModification, ...] = ()
    accessory: tuple[AccessoryCurse, ...] = ()
    unknown: tuple[str, ...] = ()


def sheet_gear(catalog: Catalog, sheet: AgentSheet) -> SheetGear:
    """The sheet's ``modifications`` looked up in the catalog, in the sheet's order.

    ``sheet_gear(catalog, sheet).weapon`` -> the weapon's modifications and curses.
    """
    ids = sheet.modifications
    return SheetGear(
        tuple(catalog.weapon_modifications[i] for i in ids if i in catalog.weapon_modifications),
        tuple(
            catalog.protection_modifications[i]
            for i in ids
            if i in catalog.protection_modifications
        ),
        tuple(catalog.accessory_curses[i] for i in ids if i in catalog.accessory_curses),
        tuple(i for i in ids if not _known(catalog, i)),
    )


def _known(catalog: Catalog, mod_id: str) -> bool:
    maps = (
        catalog.weapon_modifications,
        catalog.protection_modifications,
        catalog.accessory_curses,
    )
    return any(mod_id in known for known in maps)


def modification_problems(catalog: Catalog, sheet: AgentSheet) -> list[str]:
    """Unknown, repeated, misplaced or too early modifications and curses, in Portuguese.

    ``modification_problems(catalog, sheet_with_energetic_at_nex_25)``
    -> ``["Itens amaldiçoados só a partir de agente especial (NEX ≥ 30%, livro p. 144)."]``
    """
    gear = sheet_gear(catalog, sheet)
    problems = [f"Modificação '{name}' não existe em configs/powers.yaml." for name in gear.unknown]
    repeated = sorted(name for name, count in Counter(sheet.modifications).items() if count > 1)
    problems += [f"Modificação '{name}' repetida; cada uma vale uma vez." for name in repeated]
    per_item: list[list[str | None]] = [
        [mod.element for mod in gear.weapon],
        [mod.element for mod in gear.protection],
        [curse.element for curse in gear.accessory],
    ]
    rules = catalog.curse_rules
    if any(any(item) for item in per_item) and not rules.allowed_at(sheet.nex):
        problems.append(
            f"Itens amaldiçoados só a partir de agente especial (NEX ≥ {rules.from_nex}%, "
            "livro p. 144)."
        )
    problems += _placement_problems(catalog, sheet, gear)
    if any(curses_clash(item, rules.oppresses) for item in per_item):
        problems.append("Um item não junta maldições de elementos opressores (livro p. 144).")
    return problems


def _placement_problems(catalog: Catalog, sheet: AgentSheet, gear: SheetGear) -> list[str]:
    weapon = catalog.weapons.get(sheet.weapon)
    misfit = [m.mod_id for m in gear.weapon if weapon and not weapon_modification_fits(m, weapon)]
    problems = [
        f"'{mod_id}' não serve em {pt_label(WEAPON_LABELS, sheet.weapon)} (livro p. 60)."
        for mod_id in misfit
    ]
    protection = sheet.protection
    for mod in gear.protection:
        if protection not in mod.applies_to:
            shown = pt_label(PROTECTION_LABELS, protection) if protection else "nenhuma proteção"
            problems.append(f"'{mod.mod_id}' não serve em {shown} (livro p. 62).")
    return problems


def gear_categories(catalog: Catalog, sheet: AgentSheet, reduction: int) -> list[int]:
    """Item categories of the sheet's weapon, protection and accessory,
    each raised by its modifications and curses; ``reduction`` lowers the favorite weapon.

    ``gear_categories(catalog, katana_with_energetic, 0) == [3]``
    """
    gear = sheet_gear(catalog, sheet)
    weapon = catalog.weapons.get(sheet.weapon)
    protection = catalog.protections.get(sheet.protection or "")
    fitting = [m for m in gear.weapon if weapon and weapon_modification_fits(m, weapon)]
    # The ammunition item stays out, as the sheet check always had it (presets count on it).
    categories = [modified_item_categories(weapon, fitting, reduction)[0]] if weapon else []
    if protection:
        categories.append(item_category(protection.category, gear.protection))
    if gear.accessory:
        categories.append(item_category(catalog.curse_rules.accessory_category, gear.accessory))
    return categories


def sheet_class_powers(catalog: Catalog, sheet: AgentSheet) -> tuple[ClassPower, ...]:
    """The sheet's powers that are class powers of its class in the config, in sheet order;
    other names stay declared only.

    ``sheet_class_powers(catalog, sheet)`` -> (heavy_blow,) for ``powers: [heavy_blow, Sorte]``
    """
    by_id = {power.power_id: power for power in catalog.class_powers.get(sheet.class_name, ())}
    return tuple(by_id[name] for name in sheet.powers if name in by_id)


def power_problems(catalog: Catalog, sheet: AgentSheet) -> list[str]:
    """Too many class powers for the NEX, repeated ones, or missing prerequisites.

    ``power_problems(catalog, nex_15_sheet_with_two_powers)``
    -> ``["A ficha tem 2 poderes de classe; no NEX 15% são até 1 (livro p. 25, 29, 33)."]``
    """
    powers = sheet_class_powers(catalog, sheet)
    picks = sum(sheet.nex >= mark for mark in catalog.class_power_picks)
    problems = []
    if len(powers) > picks:
        problems.append(
            f"A ficha tem {len(powers)} poderes de classe; no NEX {sheet.nex}% são até {picks} "
            "(livro p. 25, 29, 33)."
        )
    names = [power.power_id for power in powers]
    repeated = sorted({name for name in names if names.count(name) > 1})
    problems += [f"Poder '{name}' repetido; cada um vale uma vez." for name in repeated]
    return problems + _prerequisite_problems(sheet, powers, names)


def _prerequisite_problems(
    sheet: AgentSheet, powers: Sequence[ClassPower], names: Sequence[str]
) -> list[str]:
    trained = [skill for skill, grade in sheet.grades.items() if grade != UNTRAINED]
    return [
        f"Poder '{power.power_id}' exige {_requirements(power)} (livro p. 25-34)."
        for power in powers
        if not power.allowed(sheet.nex, sheet.attributes, trained, names)
    ]


def _requirements(power: ClassPower) -> str:
    needs = [f"NEX ≥ {power.from_nex}%"] if power.from_nex else []
    needs += [f"{pt_label(ATTRIBUTE_LABELS, n)} ≥ {low}" for n, low in power.min_attributes.items()]
    needs += [f"treino em {pt_label(SKILL_LABELS, skill)}" for skill in power.trained]
    needs += [f"o poder '{name}'" for name in power.requires]
    return ", ".join(needs)
