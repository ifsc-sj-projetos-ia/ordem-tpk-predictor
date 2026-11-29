"""Server adapter: load the repo's files and serve the API and interface with uvicorn.

Run with ``make serve`` or ``uv run python -m ordem_tpk.api``; opens on 127.0.0.1:8000.
"""

import os

# Before scikit-learn loads: every request thread gets one OpenMP thread, like the predictor.
os.environ["OMP_NUM_THREADS"] = "1"

from pathlib import Path  # noqa: E402

import uvicorn  # noqa: E402

from ordem_tpk.api.app import create_app  # noqa: E402
from ordem_tpk.api.context import load_api_context  # noqa: E402
from ordem_tpk.demo.risk import RiskPredictor  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[3]
HOST, PORT = "127.0.0.1", 8000


def load_tpk_predictor(path: Path) -> RiskPredictor:
    from ordem_tpk.model.predictor import TpkPredictor  # noqa: PLC0415

    return TpkPredictor.load(path)


def main() -> None:
    context = load_api_context(REPO_ROOT, load_tpk_predictor)
    print(f"Catálogo ativo: {context.demo.source.description}")
    if context.predictor.notice:
        print(context.predictor.notice)
    print(f"Abra http://{HOST}:{PORT} no navegador (Ctrl+C encerra).")
    uvicorn.run(create_app(context), host=HOST, port=PORT, log_level="warning")


if __name__ == "__main__":
    main()
