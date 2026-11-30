"""The project's configs/trails.yaml, parsed once for the tests that play trails."""

from pathlib import Path

import yaml

from ordem_tpk.catalog.trails import parse_trails
from ordem_tpk.rules.trails import Trail

_TEXT = (Path(__file__).parents[1] / "configs" / "trails.yaml").read_text(encoding="utf-8")
TRAILS = parse_trails(yaml.safe_load(_TEXT))


def trail(class_name: str, trail_id: str) -> Trail:
    """One project trail: ``trail("combatant", "annihilator").powers[0].power_id``."""
    return TRAILS[class_name][trail_id]
