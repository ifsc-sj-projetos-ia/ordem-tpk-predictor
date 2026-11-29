"""Headless smoke test of the Streamlit adapter: it renders, validates and runs Monte Carlo."""

from pathlib import Path

from streamlit.testing.v1 import AppTest

APP = Path(__file__).parents[1] / "app" / "streamlit_app.py"
TIMEOUT_SECONDS = 60


def test_app_asks_for_threats_first() -> None:
    app = AppTest.from_file(str(APP), default_timeout=TIMEOUT_SECONDS).run()
    assert not app.exception
    assert "Adicione pelo menos uma ameaça." in [warning.value for warning in app.warning]


def run_with_first_threat() -> AppTest:
    app = AppTest.from_file(str(APP), default_timeout=TIMEOUT_SECONDS).run()
    picker = app.multiselect[0]
    picker.select(picker.options[0]).run()
    return app


def confirm_with_monte_carlo(app: AppTest) -> None:
    # With a model file, Monte Carlo waits for the button; without one it runs at once.
    if app.button:
        app.button[0].click().run()


def test_app_assesses_and_simulates_an_encounter() -> None:
    app = run_with_first_threat()
    assert not app.exception
    assert not app.warning
    assert "Livro p. 177 (VD/NEX)" in [metric.label for metric in app.metric]
    confirm_with_monte_carlo(app)
    assert not app.exception
    captions = [caption.value for caption in app.caption]
    assert any("simulações em" in caption for caption in captions)
    assert any("1.000 simulações" in caption for caption in captions)
    assert any("Não considera rituais" in info.value for info in app.info)


def test_app_flags_nex_outside_training_and_leads_with_monte_carlo() -> None:
    app = run_with_first_threat()
    app.selectbox(key="nex_1").set_value(99).run()
    assert not app.exception
    assert any("fora do que o modelo viu no treino" in w.value for w in app.warning)
    labels = [metric.label for metric in app.metric]
    assert "P(TPK) — simulação Monte Carlo" in labels
    assert not any("modelo" in label for label in labels)


def test_app_never_offers_untrained_combatant() -> None:
    app = AppTest.from_file(str(APP), default_timeout=TIMEOUT_SECONDS).run()
    app.selectbox(key="class_1").set_value("combatant").run()
    assert app.selectbox(key="grade_1_combatant").options == ["Treinado", "Veterano", "Expert"]
    app.selectbox(key="class_1").set_value("specialist").run()
    assert "Leigo" in app.selectbox(key="grade_1_specialist").options
