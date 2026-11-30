"""A sheet's modifications, curses and class powers against the rules (rulebook p. 25-34,
p. 60-62, p. 144-147)."""

from dataclasses import replace
from typing import Any

from ordem_tpk.sheets.gear_legality import gear_categories, modification_problems, power_problems
from ordem_tpk.sheets.legality import build_from_sheet, sheet_field_problems
from ordem_tpk.sheets.sheet import AgentSheet
from tests.project_trails import CATALOG
from tests.tiny_catalog import tiny_settings

ATTRIBUTES = {"agility": 3, "strength": 3, "intellect": 1, "presence": 1, "vigor": 1}


def sheet(nex: int = 99, **fields: Any) -> AgentSheet:
    base: dict[str, Any] = {
        "name": "Ana",
        "class_name": "combatant",
        "nex": nex,
        "attributes": ATTRIBUTES,
        "weapon": "katana",
        "grades": {"melee": "trained"},
    }
    base.update(fields)
    return AgentSheet(**base)


def rule_fields(agent: AgentSheet) -> list[str]:
    # The attribute total is checked elsewhere; these sheets keep the creation attributes.
    problems = sheet_field_problems(CATALOG, tiny_settings(), agent)
    return [field for field, _ in problems if field != "attributes"]


def test_curses_and_powers_build_like_modifications() -> None:
    legal = sheet(
        modifications=("energetic", "vibrant", "defense", "kinetic"),
        protection="heavy",
        powers=("heavy_blow", "heavy_protection", "war_tank", "Sorte"),
    )
    assert rule_fields(legal) == []
    attributes = ATTRIBUTES | {"strength": 5, "vigor": 3}
    build = build_from_sheet(CATALOG, tiny_settings(), replace(legal, attributes=attributes))
    assert [m.mod_id for m in build.weapon_modifications] == ["energetic", "vibrant"]
    assert [m.mod_id for m in build.protection_modifications] == ["kinetic"]
    assert [c.curse_id for c in build.accessory_curses] == ["defense"]
    assert [p.power_id for p in build.class_powers] == [
        "heavy_blow",
        "heavy_protection",
        "war_tank",
    ]
    # Katana I + 2 curses = IV; heavy II + Cinética = IV; accessory I + Defesa = III.
    assert gear_categories(CATALOG, legal, 0) == [4, 4, 3]


def test_modification_problems_name_each_fix() -> None:
    problems = modification_problems(
        CATALOG,
        sheet(nex=25, modifications=("energetic", "energetic", "hollow_point", "armored", "laser")),
    )
    assert "Modificação 'laser' não existe em configs/powers.yaml." in problems
    assert "Modificação 'energetic' repetida; cada uma vale uma vez." in problems
    assert any("agente especial" in problem for problem in problems)
    assert any("'hollow_point' não serve em Katana" in problem for problem in problems)
    assert any("'armored' não serve em nenhuma proteção" in problem for problem in problems)
    light = sheet(protection="light", modifications=("armored",))
    assert any("Proteção leve" in problem for problem in modification_problems(CATALOG, light))


def test_oppressing_curses_cannot_share_an_item() -> None:
    clashing = sheet(modifications=("defense", "additional_effort"))
    assert modification_problems(CATALOG, clashing) == [
        "Um item não junta maldições de elementos opressores (livro p. 144)."
    ]


def test_cursed_items_count_against_the_rank() -> None:
    crowded = sheet(nex=30, modifications=("energetic", "vibrant"))
    assert rule_fields(crowded) == ["weapon"]


def test_class_powers_respect_the_count_and_prerequisites() -> None:
    early = sheet(nex=15, powers=("heavy_blow", "defensive_reflexes", "heavy_blow"))
    problems = power_problems(CATALOG, early)
    assert (
        problems[0]
        == "A ficha tem 3 poderes de classe; no NEX 15% são até 1 (livro p. 25, 29, 33)."
    )
    assert "Poder 'heavy_blow' repetido; cada um vale uma vez." in problems
    unmet = sheet(
        nex=55,
        attributes=ATTRIBUTES | {"strength": 1},
        powers=("war_tank", "sure_shot", "hold_the_trigger", "heavy_weapons"),
    )
    assert power_problems(CATALOG, unmet) == [
        "Poder 'war_tank' exige o poder 'heavy_protection' (livro p. 25-34).",
        "Poder 'sure_shot' exige treino em Pontaria (livro p. 25-34).",
        "Poder 'hold_the_trigger' exige NEX ≥ 60% (livro p. 25-34).",
        "Poder 'heavy_weapons' exige Força ≥ 2 (livro p. 25-34).",
    ]


def test_armamento_pesado_makes_a_machine_gun_legal() -> None:
    gunner = sheet(weapon="machine_gun", grades={"ranged": "trained"})
    assert rule_fields(gunner) == ["weapon"]
    armed = sheet(weapon="machine_gun", grades={"ranged": "trained"}, powers=("heavy_weapons",))
    assert rule_fields(armed) == []
