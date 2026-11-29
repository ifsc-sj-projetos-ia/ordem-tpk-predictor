import pytest

from ordem_tpk.sheets.training_region import (
    OUT_OF_TRAINING_HEADLINE,
    OutOfRange,
    out_of_training_lines,
    outside_training,
    parse_training_maxima,
    parse_training_region,
    quantile,
    region_document,
    training_maxima,
    training_region,
)

REGION = {"threat_count": (1.0, 7.0), "party_defense_mean": (11.0, 19.0)}


@pytest.mark.parametrize(
    ("fraction", "expected"), [(0.0, 1.0), (0.5, 2.5), (1.0, 4.0), (1 / 3, 2.0)]
)
def test_quantile_interpolates_like_numpy(fraction: float, expected: float) -> None:
    assert quantile([4.0, 1.0, 3.0, 2.0], fraction) == pytest.approx(expected)


@pytest.mark.parametrize(("values", "fraction"), [([], 0.5), ([1.0], 1.5)])
def test_quantile_rejects_bad_input(values: list[float], fraction: float) -> None:
    with pytest.raises(ValueError, match="fraction in"):
        quantile(values, fraction)


def test_region_trims_the_tails() -> None:
    counts = [float(value) for value in range(1, 202)]  # 1..201
    region = training_region({"threat_count": counts}, (0.005, 0.995))
    assert region["threat_count"] == pytest.approx((2.0, 200.0))


def test_document_round_trips() -> None:
    document = region_document(REGION, (0.005, 0.995), "encounters.parquet")
    assert document["source"] == "encounters.parquet"
    assert document["quantiles"] == [0.005, 0.995]
    assert parse_training_region(document) == REGION
    assert "maxima" not in document


def test_maxima_round_trip_untrimmed() -> None:
    maxima = training_maxima({"threat_count": [1.0, 10.0, 3.0]})
    document = region_document(REGION, (0.005, 0.995), "encounters.parquet", maxima)
    assert parse_training_maxima(document) == {"threat_count": 10.0}


@pytest.mark.parametrize("document", [None, {"bounds": {}}, {"maxima": {"threat_count": "10"}}])
def test_malformed_maxima_are_rejected(document: object) -> None:
    with pytest.raises(ValueError, match="'maxima' mapping"):
        parse_training_maxima(document)


@pytest.mark.parametrize(
    ("document", "message"),
    [
        (None, "'bounds' mapping"),
        ({"bounds": []}, "'bounds' mapping"),
        ({"bounds": {"threat_count": {"low": "1"}}}, "low: number"),
        ({"bounds": {"threat_count": 3}}, "low: number"),
        ({"bounds": {"threat_count": {"low": 9, "high": 2}}}, "low <= high"),
    ],
)
def test_malformed_documents_are_rejected(document: object, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        parse_training_region(document)


def test_inside_the_region_is_not_flagged() -> None:
    assert outside_training({"threat_count": 7.0, "party_defense_mean": 11.0}, REGION) == []


def test_outside_features_are_reported_with_their_bounds() -> None:
    features = {"threat_count": 9.0, "party_defense_mean": 10.5, "nex_mean": 99.0}
    assert outside_training(features, REGION) == [
        OutOfRange("threat_count", 9.0, 1.0, 7.0),
        OutOfRange("party_defense_mean", 10.5, 11.0, 19.0),
    ]


def test_lines_are_plain_portuguese() -> None:
    lines = out_of_training_lines(
        [OutOfRange("threat_count", 9.0, 1.0, 7.0), OutOfRange("party_defense_mean", 10.5, 11, 19)]
    )
    assert lines == [
        "Número de ameaças: 9 (no treino: de 1 a 7)",
        "Defesa média do grupo: 10,5 (no treino: de 11 a 19)",
    ]


def test_headline_uses_the_required_term_and_never_ood() -> None:
    assert "fora do que o modelo viu no treino" in OUT_OF_TRAINING_HEADLINE.lower()
    assert "Monte Carlo" in OUT_OF_TRAINING_HEADLINE
    assert "OOD" not in OUT_OF_TRAINING_HEADLINE
    assert "distribution" not in OUT_OF_TRAINING_HEADLINE
