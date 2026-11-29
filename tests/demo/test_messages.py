import pytest

from ordem_tpk.demo.messages import (
    DISAGREEMENT_THRESHOLD,
    LIMITATIONS,
    OUTSIDE_TRAINING_NOTICE,
    VERDICT_BANDS_TEXT,
    book_disagreement,
    death_frequency_text,
    limitation_effects,
    limitations_notice,
    model_disagreement,
    monte_carlo_leads,
    monte_carlo_text,
    per_hundred,
    rate_with_interval,
    rulebook_sum_text,
    tpk_frequency_text,
    verdict_for,
    wilson_interval,
)

FORBIDDEN = (
    "seguro",
    "segura",
    "ninguém vai morrer",
    "ninguém morre",
    "OOD",
    "out-of-distribution",
)


@pytest.mark.parametrize(
    ("p_tpk", "name"),
    [
        (0.0, "calm"),
        (0.0499, "calm"),
        (0.05, "tense"),
        (0.1499, "tense"),
        (0.15, "dangerous"),
        (0.35, "dangerous"),
        (0.3501, "deadly"),
        (1.0, "deadly"),
    ],
)
def test_verdict_bands(p_tpk: float, name: str) -> None:
    assert verdict_for(p_tpk).name == name


def test_verdict_carries_text_and_color() -> None:
    verdict = verdict_for(0.5)
    assert (verdict.label, verdict.color) == ("Mortal", "red")
    assert "acima de 35%" in verdict.band
    assert "5%" in VERDICT_BANDS_TEXT
    assert "35%" in VERDICT_BANDS_TEXT


def test_per_hundred_rounds_halves_up() -> None:
    assert [per_hundred(p) for p in (0.0, 0.004, 0.125, 0.994, 1.0)] == [0, 0, 13, 99, 100]


def test_frequencies_are_natural() -> None:
    assert tpk_frequency_text(0.12) == "Em 100 combates assim, a party inteira cai em cerca de 12."
    assert death_frequency_text(0.3).endswith("pelo menos um agente morre em cerca de 30.")


def test_zero_frequency_is_not_a_promise() -> None:
    assert tpk_frequency_text(0.0).endswith("em menos de 1.")


def test_wilson_matches_known_values() -> None:
    low, high = wilson_interval(120, 1000)
    assert low == pytest.approx(0.1012, abs=1e-4)
    assert high == pytest.approx(0.1417, abs=1e-4)


def test_wilson_stays_inside_unit_interval() -> None:
    low, high = wilson_interval(0, 1000)
    assert low == 0.0
    assert 0.0 < high < 0.01
    assert wilson_interval(10, 10)[1] == 1.0


@pytest.mark.parametrize(("successes", "trials"), [(1, 0), (-1, 10), (11, 10)])
def test_wilson_rejects_impossible_counts(successes: int, trials: int) -> None:
    with pytest.raises(ValueError, match="need trials >= 1"):
        wilson_interval(successes, trials)


def test_rate_with_interval() -> None:
    assert rate_with_interval(0.0, 1000) == "0,0% (0,0–0,4%)"


def test_monte_carlo_text_has_interval_and_n() -> None:
    assert monte_carlo_text(0.12, 1000) == "12,0% (10,1–14,2%), 1.000 simulações"


def test_limitations_notice_lists_every_mechanic() -> None:
    notice = limitations_notice()
    assert notice.startswith("Estimativa do simulador de combate. Não considera rituais, ")
    assert notice.endswith(" nem habilidades especiais das criaturas.")
    assert all(limitation.summary in notice for limitation in LIMITATIONS)


def test_limitations_notice_with_one_item() -> None:
    assert limitations_notice(LIMITATIONS[:1]).endswith("Não considera rituais.")


def test_every_limitation_states_a_direction() -> None:
    effects = limitation_effects()
    assert len(effects) == len(LIMITATIONS) == 6
    assert effects[0].startswith("Rituais: ")
    assert all("tende" in effect for effect in effects)


def test_book_balanced_but_deadly_is_flagged() -> None:
    sentence = book_disagreement("balanced", 0.5)
    assert sentence is not None
    assert sentence.startswith('O livro chama este encontro de "Equilibrado"')
    assert "50,0%" in sentence


def test_book_hard_but_calm_is_flagged() -> None:
    sentence = book_disagreement("very_hard", 0.01)
    assert sentence is not None
    assert '"Muito difícil"' in sentence


@pytest.mark.parametrize(
    ("category", "p_tpk"), [("easy", 0.1), ("balanced", 0.14), ("hard", 0.05), ("hard", 0.9)]
)
def test_book_and_verdict_that_agree_pass(category: str, p_tpk: float) -> None:
    assert book_disagreement(category, p_tpk) is None


def test_book_unknown_category_raises() -> None:
    with pytest.raises(ValueError, match="unknown balance category 'brutal'"):
        book_disagreement("brutal", 0.5)


def test_model_disagreement_threshold() -> None:
    assert DISAGREEMENT_THRESHOLD == 0.10
    assert model_disagreement(0.20, 0.29) is None
    sentence = model_disagreement(0.10, 0.30)
    assert sentence is not None
    assert "20,0 p.p." in sentence
    assert "limite de 10 p.p." in sentence
    assert model_disagreement(0.10, 0.30, threshold=0.25) is None


def test_monte_carlo_leads_without_model_or_on_disagreement() -> None:
    assert monte_carlo_leads(None, None)
    assert monte_carlo_leads(None, 0.2)
    assert not monte_carlo_leads(0.2, None)
    assert not monte_carlo_leads(0.2, 0.25)
    assert monte_carlo_leads(0.1, 0.3)


def test_outside_training_notice_wording() -> None:
    # RF02.f: the plain-language term, never the jargon.
    assert "fora do que o modelo viu no treino" in OUTSIDE_TRAINING_NOTICE
    assert "Monte Carlo" in OUTSIDE_TRAINING_NOTICE


def test_rulebook_sum_shows_the_division() -> None:
    assert rulebook_sum_text(80, 60) == (
        "Livro p. 177: soma do VD das ameaças ÷ soma do NEX dos agentes = 80 ÷ 60 = 1,33."
    )
    with pytest.raises(ValueError, match="nex_sum must be > 0"):
        rulebook_sum_text(80, 0)


def all_texts() -> list[str]:
    return [
        OUTSIDE_TRAINING_NOTICE,
        VERDICT_BANDS_TEXT,
        limitations_notice(),
        *limitation_effects(),
        *(verdict_for(p).label for p in (0.0, 0.1, 0.2, 0.5)),
        *(verdict_for(p).band for p in (0.0, 0.1, 0.2, 0.5)),
        tpk_frequency_text(0.0),
        death_frequency_text(0.0),
        str(book_disagreement("hard", 0.0)),
        str(book_disagreement("easy", 0.9)),
        str(model_disagreement(0.0, 0.5)),
    ]


def test_language_never_promises_safety() -> None:
    # RF01.j: estimates only; no "safe encounter", no "nobody will die".
    for text in all_texts():
        lowered = text.lower()
        assert not [word for word in FORBIDDEN if word.lower() in lowered], text
