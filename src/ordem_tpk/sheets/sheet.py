"""The adventure sheet format (YAML): one agent as the GM writes it, read with Portuguese errors.

A sheet names config ids (class, weapon, protection, grade names) and may carry manual
adjustments, each with a note, for what the simulator does not model (powers, origin, track).
Parsing checks only the shape; ``sheets.legality`` checks the rules.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

import yaml

SHEET_FIELDS = (
    "name",
    "class",
    "nex",
    "attributes",
    "grades",
    "weapon",
    "protection",
    "overrides",
    "powers",
    "trail",
    "modifications",
)
REQUIRED_FIELDS = ("name", "class", "nex", "attributes", "weapon")
OVERRIDE_FIELDS = ("max_hit_points", "defense", "attack_bonus", "damage_bonus", "resistances")

FIELD_LABELS: Mapping[str, str] = {
    "name": "Nome",
    "class": "Classe",
    "nex": "NEX",
    "attributes": "Atributos",
    "grades": "Graus de perícia",
    "weapon": "Arma",
    "protection": "Proteção",
    "overrides": "Ajustes manuais",
    "powers": "Poderes e rituais",
    "trail": "Trilha",
    "modifications": "Modificações e maldições",
    "max_hit_points": "PV máximo",
    "defense": "Defesa",
    "attack_bonus": "Bônus de ataque",
    "damage_bonus": "Bônus de dano",
    "resistances": "Resistências",
}


@dataclass(frozen=True)
class Adjustment[T]:
    """A manual value and the GM's note on where it comes from (e.g. a track power)."""

    value: T
    note: str = ""


@dataclass(frozen=True)
class SheetOverrides:
    """The sheet's manual adjustments; None keeps the rulebook formula."""

    max_hit_points: Adjustment[int] | None = None
    defense: Adjustment[int] | None = None
    attack_bonus: Adjustment[int] | None = None
    damage_bonus: Adjustment[int] | None = None
    resistances: Adjustment[Mapping[str, int]] | None = None

    def set_fields(self) -> list[str]:
        """Names of the adjustments the sheet sets, in OVERRIDE_FIELDS order.

        >>> SheetOverrides(defense=Adjustment(20)).set_fields()
        ['defense']
        """
        return [name for name in OVERRIDE_FIELDS if getattr(self, name) is not None]


@dataclass(frozen=True)
class AgentSheet:
    """One agent's sheet by config names; ``grades`` maps combat skill to grade name."""

    name: str
    class_name: str
    nex: int
    attributes: Mapping[str, int]
    weapon: str
    protection: str | None = None
    grades: Mapping[str, str] = field(default_factory=dict)
    overrides: SheetOverrides = field(default_factory=SheetOverrides)
    # Powers, rituals and reactions the sheet declares; the class powers of configs/powers.yaml
    # among them are simulated and checked, the rest only declared.
    powers: tuple[str, ...] = ()
    # The class trail id (configs/trails.yaml), from NEX 10; None = no trail.
    trail: str | None = None
    # Weapon and protection modifications and curses and accessory curses, by config id
    # (configs/powers.yaml); each goes on the item it names in applies_to.
    modifications: tuple[str, ...] = ()


class SheetError(ValueError):
    """A sheet or party file the GM must fix; ``problems`` are Portuguese, one per fix."""

    def __init__(self, where: str, problems: Sequence[str]) -> None:
        self.problems = list(problems)
        super().__init__(
            f"{where} is invalid; expected a sheet without problems, got {self.problems}"
        )


class _FieldReader:
    """Reads typed fields from one raw mapping, collecting a Portuguese problem per bad field."""

    def __init__(self, raw: Mapping[str, Any], where: str) -> None:
        self.raw = raw
        self.where = where
        self.problems: list[str] = []

    def complain(self, key: str, expected: str) -> None:
        shown = FIELD_LABELS.get(key, key)
        self.problems.append(
            f"{self.where}: o campo '{key}' ({shown}) deve ser {expected}; "
            f"veio {self.raw.get(key)!r}."
        )

    def text(self, key: str) -> str:
        value = self.raw.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
        self.complain(key, "um texto não vazio")
        return ""

    def integer(self, key: str) -> int:
        value = self.raw.get(key)
        if isinstance(value, int) and _is_int(value):
            return value
        self.complain(key, "um número inteiro")
        return 0

    def mapping(self, key: str, value_ok: Any, expected: str) -> dict[str, Any]:
        value = self.raw.get(key, {})
        if isinstance(value, dict) and all(
            isinstance(name, str) and value_ok(item) for name, item in value.items()
        ):
            return dict(value)
        self.complain(key, expected)
        return {}

    def text_list(self, key: str) -> tuple[str, ...]:
        value = self.raw.get(key, [])
        if isinstance(value, list) and all(isinstance(item, str) for item in value):
            return tuple(value)
        self.complain(key, "uma lista de textos")
        return ()


def _is_int(value: object) -> bool:
    # YAML reads "yes" as True, and bool is an int subclass; a sheet number is never a bool.
    return isinstance(value, int) and not isinstance(value, bool)


def parse_sheet(raw: object, where: str = "Ficha") -> AgentSheet:
    """An AgentSheet from one parsed YAML mapping; SheetError listing every shape problem.

    ``parse_sheet({"name": "Ana", "class": "combatant", "nex": 5, ...}).class_name``
    """
    if not isinstance(raw, dict):
        expected = ", ".join(REQUIRED_FIELDS)
        raise SheetError(where, [f"{where}: esperava os campos {expected}; veio {raw!r}."])
    reader = _FieldReader(raw, f"{where} '{raw.get('name', '?')}'")
    reader.problems += _field_name_problems(raw, reader.where)
    sheet = AgentSheet(
        name=reader.text("name"),
        class_name=reader.text("class"),
        nex=reader.integer("nex"),
        attributes=reader.mapping("attributes", _is_int, "um mapeamento atributo: número"),
        weapon=reader.text("weapon"),
        protection=reader.text("protection") if raw.get("protection") is not None else None,
        grades=reader.mapping("grades", lambda item: isinstance(item, str), "perícia: grau"),
        overrides=_parse_overrides(raw.get("overrides", {}), reader),
        powers=reader.text_list("powers"),
        trail=reader.text("trail") if raw.get("trail") is not None else None,
        modifications=reader.text_list("modifications"),
    )
    if reader.problems:
        raise SheetError(where, reader.problems)
    return sheet


def _field_name_problems(raw: Mapping[str, Any], where: str) -> list[str]:
    missing = [key for key in REQUIRED_FIELDS if key not in raw]
    unknown = sorted(str(key) for key in raw if key not in SHEET_FIELDS)
    problems = [f"{where}: falta o campo '{key}' ({FIELD_LABELS[key]})." for key in missing]
    if unknown:
        problems.append(
            f"{where}: campos desconhecidos {unknown}; os campos válidos são {list(SHEET_FIELDS)}."
        )
    return problems


def _parse_overrides(raw: object, sheet_reader: _FieldReader) -> SheetOverrides:
    where = f"{sheet_reader.where}, ajustes"
    if not isinstance(raw, dict):
        sheet_reader.complain("overrides", f"um mapeamento com campos de {list(OVERRIDE_FIELDS)}")
        return SheetOverrides()
    unknown = sorted(str(key) for key in raw if key not in OVERRIDE_FIELDS)
    if unknown:
        sheet_reader.problems.append(
            f"{where}: ajustes desconhecidos {unknown}; use {list(OVERRIDE_FIELDS)}."
        )
    adjustments = {
        key: _parse_adjustment(raw[key], key, where, sheet_reader.problems)
        for key in OVERRIDE_FIELDS
        if key in raw
    }
    return SheetOverrides(**adjustments)


def _parse_adjustment(raw: object, key: str, where: str, problems: list[str]) -> Adjustment[Any]:
    # A bare value is accepted too: "defense: 20" reads as an adjustment without a note.
    entry = raw if isinstance(raw, dict) else {"value": raw}
    reader = _FieldReader(entry, f"{where} '{key}' ({FIELD_LABELS[key]})")
    value: Any
    if key == "resistances":
        value = reader.mapping("value", _is_int, "um mapeamento tipo de dano: número")
    else:
        value = reader.integer("value")
    note = entry.get("note", "")
    if not isinstance(note, str):
        reader.complain("note", "um texto")
    problems += reader.problems
    return Adjustment(value, note if isinstance(note, str) else "")


def sheet_document(sheet: AgentSheet) -> dict[str, Any]:
    """The YAML-ready mapping of a sheet; empty optional fields are left out.

    ``parse_sheet(sheet_document(sheet)) == sheet``
    """
    document: dict[str, Any] = {
        "name": sheet.name,
        "class": sheet.class_name,
        "nex": sheet.nex,
        "attributes": dict(sheet.attributes),
        "grades": dict(sheet.grades),
        "weapon": sheet.weapon,
        "protection": sheet.protection,
        "overrides": _overrides_document(sheet.overrides),
        "powers": list(sheet.powers),
        "trail": sheet.trail,
        "modifications": list(sheet.modifications),
    }
    return {key: value for key, value in document.items() if value not in ({}, [], None)}


def _overrides_document(overrides: SheetOverrides) -> dict[str, Any]:
    document: dict[str, Any] = {}
    for name in overrides.set_fields():
        adjustment: Adjustment[Any] = getattr(overrides, name)
        value = adjustment.value
        document[name] = {"value": dict(value) if isinstance(value, Mapping) else value}
        if adjustment.note:
            document[name]["note"] = adjustment.note
    return document


def parse_party(raw: object) -> tuple[AgentSheet, ...]:
    """Every sheet of a party document (a YAML list of sheets); SheetError lists all problems.

    ``parse_party([{"name": "Ana", ...}, {"name": "Beto", ...}])[1].name == "Beto"``
    """
    if not isinstance(raw, list) or not raw:
        raise SheetError("party", [f"A party deve ser uma lista de fichas; veio {raw!r}."])
    sheets: list[AgentSheet] = []
    problems: list[str] = []
    for number, entry in enumerate(raw, start=1):
        try:
            sheets.append(parse_sheet(entry, f"Ficha {number}"))
        except SheetError as error:
            problems += error.problems
    problems += _duplicate_name_problems(sheets)
    if problems:
        raise SheetError("party", problems)
    return tuple(sheets)


def _duplicate_name_problems(sheets: Sequence[AgentSheet]) -> list[str]:
    names = [sheet.name for sheet in sheets]
    repeated = sorted({name for name in names if names.count(name) > 1})
    return [f"Dois ou mais agentes se chamam '{name}'; dê um nome a cada um." for name in repeated]


def party_from_yaml(text: str) -> tuple[AgentSheet, ...]:
    """Read a party file's text; malformed YAML is a SheetError like any other problem.

    ``party_from_yaml(Path("minha_party.yaml").read_text())``
    """
    try:
        raw = yaml.safe_load(text)
    except yaml.YAMLError as error:
        raise SheetError("party", [f"O arquivo não é um YAML válido: {error}"]) from error
    return parse_party(raw)


def party_to_yaml(sheets: Sequence[AgentSheet]) -> str:
    """The text of a party file, readable back by ``party_from_yaml``.

    ``party_from_yaml(party_to_yaml(sheets)) == tuple(sheets)``
    """
    documents = [sheet_document(sheet) for sheet in sheets]
    return yaml.safe_dump(documents, allow_unicode=True, sort_keys=False)
