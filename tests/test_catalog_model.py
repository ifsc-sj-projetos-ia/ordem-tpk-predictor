from ordem_tpk.catalog.model import Catalog
from ordem_tpk.rules.being import CheckBonus
from ordem_tpk.rules.damage import DamageDefenses
from ordem_tpk.rules.threats import ThreatSpec


def make_threat(threat_id: str) -> ThreatSpec:
    save = CheckBonus(1, 0)
    return ThreatSpec(
        threat_id, 20, 15, 30, save, save, (), DamageDefenses(), reflexes=save, will=save
    )


def test_sampleable_threats_skip_excluded_ids() -> None:
    catalog = Catalog(
        nex_levels=(5, 10),
        classes={},
        weapons={},
        protections={},
        threats={"zombie": make_threat("zombie"), "swarm": make_threat("swarm")},
        excluded_threats=frozenset({"swarm"}),
        encounter_balance={"easy": 0.5, "balanced": 1.0, "hard": 1.5},
    )
    assert list(catalog.sampleable_threats) == ["zombie"]
