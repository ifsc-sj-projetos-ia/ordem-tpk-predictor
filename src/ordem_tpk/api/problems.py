"""Validation problems as the contract's Portuguese ``problems``, never as a 500.

Pydantic reports shape errors in English; this module only renames each error's location to
a field path (``party[0].attributes.strength``) and its type to a Portuguese sentence. Rules
problems come from ``sheets.legality`` already in Portuguese.
"""

from collections.abc import Mapping, Sequence
from typing import Any

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from ordem_tpk.api.schemas import Problem

# Pydantic error type -> Portuguese sentence; {name} fields come from the error's ctx.
ERROR_MESSAGES: Mapping[str, str] = {
    "missing": "Campo obrigatório.",
    "extra_forbidden": "Campo desconhecido.",
    "int_type": "Deve ser um número inteiro.",
    "int_parsing": "Deve ser um número inteiro.",
    "int_from_float": "Deve ser um número inteiro.",
    "string_type": "Deve ser um texto.",
    "string_too_short": "Não pode ficar vazio.",
    "dict_type": "Deve ser um objeto.",
    "model_type": "Deve ser um objeto.",
    "model_attributes_type": "Deve ser um objeto.",
    "list_type": "Deve ser uma lista.",
    "too_short": "Precisa de pelo menos {min_length} item(ns).",
    "greater_than_equal": "Deve ser pelo menos {ge}.",
    "less_than_equal": "Deve ser no máximo {le}.",
    "literal_error": "Deve ser um de {expected}.",
    "json_invalid": "O corpo da requisição não é um JSON válido.",
}
UNKNOWN_ERROR = "Valor inválido."


class ProblemsError(Exception):
    """Raised by an endpoint whose request is well formed but breaks a rule."""

    def __init__(self, problems: Sequence[Problem]) -> None:
        self.problems = list(problems)
        super().__init__(f"request has problems; expected none, got {self.problems}")


def field_path(location: Sequence[int | str]) -> str:
    """A Pydantic error location as a contract field path, without the leading ``body``.

    >>> field_path(("body", "party", 0, "attributes", "strength"))
    'party[0].attributes.strength'
    """
    path = ""
    for part in location[1:] if location[:1] == ("body",) else location:
        path += f"[{part}]" if isinstance(part, int) else f".{part}"
    return path.lstrip(".")


def translate_error(error: Mapping[str, Any]) -> Problem:
    """One Pydantic error as a Portuguese problem.

    ``translate_error({"type": "missing", "loc": ("body", "nex")}).message == "Campo obrigatório."``
    """
    template = ERROR_MESSAGES.get(str(error.get("type")), UNKNOWN_ERROR)
    return Problem(
        field=field_path(error.get("loc", ())),
        # Pydantic joins a literal's options with an English "or" ("'nex' or 'age'").
        message=template.format(
            **{
                name: str(value).replace(" or ", " ou ")
                for name, value in error.get("ctx", {}).items()
            }
        ),
    )


def problems_response(problems: Sequence[Problem]) -> JSONResponse:
    """The 422 body every endpoint returns for a request it cannot answer."""
    content = {"valid": False, "problems": [problem.model_dump() for problem in problems]}
    return JSONResponse(status_code=422, content=content)


async def request_validation_handler(_: Request, error: Exception) -> JSONResponse:
    """FastAPI handler: shape errors in Portuguese with field paths."""
    errors = error.errors() if isinstance(error, RequestValidationError) else []
    return problems_response([translate_error(item) for item in errors])


async def problems_handler(_: Request, error: Exception) -> JSONResponse:
    """FastAPI handler: rules problems raised as ProblemsError."""
    return problems_response(error.problems if isinstance(error, ProblemsError) else [])
