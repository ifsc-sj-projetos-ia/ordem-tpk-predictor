"""Loading the repo's files into a context, and serving the built interface at /."""

import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from ordem_tpk.api.app import create_app
from ordem_tpk.api.context import load_api_context
from ordem_tpk.api.problems import translate_error
from ordem_tpk.demo.risk import RiskPredictor
from tests.api.fixtures import FixedPredictor, api_context, client

ROOT = Path(__file__).parents[2]


def load_fake(path: Path) -> RiskPredictor:
    return FixedPredictor(0.3)


@pytest.fixture
def generic_repo(tmp_path: Path) -> Path:
    """A repo copy without livro/, models or reports: the machine before training."""
    shutil.copytree(ROOT / "configs", tmp_path / "configs")
    return tmp_path


def test_generic_catalog_without_any_model_runs_on_monte_carlo(generic_repo: Path) -> None:
    context = load_api_context(generic_repo, load_fake)
    assert not context.demo.source.is_real
    assert context.predictor.predictor is None
    assert context.metrics is None
    assert context.experiments is None
    assert context.script.encounters
    assert context.threat_tags["generic_vd_10"] == ("generic", None)
    body = TestClient(create_app(context)).get("/api/presentation").json()
    assert body["source"] == "generic"
    assert "scoreboard" not in body


def test_real_catalog_model_is_not_used_on_the_generic_catalog(generic_repo: Path) -> None:
    # Regression: the real catalog's model said 16.5% where Monte Carlo said 69.6%.
    (generic_repo / "models").mkdir()
    (generic_repo / "models/tpk_predictor.joblib").write_bytes(b"")
    context = load_api_context(generic_repo, load_fake)
    assert context.predictor.predictor is None
    assert "outro catálogo" in (context.predictor.notice or "")


def test_generic_model_and_report_load_when_trained(generic_repo: Path) -> None:
    (generic_repo / "models").mkdir()
    (generic_repo / "models/tpk_predictor_generic.joblib").write_bytes(b"")
    reports = generic_repo / "reports/generic"
    reports.mkdir(parents=True)
    (reports / "metrics.json").write_text('{"test_encounters": 3}', encoding="utf-8")
    (reports / "experiments").mkdir()
    (reports / "experiments/summary.json").write_text('{"learning_curve": []}', encoding="utf-8")
    context = load_api_context(generic_repo, load_fake)
    assert context.predictor.predictor is not None
    assert context.metrics == {"test_encounters": 3}
    assert context.experiments == {"learning_curve": []}


def test_without_a_build_the_root_says_how_to_build(tmp_path: Path) -> None:
    page = client(web_dist=tmp_path / "dist").get("/")
    assert page.status_code == 200
    assert "make web-build" in page.text


def test_built_interface_is_served_with_spa_fallback(tmp_path: Path) -> None:
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<div id=root></div>", encoding="utf-8")
    (dist / "assets/app.js").write_text("console.log(1)", encoding="utf-8")
    web = TestClient(create_app(api_context(web_dist=dist)))
    assert web.get("/").text == "<div id=root></div>"
    assert web.get("/assets/app.js").text == "console.log(1)"
    # A reload on a client-side route gets the app, which then routes itself.
    assert web.get("/apresentacao").text == "<div id=root></div>"
    assert web.get("/api/catalog").json()["source"] == "generic"
    assert web.get("/api/nao-existe").status_code == 404


def test_art_is_served_from_its_source_before_a_rebuild(tmp_path: Path) -> None:
    art = tmp_path / "art"
    (art / "agents").mkdir(parents=True)
    (art / "agents/ana.webp").write_bytes(b"RIFF-source")
    web = client(web_dist=tmp_path / "dist", art_dir=art)
    assert web.get("/art/agents/ana.webp").content == b"RIFF-source"


def test_built_art_wins_over_its_source(tmp_path: Path) -> None:
    dist, art = tmp_path / "dist", tmp_path / "art"
    (dist / "art/agents").mkdir(parents=True)
    (dist / "index.html").write_text("<div id=root></div>", encoding="utf-8")
    (dist / "art/agents/ana.webp").write_bytes(b"RIFF-built")
    (art / "agents").mkdir(parents=True)
    (art / "agents/ana.webp").write_bytes(b"RIFF-source")
    web = client(web_dist=dist, art_dir=art)
    assert web.get("/art/agents/ana.webp").content == b"RIFF-built"


def test_unknown_validation_error_still_reads_in_portuguese() -> None:
    problem = translate_error({"type": "uuid_parsing", "loc": ("query", "id")})
    assert (problem.field, problem.message) == ("query.id", "Valor inválido.")
