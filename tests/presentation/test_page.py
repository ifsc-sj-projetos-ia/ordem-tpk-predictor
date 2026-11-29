"""Headless walk through the presentation page: every step renders, in order, with no error."""

from pathlib import Path

from streamlit.testing.v1 import AppTest
from streamlit.testing.v1.element_tree import Button

PAGE = Path(__file__).parents[2] / "app" / "pages" / "1_Apresentacao.py"
TIMEOUT_SECONDS = 60
STEP_COUNT = 19


def html_bodies(app: AppTest) -> str:
    return " ".join(element.proto.body for element in app.get("html"))


def button(app: AppTest, key: str) -> Button:
    return next(element for element in app.button if element.key == key)


def test_presenter_walks_every_step_and_restarts() -> None:
    app = AppTest.from_file(str(PAGE), default_timeout=TIMEOUT_SECONDS).run()
    assert not app.exception
    assert "Passo 1 de 19" in html_bodies(app)
    assert button(app, "previous").disabled
    for step in range(2, STEP_COUNT + 1):
        app = button(app, "next").click().run()
        assert not app.exception
        assert f"Passo {step} de {STEP_COUNT}" in html_bodies(app)
    assert "Modelo treinado contra a regra do livro" in html_bodies(app)
    assert button(app, "next").disabled
    app = button(app, "restart").click().run()
    assert "Passo 1 de 19" in html_bodies(app)


def test_previous_goes_back_one_step() -> None:
    app = AppTest.from_file(str(PAGE), default_timeout=TIMEOUT_SECONDS).run()
    app = button(app, "next").click().run()
    app = button(app, "previous").click().run()
    assert "Passo 1 de 19" in html_bodies(app)
