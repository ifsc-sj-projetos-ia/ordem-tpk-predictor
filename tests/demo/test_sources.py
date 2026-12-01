from pathlib import Path

from ordem_tpk.demo.files import load_demo_context
from ordem_tpk.demo.sources import catalog_source

ROOT = Path(__file__).parents[2]


class FakeFileSystem:
    """Answers ``exists`` from a fixed set of paths instead of the disk."""

    def __init__(self, present: set[Path]) -> None:
        self._present = present

    def exists(self, path: Path) -> bool:
        return path in self._present


def test_real_catalog_wins_when_present() -> None:
    root = Path("/repo")
    source = catalog_source(root, FakeFileSystem({root / "livro/creatures.yaml"}).exists)
    assert source.is_real
    assert source.threats_path == root / "livro/creatures.yaml"
    assert "real" in source.description


def test_generic_catalog_otherwise() -> None:
    source = catalog_source(Path("/repo"), FakeFileSystem(set()).exists)
    assert not source.is_real
    assert source.threats_path == Path("/repo/configs/generic_threats.yaml")
    assert source.rules_path == Path("/repo/configs/rules.yaml")
    assert "genérico" in source.description


def test_generic_context_loads_with_display_names() -> None:
    context = load_demo_context(catalog_source(ROOT, FakeFileSystem(set()).exists))
    assert context.display_names["generic_vd_10"] == "Ameaça genérica VD 10"
    assert set(context.display_names) == set(context.catalog.sampleable_threats)
    assert "unarmed" in context.settings.excluded_weapons


def test_each_catalog_has_its_own_model_and_reports() -> None:
    root = Path("/repo")
    real = catalog_source(root, FakeFileSystem({root / "livro/creatures.yaml"}).exists)
    generic = catalog_source(root, FakeFileSystem(set()).exists)
    assert real.model_path == root / "models/tpk_predictor.joblib"
    assert generic.model_path == root / "models/tpk_predictor_generic.joblib"
    assert real.other_model_path == generic.model_path
    assert generic.other_model_path == real.model_path
    assert real.reports_path == root / "reports"
    assert generic.reports_path == root / "reports/generic"
    assert real.train_command == "make data reference train"
    assert generic.train_command == "make demo-model"
