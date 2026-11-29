from dataclasses import replace

from ordem_tpk.sheets.comparison import (
    POWERS_WITHOUT_ADJUSTMENT,
    StatRow,
    sheet_notices,
    stat_rows,
)
from ordem_tpk.sheets.legality import build_from_sheet
from ordem_tpk.sheets.sheet import Adjustment, AgentSheet, SheetOverrides
from tests.tiny_catalog import tiny_catalog, tiny_settings

CATALOG = tiny_catalog()
SETTINGS = tiny_settings()
CREATION = {"agility": 2, "strength": 3, "intellect": 1, "presence": 1, "vigor": 2}
SHEET = AgentSheet("Ana", "combatant", 5, CREATION, "sword", "light", {"melee": "trained"})


def rows_of(sheet: AgentSheet) -> list[StatRow]:
    return stat_rows(CATALOG, sheet, build_from_sheet(CATALOG, SETTINGS, sheet))


def test_without_adjustments_both_columns_match_the_rulebook() -> None:
    rows = rows_of(SHEET)
    assert [(row.stat, row.rulebook_value) for row in rows] == [
        ("PV máximo", "22"),  # 20 + Vigor 2 (rulebook p. 25)
        ("Defesa", "17"),  # 10 + Agility 2 + light 5 (p. 36, p. 62)
        ("Bônus de ataque", "+5"),
        ("Bônus de dano", "+3"),
        ("Resistências", "nenhuma"),
    ]
    assert all(row.simulated_value == row.rulebook_value and not row.adjusted for row in rows)
    assert {row.origin for row in rows} == {"regras do livro"}


def test_adjusted_rows_are_flagged_with_their_origin() -> None:
    overrides = SheetOverrides(
        max_hit_points=Adjustment(30, "Trilha Tropa de Choque: +PV"),
        resistances=Adjustment({"ballistic": 2, "fire": 5}),
    )
    rows = {row.stat: row for row in rows_of(replace(SHEET, overrides=overrides))}
    hit_points = rows["PV máximo"]
    assert (hit_points.rulebook_value, hit_points.simulated_value) == ("22", "30")
    assert hit_points.adjusted
    assert hit_points.origin == "ajuste: PV máximo (Trilha Tropa de Choque: +PV)"
    assert rows["Resistências"].simulated_value == "balístico 2, fogo 5"
    assert rows["Resistências"].origin == "ajuste: Resistências"
    assert not rows["Defesa"].adjusted


def test_sheet_without_powers_has_no_notices() -> None:
    assert sheet_notices(SHEET) == []


def test_powers_are_listed_as_not_simulated() -> None:
    sheet = replace(SHEET, powers=("Ataque Especial", "Ritual Cicatrização"))
    assert sheet_notices(sheet) == [
        "Não considerado na simulação: Ataque Especial, Ritual Cicatrização.",
        POWERS_WITHOUT_ADJUSTMENT,
    ]


def test_powers_with_an_adjustment_skip_the_reminder() -> None:
    sheet = replace(
        SHEET, powers=("Casca Grossa",), overrides=SheetOverrides(defense=Adjustment(19))
    )
    assert sheet_notices(sheet) == ["Não considerado na simulação: Casca Grossa."]
