"""The FastAPI app: the docs/api.md endpoints under /api and the built interface at /.

``create_app(context)`` takes everything already loaded, so tests pass a tiny catalog and a
fake predictor and the server passes the real files (``ordem_tpk.api.__main__``).
"""

from typing import Annotated

from fastapi import APIRouter, Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException
from starlette.responses import Response
from starlette.types import Scope

from ordem_tpk.api import answers, encounter_sweep, model_report, schemas, views
from ordem_tpk.api.context import ApiContext
from ordem_tpk.api.problems import ProblemsError, problems_handler, request_validation_handler
from ordem_tpk.api.random_encounter import random_encounter
from ordem_tpk.api.sheets import encounter_problems, encounter_spec, suggested_sheet

MISSING_WEB = (
    "<!doctype html><html lang='pt-BR'><meta charset='utf-8'><title>Preditor de TPK</title>"
    "<p>A interface ainda não foi construída. Rode <code>make web-build</code> e recarregue "
    "esta página; a API já responde em <a href='/docs'>/docs</a>.</p></html>"
)


class SinglePageApp(StaticFiles):
    """web/dist with every unknown path answered by index.html, so a client-side route
    survives a reload; /api paths keep their 404."""

    async def get_response(self, path: str, scope: Scope) -> Response:
        try:
            return await super().get_response(path, scope)
        except HTTPException as error:
            if error.status_code != 404 or path.startswith("api"):  # noqa: PLR2004 - HTTP status
                raise
            return await super().get_response("index.html", scope)


def context_of(request: Request) -> ApiContext:
    """FastAPI dependency: the context ``create_app`` was given."""
    context: ApiContext = request.app.state.context
    return context


Context = Annotated[ApiContext, Depends(context_of)]


def create_app(context: ApiContext) -> FastAPI:
    """The app over ``context``.

    ``TestClient(create_app(context)).get("/api/catalog").json()["source"]``
    """
    app = FastAPI(title="Preditor de TPK")
    app.state.context = context
    app.add_exception_handler(RequestValidationError, request_validation_handler)
    app.add_exception_handler(ProblemsError, problems_handler)
    app.include_router(router)
    # Before a rebuild web/dist has no art/; serve it from its source so `make serve` shows it.
    if not (context.web_dist / "art").is_dir() and context.art_dir.is_dir():
        app.mount("/art", StaticFiles(directory=context.art_dir), name="art")
    if (context.web_dist / "index.html").exists():
        app.mount("/", SinglePageApp(directory=context.web_dist, html=True), name="web")
    else:
        app.add_api_route("/", lambda: HTMLResponse(MISSING_WEB), include_in_schema=False)
    return app


router = APIRouter(prefix="/api")


@router.get("/catalog", response_model_exclude_none=True)
def catalog(context: Context) -> schemas.CatalogView:
    return views.catalog_view(context)


@router.post("/agents/suggest", response_model_exclude_none=True, response_model_by_alias=True)
def suggest(body: schemas.SuggestRequest, context: Context) -> schemas.AgentSheet:
    return suggested_sheet(context.demo, body.class_name, body.nex)


@router.post("/encounter/predict", response_model_exclude_none=True)
def predict(body: schemas.Encounter, context: Context) -> schemas.Prediction:
    problems = encounter_problems(context.demo, body)
    if problems:
        return schemas.Prediction(valid=False, problems=problems)
    return answers.predict(context, encounter_spec(context.demo, body))


@router.post("/encounter/simulate", response_model_exclude_none=True)
def simulate(body: schemas.SimulationRequest, context: Context) -> schemas.Simulation:
    spec = encounter_spec(context.demo, body)
    return answers.simulate(context, spec, body.n, body.seed, [a.name for a in body.party])


@router.post("/encounter/sweep", response_model_exclude_none=True)
def sweep(body: schemas.SweepRequest, context: Context) -> schemas.Sweep:
    spec = encounter_spec(context.demo, body)
    return encounter_sweep.sweep(context, spec, body.vary)


@router.post("/encounter/random", response_model_exclude_none=True, response_model_by_alias=True)
def random(context: Context, body: schemas.RandomRequest | None = None) -> schemas.RandomEncounter:
    return random_encounter(context, body or schemas.RandomRequest())


@router.get("/model", response_model_exclude_none=True)
def model(context: Context) -> schemas.ModelView:
    return model_report.model_view(context.metrics, context.experiments)


@router.get("/presets", response_model_exclude_none=True)
def presets(context: Context) -> schemas.Presets:
    return views.presets_view(context)
