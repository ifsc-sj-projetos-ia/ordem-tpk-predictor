from ordem_tpk.presentation.rulebook import band_anchors, disagreement, rulebook_arithmetic


def test_arithmetic_is_written_out() -> None:
    assert rulebook_arithmetic(80.0, 60.0, 80 / 60) == "VD 80 ÷ NEX 60 = 1,33"


def test_anchors_name_the_three_bands() -> None:
    anchors = band_anchors({"easy": 0.5, "balanced": 1.0, "hard": 1.5})
    assert anchors == "Fácil 0,5 · Equilibrado 1,0 · Difícil 1,5"


def test_gentle_band_with_deadly_risk_is_flagged() -> None:
    assert disagreement("balanced", 0.85) == (
        "O livro chama de Equilibrado, mas o grupo inteiro cai em cerca de 85 em 100 combates."
    )


def test_harsh_band_with_calm_risk_is_flagged() -> None:
    assert disagreement("very_hard", 0.01) == (
        "O livro chama de Muito difícil, mas o grupo inteiro cai em só cerca de 1 em 100 combates."
    )


def test_agreement_says_nothing() -> None:
    assert disagreement("easy", 0.0) is None
    assert disagreement("hard", 0.99) is None
