"""Write ThreatSpecs back as creatures-schema documents, the inverse of ``parse_threats``."""

from collections.abc import Sequence
from typing import Any

from ordem_tpk.rules.being import Attack, CheckBonus, DisturbingPresence
from ordem_tpk.rules.damage import DamageComponent
from ordem_tpk.rules.threats import ThreatSpec


def creatures_document(entries: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """Wrap creature entries under the top-level ``creatures`` key.

    ``creatures_document([threat_document(spec, "Generic VD 20", "generic")])``
    """
    return {"creatures": list(entries)}


def threat_document(spec: ThreatSpec, display_name: str, category: str) -> dict[str, Any]:
    """One creature entry that ``parse_threat`` reads back into ``spec``.

    ``threat_document(spec, "Generic VD 20", "generic")["defense"] == spec.defense``
    """
    presence = spec.disturbing_presence
    extra = {} if presence is None else {"disturbing_presence": _presence_document(presence)}
    return extra | {
        "id": spec.threat_id,
        "display_name": display_name,
        "challenge_value": spec.challenge_value,
        "category": category,
        "initiative": _check_document(spec.initiative),
        "defense": spec.defense,
        "saves": {
            "fortitude": _check_document(spec.fortitude),
            "reflexes": _check_document(spec.reflexes),
            "will": _check_document(spec.will),
        },
        "hit_points": spec.hit_points,
        "resistances": dict(spec.defenses.resistances),
        "vulnerabilities": sorted(spec.defenses.vulnerabilities),
        "immunities": sorted(spec.defenses.immunities),
        "attacks": [_attack_document(attack) for attack in spec.attacks],
    }


def _presence_document(presence: DisturbingPresence) -> dict[str, Any]:
    return {
        "dc": presence.dc,
        "mental_damage": {"dice": presence.dice, "sides": presence.sides},
        "immune_from_nex": presence.immune_from_nex,
    }


def _check_document(check: CheckBonus) -> dict[str, int]:
    return {"dice": check.dice, "bonus": check.bonus}


def _attack_document(attack: Attack) -> dict[str, Any]:
    return {
        "name": attack.name,
        "kind": "melee" if attack.melee else "ranged",
        "count": attack.count,
        "test": _check_document(attack.check),
        "damage": [_damage_document(part) for part in attack.damage],
        "critical": {"threat_range": attack.threat_range, "multiplier": attack.multiplier},
    }


def _damage_document(part: DamageComponent) -> dict[str, Any]:
    return {"dice": part.dice, "sides": part.sides, "bonus": part.bonus, "type": part.damage_type}
