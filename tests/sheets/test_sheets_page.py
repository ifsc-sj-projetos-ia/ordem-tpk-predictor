"""Headless smoke test of the sheets and scenarios page: matrix, sheets and their errors."""

from pathlib import Path

from streamlit.testing.v1 import AppTest

PAGE = Path(__file__).parents[2] / "app" / "pages" / "2_Fichas_e_cenarios.py"
TIMEOUT_SECONDS = 120


def open_page() -> AppTest:
    return AppTest.from_file(str(PAGE), default_timeout=TIMEOUT_SECONDS).run()


def test_page_shows_matrix_and_a_legal_preset_party() -> None:
    app = open_page()
    assert not app.exception
    assert not app.error
    assert app.dataframe  # the matrix and the per-agent stat tables
    labels = [metric.label for metric in app.metric]
    assert "Livro p. 177 (soma de VD ÷ soma de NEX)" in labels


def test_broken_yaml_is_explained_in_portuguese() -> None:
    app = open_page()
    app.text_area[0].input("- name: [Ana").run()
    assert not app.exception
    assert app.error[0].value.startswith("O arquivo não é um YAML válido")


def test_illegal_sheet_names_the_field_to_fix() -> None:
    app = open_page()
    text = str(app.text_area[0].value).replace("nex: 5", "nex: 12", 1)
    app.text_area[0].input(text).run()
    assert not app.exception
    assert any("NEX 12% não existe" in error.value for error in app.error)


def test_presentation_mode_hides_the_editor() -> None:
    app = open_page()
    app.toggle[0].set_value(True).run()
    assert not app.exception
    assert not app.text_area
