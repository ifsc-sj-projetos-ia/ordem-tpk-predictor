from ordem_tpk.demo.party_form import AgentChoice, build_from_choice
from ordem_tpk.presentation.cards import Card, agent_card, threat_cards
from tests.tiny_catalog import CHARACTER_RULES, tiny_catalog

CATALOG = tiny_catalog()
CREATION = {"agility": 2, "strength": 3, "intellect": 1, "presence": 1, "vigor": 2}


def test_agent_card_shows_simulated_hit_points_and_defense() -> None:
    choice = AgentChoice("combatant", 5, CREATION, "sword", "light", "trained")
    build = build_from_choice(CATALOG, CHARACTER_RULES, choice, "agent1")
    # PV 20 + Vigor 2 at NEX 5%; Defesa 10 + Agilidade 2 + proteção leve 5.
    assert agent_card(CATALOG, build) == Card(
        "Combatente · NEX 5%", ("PV 22 · Defesa 17", "Espada + proteção leve")
    )


def test_agent_card_without_protection_shows_only_the_weapon() -> None:
    choice = AgentChoice("occultist", 5, CREATION, "spear", None, "trained")
    build = build_from_choice(CATALOG, CHARACTER_RULES, choice, "agent1")
    assert agent_card(CATALOG, build).lines[1] == "Lança"


def test_threat_cards_show_count_name_and_vd_only() -> None:
    cards = threat_cards(CATALOG, (("zombie", 2), ("caiman", 1)), {"zombie": "Zumbi"})
    assert cards == [Card("2× Zumbi", ("VD 20",)), Card("1× caiman", ("VD 40",))]
