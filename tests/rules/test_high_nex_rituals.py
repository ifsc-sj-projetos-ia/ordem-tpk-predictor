"""A NEX 99 occultist against a Kerberos-like threat: strong Fortitude, weak Will, Blood."""

from pathlib import Path
from random import Random

import yaml

from ordem_tpk.catalog.rituals import parse_ritual_rules
from ordem_tpk.rules.being import Attack, Being, CheckBonus, Side
from ordem_tpk.rules.combat import run_combat
from ordem_tpk.rules.damage import DamageComponent, DamageDefenses
from ordem_tpk.rules.powers import DamageRitual, Powers

POWERS = Path(__file__).parents[2] / "configs" / "powers.yaml"
# The ritual list before forms, Will rituals and the element relation.
FORTITUDE_ONLY = ("electrocution", "flay", "boil_blood", "energy_burst")
ROUNDS, SEEDS, HUGE = 5, 40, 10**6
BITE = Attack("bite", 1, CheckBonus(1, 0), (DamageComponent(1, 4, 0, "blood"),))


def kerberos_like() -> Being:
    # Kerberos stat block (VD 340): Fort 5d20+25, Ref 4d20+20, Will 3d20+15, RD 20 to
    # ballistic/impact/piercing/blood, vulnerable to Death, Blood element.
    defenses = DamageDefenses(
        resistances={"ballistic": 20, "impact": 20, "piercing": 20, "blood": 20},
        vulnerabilities=frozenset({"death"}),
    )
    return Being(
        "kerberos", Side.THREATS, 46, HUGE, (BITE,), CheckBonus(4, 15), CheckBonus(5, 25),
        defenses, reflexes=CheckBonus(4, 20), will=CheckBonus(3, 15), element="blood",
    )  # fmt: skip


def caster(rituals: tuple[DamageRitual, ...]) -> Being:
    # NEX 99, Presence 5: PE limit 20 and ritual DC 35 (rulebook p. 121).
    powers = Powers(max_effort_points=200, effort_limit=20, rituals=rituals, ritual_dc=35)
    save = CheckBonus(1, 0)
    return Being(
        "occultist", Side.PARTY, 20, HUGE, (BITE,), save, save, reflexes=save, will=save,
        powers=powers,
    )  # fmt: skip


def damage_per_round(rituals: tuple[DamageRitual, ...]) -> float:
    dealt = 0
    for seed in range(SEEDS):
        target = kerberos_like()
        # A standing ally keeps Deflagracao de Energia out, as in a real party.
        party = [caster(rituals), caster(())]
        run_combat(Random(seed), party, [target], max_rounds=ROUNDS)
        dealt += HUGE - target.hit_points
    return dealt / (SEEDS * ROUNDS)


def test_will_rituals_and_forms_multiply_damage_on_a_fortitude_wall() -> None:
    rituals = parse_ritual_rules(yaml.safe_load(POWERS.read_text(encoding="utf-8"))).rituals
    today = tuple(r for r in rituals if r.ritual_id in FORTITUDE_ONLY and r.form == "basic")
    before, after = damage_per_round(today), damage_per_round(rituals)
    # Inexistir discente: 112.5 on a failed Will (~86%) vs ~5 from Fortitude rituals; the
    # ally's bite never passes RD 20, so all the damage is the occultist's.
    assert after > 5 * before
    assert after > 80
