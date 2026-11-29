"""Headless smoke test of the Streamlit adapter: it renders, validates and runs Monte Carlo."""

from pathlib import Path

from streamlit.testing.v1 import AppTest

APP = Path(__file__).parents[1] / "app" / "streamlit_app.py"
TIMEOUT_SECONDS = 60


def test_app_asks_for_threats_first() -> None:
    app = AppTest.from_file(str(APP), default_timeout=TIMEOUT_SECONDS).run()
    assert not app.exception
    assert "Adicione pelo menos uma ameaça." in [warning.value for warning in app.warning]


def test_app_assesses_and_simulates_an_encounter() -> None:
    app = AppTest.from_file(str(APP), default_timeout=TIMEOUT_SECONDS).run()
    picker = app.multiselect[0]
    picker.select(picker.options[0]).run()
    assert not app.exception
    assert not app.warning
    assert "Livro p. 177 (VD/NEX)" in [metric.label for metric in app.metric]
    app.button[0].click().run()
    assert not app.exception
    assert "simulações em" in app.caption[-1].value
