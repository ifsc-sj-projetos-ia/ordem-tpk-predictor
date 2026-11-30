import pytest

from ordem_tpk.sheets.approximated_threats import parse_approximated_threats


def test_ids_come_from_a_reason_mapping_or_a_list_under_either_key() -> None:
    doc = {
        "calculator_only_threats": {"nidere": "regenerates 50 HP per turn"},
        "approximated_threats": ["kerberos"],
    }
    assert parse_approximated_threats(doc) == {"nidere", "kerberos"}


def test_a_config_without_the_list_approximates_nothing() -> None:
    assert parse_approximated_threats({"excluded_threats": {"bee_swarm": "no attacks"}}) == set()


@pytest.mark.parametrize("listed", ["nidere", [3], {7: "reason"}])
def test_a_malformed_list_is_named(listed: object) -> None:
    with pytest.raises(ValueError, match="approximated_threats must map"):
        parse_approximated_threats({"approximated_threats": listed})


def test_a_non_mapping_config_is_rejected() -> None:
    with pytest.raises(ValueError, match="must be a mapping"):
        parse_approximated_threats(["nidere"])
