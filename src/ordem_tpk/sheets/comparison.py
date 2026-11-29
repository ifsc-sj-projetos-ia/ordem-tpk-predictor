"""Per-agent stats in two columns: what the rulebook computes and what the simulation uses.

Lets the GM see every manual adjustment next to the number it replaces (RF02.a), with the
note the sheet gives for it, and lists what the sheet declares but the simulator ignores.
"""

from collections.abc import Callable, Mapping
from dataclasses import dataclass

from ordem_tpk.catalog.model import Catalog
from ordem_tpk.rules.agents import AgentBuild, build_agent, rulebook_agent
from ordem_tpk.rules.being import Being
from ordem_tpk.sheets.sheet import FIELD_LABELS, AgentSheet

DAMAGE_TYPE_LABELS: Mapping[str, str] = {
    "ballistic": "balístico",
    "slashing": "corte",
    "impact": "impacto",
    "piercing": "perfuração",
    "fire": "fogo",
    "cold": "frio",
    "electricity": "eletricidade",
    "chemical": "químico",
    "mental": "mental",
    "blood": "Sangue",
    "death": "Morte",
    "knowledge": "Conhecimento",
    "energy": "Energia",
    "fear": "Medo",
}

POWERS_WITHOUT_ADJUSTMENT = "Esta ficha tem poderes que podem mudar PV/Defesa; confira os ajustes."


@dataclass(frozen=True)
class StatRow:
    """One stat of one agent: rulebook value, simulated value and the adjustment's origin."""

    stat: str
    rulebook_value: str
    simulated_value: str
    adjusted: bool
    origin: str


def _signed(value: int) -> str:
    return f"{value:+d}"


def _resistances(being: Being) -> str:
    table = being.defenses.resistances
    if not table:
        return "nenhuma"
    return ", ".join(
        f"{DAMAGE_TYPE_LABELS.get(kind, kind)} {amount}" for kind, amount in sorted(table.items())
    )


# Override field -> how to read that stat off a built agent.
STAT_READERS: Mapping[str, Callable[[Being], str]] = {
    "max_hit_points": lambda being: str(being.max_hit_points),
    "defense": lambda being: str(being.defense),
    "attack_bonus": lambda being: _signed(being.attacks[0].check.bonus),
    "damage_bonus": lambda being: _signed(being.attacks[0].damage[0].bonus),
    "resistances": _resistances,
}


def stat_rows(catalog: Catalog, sheet: AgentSheet, build: AgentBuild) -> list[StatRow]:
    """PV, Defense, attack and damage bonus and resistances, rulebook vs simulation.

    ``[row.stat for row in stat_rows(catalog, sheet, build) if row.adjusted]``
    """
    rulebook = rulebook_agent(build, catalog.nex_levels, catalog.defense_base)
    simulated = build_agent(build, catalog.nex_levels, catalog.defense_base)
    adjusted = set(sheet.overrides.set_fields())
    return [
        StatRow(
            stat=FIELD_LABELS[name],
            rulebook_value=read(rulebook),
            simulated_value=read(simulated),
            adjusted=name in adjusted,
            origin=_origin(sheet, name) if name in adjusted else "regras do livro",
        )
        for name, read in STAT_READERS.items()
    ]


def _origin(sheet: AgentSheet, name: str) -> str:
    note = getattr(sheet.overrides, name).note
    origin = f"ajuste: {FIELD_LABELS[name]}"
    return f"{origin} ({note})" if note else origin


def sheet_notices(sheet: AgentSheet) -> list[str]:
    """What the GM must know about a sheet the simulation does not show (RF02.b, RF02.d).

    ``sheet_notices(sheet_with_powers_and_no_adjustment)[-1] == POWERS_WITHOUT_ADJUSTMENT``
    """
    if not sheet.powers:
        return []
    notices = [f"Não considerado na simulação: {', '.join(sheet.powers)}."]
    if not sheet.overrides.set_fields():
        notices.append(POWERS_WITHOUT_ADJUSTMENT)
    return notices
