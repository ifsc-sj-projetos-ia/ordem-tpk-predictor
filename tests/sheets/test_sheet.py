from typing import Any

import pytest

from ordem_tpk.sheets.sheet import (
    Adjustment,
    AgentSheet,
    SheetError,
    SheetOverrides,
    parse_party,
    parse_sheet,
    party_from_yaml,
    party_to_yaml,
    sheet_document,
)

CREATION = {"agility": 2, "strength": 3, "intellect": 1, "presence": 1, "vigor": 2}


def raw_sheet(**changes: Any) -> dict[str, Any]:
    raw: dict[str, Any] = {
        "name": "Ana",
        "class": "combatant",
        "nex": 5,
        "attributes": dict(CREATION),
        "grades": {"melee": "trained"},
        "weapon": "sword",
        "protection": "light",
    }
    raw.update(changes)
    return raw


def problems_of(raw: object) -> list[str]:
    with pytest.raises(SheetError) as caught:
        parse_sheet(raw)
    return caught.value.problems


def test_minimal_sheet_is_read() -> None:
    sheet = parse_sheet(raw_sheet())
    assert sheet == AgentSheet(
        "Ana", "combatant", 5, CREATION, "sword", "light", {"melee": "trained"}
    )


def test_optional_fields_default_to_empty() -> None:
    raw = raw_sheet()
    del raw["grades"], raw["protection"]
    sheet = parse_sheet(raw)
    assert (sheet.protection, sheet.grades, sheet.powers) == (None, {}, ())
    assert sheet.overrides.set_fields() == []


def test_overrides_keep_value_and_note() -> None:
    raw = raw_sheet(
        overrides={
            "max_hit_points": {"value": 34, "note": "Trilha Tropa de Choque: +PV"},
            "defense": 19,
            "resistances": {"value": {"ballistic": 2}},
        },
        powers=["Ataque Especial"],
    )
    sheet = parse_sheet(raw)
    assert sheet.overrides.max_hit_points == Adjustment(34, "Trilha Tropa de Choque: +PV")
    assert sheet.overrides.defense == Adjustment(19)
    assert sheet.overrides.resistances == Adjustment({"ballistic": 2})
    assert sheet.overrides.set_fields() == ["max_hit_points", "defense", "resistances"]
    assert sheet.powers == ("Ataque Especial",)


def test_not_a_mapping_is_rejected() -> None:
    assert "esperava os campos" in problems_of(["Ana"])[0]


def test_missing_and_unknown_fields_are_named_in_portuguese() -> None:
    raw = raw_sheet(color="blue")
    del raw["weapon"]
    problems = problems_of(raw)
    assert "Ficha 'Ana': falta o campo 'weapon' (Arma)." in problems
    assert any("campos desconhecidos ['color']" in problem for problem in problems)


@pytest.mark.parametrize(
    ("field", "value", "expected"),
    [
        ("nex", "dez", "um número inteiro"),
        ("nex", True, "um número inteiro"),
        ("name", "  ", "um texto não vazio"),
        ("attributes", {"agility": "2"}, "atributo: número"),
        ("grades", {"melee": 5}, "perícia: grau"),
        ("powers", "Ataque Especial", "uma lista de textos"),
        ("overrides", ["defense"], "um mapeamento"),
    ],
)
def test_wrong_types_name_field_and_expected_shape(
    field: str, value: object, expected: str
) -> None:
    problems = problems_of(raw_sheet(**{field: value}))
    assert any(f"'{field}'" in problem and expected in problem for problem in problems)


def test_bad_overrides_are_explained() -> None:
    raw = raw_sheet(
        overrides={
            "speed": 9,
            "defense": {"value": "alta"},
            "attack_bonus": {"value": 5, "note": 3},
            "resistances": {"value": {"fire": "muita"}},
        }
    )
    problems = problems_of(raw)
    assert any("ajustes desconhecidos ['speed']" in problem for problem in problems)
    assert any("Defesa" in problem and "número inteiro" in problem for problem in problems)
    assert any("'note'" in problem for problem in problems)
    assert any("tipo de dano: número" in problem for problem in problems)


def test_error_message_is_english_with_the_problems() -> None:
    with pytest.raises(SheetError, match="expected a sheet without problems"):
        parse_sheet(raw_sheet(nex="dez"))


def test_document_round_trips_and_drops_empty_fields() -> None:
    sheet = AgentSheet(
        "Ana",
        "occultist",
        10,
        CREATION,
        "pistol",
        overrides=SheetOverrides(
            attack_bonus=Adjustment(8, "Poder"), resistances=Adjustment({"fire": 5})
        ),
    )
    document = sheet_document(sheet)
    assert "protection" not in document and "powers" not in document
    assert document["overrides"] == {
        "attack_bonus": {"value": 8, "note": "Poder"},
        "resistances": {"value": {"fire": 5}},
    }
    assert parse_sheet(document) == sheet


def test_trail_is_read_and_written_back() -> None:
    sheet = parse_sheet(raw_sheet(nex=10, trail="annihilator"))
    assert sheet.trail == "annihilator"
    assert parse_sheet(sheet_document(sheet)) == sheet
    assert parse_sheet(raw_sheet()).trail is None
    with pytest.raises(SheetError, match="'trail'"):
        parse_sheet(raw_sheet(trail=""))


def test_modifications_are_read_and_written_back() -> None:
    sheet = parse_sheet(raw_sheet(modifications=["accurate", "energetic"]))
    assert sheet.modifications == ("accurate", "energetic")
    assert parse_sheet(sheet_document(sheet)) == sheet
    with pytest.raises(SheetError, match="'modifications'"):
        parse_sheet(raw_sheet(modifications="accurate"))


def test_party_round_trips_through_yaml() -> None:
    party = (parse_sheet(raw_sheet()), parse_sheet(raw_sheet(name="Beto", powers=["Cura"])))
    assert party_from_yaml(party_to_yaml(party)) == party


def test_party_lists_problems_of_every_sheet() -> None:
    with pytest.raises(SheetError) as caught:
        parse_party([raw_sheet(nex="x"), raw_sheet(weapon=None)])
    problems = caught.value.problems
    assert any(problem.startswith("Ficha 1 'Ana'") for problem in problems)
    assert any(problem.startswith("Ficha 2 'Ana'") for problem in problems)


def test_party_rejects_repeated_names() -> None:
    with pytest.raises(SheetError) as caught:
        parse_party([raw_sheet(), raw_sheet()])
    assert caught.value.problems == ["Dois ou mais agentes se chamam 'Ana'; dê um nome a cada um."]


@pytest.mark.parametrize("raw", [[], {"name": "Ana"}, None])
def test_party_must_be_a_non_empty_list(raw: object) -> None:
    with pytest.raises(SheetError, match="lista de fichas"):
        parse_party(raw)


def test_malformed_yaml_is_a_sheet_error() -> None:
    with pytest.raises(SheetError) as caught:
        party_from_yaml("- name: [Ana")
    assert caught.value.problems[0].startswith("O arquivo não é um YAML válido")
