"""Small preset documents shared by the preset and matrix tests."""

from typing import Any

CREATION = {"agility": 2, "strength": 3, "intellect": 1, "presence": 1, "vigor": 2}
SHEET_DOC: dict[str, Any] = {
    "name": "Ana",
    "class": "combatant",
    "nex": 5,
    "attributes": CREATION,
    "weapon": "sword",
    "grades": {"melee": "trained"},
}


def party_doc(preset_id: str = "solo", agents: Any = None) -> dict[str, Any]:
    """A one-agent party preset entry."""
    return {"id": preset_id, "label": "Solo, NEX 5%", "agents": agents or [SHEET_DOC]}


def scenario_doc(**changes: Any) -> dict[str, Any]:
    """A two-zombie scenario entry, with a caiman as its real version."""
    doc: dict[str, Any] = {
        "id": "pack",
        "label": "Matilha",
        "description": "Dois zumbis.",
        "threats": {"generic": {"zombie": 2}, "real": {"caiman": 1}},
    }
    doc.update(changes)
    return doc
