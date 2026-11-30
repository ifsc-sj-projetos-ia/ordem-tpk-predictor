"""Read configs/sanity.yaml and the first_aid key of configs/rules.yaml into CareRules (pure).

Keys whose value only names what the simulator does (``reduces: sanity``, ``when:
combat_start``...) must say exactly that: a different value is a rule the simulator does not
play, so it fails loudly instead of being ignored.
"""

from collections.abc import Collection, Mapping
from typing import Any

from ordem_tpk.catalog.fields import (
    require_int,
    require_key,
    require_mapping,
    require_number,
    require_str,
)
from ordem_tpk.catalog.rituals import SAVES
from ordem_tpk.rules.being import DisturbingPresence
from ordem_tpk.rules.healing import CareRules, FirstAidRules
from ordem_tpk.rules.sanity import CalmRules, PresenceRules, RitualSanityRules, SanityRules

RITUAL_COST = "ritual_cost"


def parse_care_rules(rules: Mapping[str, Any], sanity_doc: object) -> CareRules:
    """configs/sanity.yaml plus ``first_aid`` of the rules mapping, skills checked against the
    rules' ``skills``.

    ``parse_care_rules(rules_doc, sanity_doc).first_aid.dc == 20``
    """
    skills = require_mapping(require_key(rules, "skills", "rules"), "skills")
    return CareRules(
        sanity=parse_sanity(sanity_doc, skills),
        first_aid=parse_first_aid(require_key(rules, "first_aid", "rules"), skills),
    )


def parse_first_aid(value: object, skills: Collection[str]) -> FirstAidRules:
    """``first_aid:`` (rulebook p. 46, 63).

    ``parse_first_aid(rules_doc["first_aid"], ["medicine"]).no_kit_penalty == -5``
    """
    where = "first_aid"
    fields = require_mapping(value, where)
    _expect(fields, "action", "standard", where)
    penalty = _int(fields, "no_kit_penalty", where)
    if penalty > 0:
        raise ValueError(f"{where}.no_kit_penalty must be an int <= 0, got {penalty!r}")
    return FirstAidRules(
        skill=_skill(fields, "skill", where, skills),
        dc=_int(fields, "dc", where),
        dc_step=_int(fields, "dc_step_per_previous", where),
        sets_hit_points_to=_int(fields, "sets_hit_points_to", where),
        no_kit_penalty=penalty,
    )


def parse_sanity(doc: object, skills: Collection[str]) -> SanityRules:
    """configs/sanity.yaml (rulebook p. 44, 88, 121, 180, 310-311).

    ``parse_sanity(sanity_doc, skills).turns_to_insane == 3``
    """
    root = require_mapping(doc, "sanity")
    mental = _section(root, "mental_damage", "sanity")
    _expect(mental, "reduces", "sanity", "mental_damage")
    _expect(mental, "sanity_floor", 0, "mental_damage")
    traits = _section(root, "creature_traits", "sanity")
    _expect(_section(traits, "paranormal_origin", "creature_traits"), "has_sanity", False, "origin")
    return SanityRules(
        presence=_parse_presence_rules(_section(traits, "disturbing_presence", "creature_traits")),
        turns_to_insane=_parse_insanity(_section(root, "sanity_conditions", "sanity")),
        calm=_parse_calm(_section(root, "calm", "sanity"), skills),
        ritual=_parse_ritual_sanity(_section(root, "ritual_casting", "sanity"), skills),
    )


def _parse_presence_rules(fields: Mapping[str, Any]) -> PresenceRules:
    where = "disturbing_presence"
    _expect(fields, "save_effect", "half", where)
    _expect(fields, "when", "combat_start", where)
    multiple = _section(fields, "multiple_creatures", where)
    _expect(multiple, "use", "highest_challenge_value", f"{where}.multiple_creatures")
    extra = _section(multiple, "extra_damage_per_creature", f"{where}.multiple_creatures")
    save = require_str(require_key(fields, "save", where), f"{where}.save")
    if save not in SAVES:
        raise ValueError(f"{where}.save is {save!r}; expected one of {list(SAVES)}")
    return PresenceRules(
        save=save,
        extra_dice=_int(extra, "dice", f"{where}.extra_damage_per_creature"),
        extra_sides=_int(extra, "sides", f"{where}.extra_damage_per_creature"),
    )


def _parse_insanity(conditions: Mapping[str, Any]) -> int:
    perturbed = _section(conditions, "perturbed", "sanity_conditions")
    _expect(perturbed, "mechanical_effect", "none", "perturbed")
    fraction = require_number(require_key(perturbed, "below_fraction", "perturbed"), "perturbed")
    if not 0 < fraction <= 1:
        raise ValueError(f"perturbed.below_fraction must be in (0, 1], got {fraction!r}")
    insane = _section(conditions, "going_insane", "sanity_conditions")
    _expect(insane, "at_sanity", 0, "going_insane")
    _expect(insane, "insane_effect", "out_of_fight", "going_insane")
    turns = _int(insane, "turns_to_insane", "going_insane")
    if turns < 1:
        raise ValueError(f"going_insane.turns_to_insane must be an int >= 1, got {turns!r}")
    return turns


def _parse_calm(fields: Mapping[str, Any], skills: Collection[str]) -> CalmRules:
    _expect(fields, "requires_trained", True, "calm")
    _expect(fields, "action", "standard", "calm")
    return CalmRules(
        skill=_skill(fields, "skill", "calm", skills),
        dc=_int(fields, "dc", "calm"),
        dc_step=_int(fields, "dc_step_per_previous", "calm"),
        sets_sanity_to=_int(fields, "sets_sanity_to", "calm"),
    )


def _parse_ritual_sanity(fields: Mapping[str, Any], skills: Collection[str]) -> RitualSanityRules:
    non_fear = _section(fields, "non_fear", "ritual_casting")
    where = "ritual_casting.non_fear"
    _expect(non_fear, "dc_add", RITUAL_COST, where)
    _expect(non_fear, "on_fail_lose_sanity", RITUAL_COST, where)
    permanent = _section(non_fear, "permanent_loss", where)
    # ``fear`` is not read: no Fear ritual is ever cast, creatures being immune (p. 180).
    return RitualSanityRules(
        skill=_skill(non_fear, "test", where, skills),
        dc_base=_int(non_fear, "dc_base", where),
        permanent_fail_by=_int(permanent, "fail_by_at_least", f"{where}.permanent_loss"),
        permanent_loss=_int(permanent, "sanity", f"{where}.permanent_loss"),
    )


def parse_disturbing_presence(
    fields: Mapping[str, Any], where: str, challenge_value: int
) -> DisturbingPresence | None:
    """A stat block's optional ``disturbing_presence`` (rulebook p. 180); None without one.

    ``parse_disturbing_presence({"disturbing_presence": {"dc": 15, "mental_damage":
    {"dice": 3, "sides": 6}, "immune_from_nex": 30}}, "flesh_aberration", 40).dc == 15``
    """
    if fields.get("disturbing_presence") is None:
        return None
    where = f"{where}.disturbing_presence"
    presence = require_mapping(fields["disturbing_presence"], where)
    damage = _section(presence, "mental_damage", where)
    immune = require_key(presence, "immune_from_nex", where)
    return DisturbingPresence(
        dc=_int(presence, "dc", where),
        dice=_int(damage, "dice", f"{where}.mental_damage"),
        sides=_int(damage, "sides", f"{where}.mental_damage"),
        immune_from_nex=None if immune is None else require_int(immune, f"{where}.immune"),
        challenge_value=challenge_value,
    )


def _section(fields: Mapping[str, Any], key: str, where: str) -> Mapping[str, Any]:
    return require_mapping(require_key(fields, key, where), f"{where}.{key}")


def _int(fields: Mapping[str, Any], key: str, where: str) -> int:
    return require_int(require_key(fields, key, where), f"{where}.{key}")


def _skill(fields: Mapping[str, Any], key: str, where: str, skills: Collection[str]) -> str:
    skill = require_str(require_key(fields, key, where), f"{where}.{key}")
    if skill not in skills:
        raise ValueError(f"{where}.{key} names skill {skill!r}; expected one of {sorted(skills)}")
    return skill


def _expect(fields: Mapping[str, Any], key: str, expected: object, where: str) -> None:
    value = require_key(fields, key, where)
    if value != expected or type(value) is not type(expected):
        raise ValueError(f"{where}.{key} is {value!r}; the simulator plays {expected!r}")
