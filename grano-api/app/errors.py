"""Formato de error uniforme: {"error": {"code", "message", "details"}}."""

import logging

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from slowapi.errors import RateLimitExceeded
from starlette.exceptions import HTTPException as StarletteHTTPException

log = logging.getLogger("grano")

CODES = {
    400: "bad_request",
    401: "unauthorized",
    403: "forbidden",
    404: "not_found",
    405: "method_not_allowed",
    409: "conflict",
    422: "validation_error",
    429: "rate_limited",
}


def error_body(status: int, message: str, details=None) -> dict:
    return {"error": {"code": CODES.get(status, "error"), "message": message, "details": details}}


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(StarletteHTTPException)
    async def http_error(_: Request, exc: StarletteHTTPException):
        return JSONResponse(
            error_body(exc.status_code, str(exc.detail)), exc.status_code, headers=getattr(exc, "headers", None)
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error(_: Request, exc: RequestValidationError):
        details = [
            {"campo": ".".join(str(p) for p in e["loc"] if p != "body"), "mensaje": e["msg"], "tipo": e["type"]}
            for e in exc.errors()
        ]
        return JSONResponse(error_body(422, "Datos inválidos", jsonable_encoder(details)), 422)

    @app.exception_handler(RateLimitExceeded)
    async def rate_limited(_: Request, exc: RateLimitExceeded):
        return JSONResponse(
            error_body(429, "Demasiadas solicitudes, probá de nuevo en un momento"),
            429,
            headers={"Retry-After": "60"},
        )

    @app.exception_handler(Exception)
    async def unexpected(_: Request, exc: Exception):
        log.exception("Error no controlado", exc_info=exc)
        return JSONResponse({"error": {"code": "internal_error", "message": "Error interno", "details": None}}, 500)
