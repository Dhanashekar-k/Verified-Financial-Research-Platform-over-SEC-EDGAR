"""RFC 9457 problem+json errors (05_data_contracts.md section 5).

Codes: ``invalid_question`` 400, ``invalid_key`` 401, ``rate_limited`` 429 (+ ``Retry-After``),
``spend_cap_reached`` 503, ``internal`` 500 (always with ``request_id``). A stack trace never
reaches a response: the catch-all handler logs it and returns ``internal``.
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

log = logging.getLogger("edgarqa.api")
PROBLEM = "application/problem+json"
TITLES = {
    "invalid_question": "The request is not valid",
    "invalid_key": "The API key is missing or not valid",
    "invalid_invite": "The invite code is not valid",
    "forbidden": "Forbidden",
    "not_found": "Not found",
    "rate_limited": "Too many requests",
    "daily_cap_reached": "Daily question limit reached",
    "spend_cap_reached": "The service has reached its daily budget",
    "busy": "The service is busy",
    "internal": "Something went wrong on our side",
}


class ApiError(Exception):
    def __init__(
        self,
        status: int,
        code: str,
        detail: str,
        *,
        headers: dict[str, str] | None = None,
        extra: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(detail)
        self.status, self.code, self.detail = status, code, detail
        self.headers, self.extra = headers or {}, extra or {}


def request_id_of(request: Request) -> str:
    return str(getattr(request.state, "request_id", ""))


def problem(request: Request, status: int, code: str, detail: str, **more: Any) -> dict[str, Any]:
    return {
        "type": f"https://edgarqa.dev/errors/{code}",
        "title": TITLES.get(code, code),
        "status": status,
        "code": code,
        "detail": detail,
        "request_id": request_id_of(request),
        **more,
    }


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def _api_error(request: Request, exc: ApiError) -> JSONResponse:
        return JSONResponse(
            problem(request, exc.status, exc.code, exc.detail, **exc.extra),
            status_code=exc.status,
            headers=exc.headers,
            media_type=PROBLEM,
        )

    @app.exception_handler(RequestValidationError)
    async def _validation(request: Request, exc: RequestValidationError) -> JSONResponse:
        # Field names only, never the submitted values.
        fields = sorted({".".join(str(p) for p in e["loc"][1:]) for e in exc.errors()})
        detail = "The request body is not valid" + (f" ({', '.join(fields)})." if fields else ".")
        return JSONResponse(
            problem(request, 400, "invalid_question", detail), status_code=400, media_type=PROBLEM
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        code = {404: "not_found", 403: "forbidden"}.get(exc.status_code, "invalid_question")
        return JSONResponse(
            problem(request, exc.status_code, code, TITLES[code]),
            status_code=exc.status_code,
            media_type=PROBLEM,
        )

    @app.exception_handler(Exception)
    async def _internal(request: Request, exc: Exception) -> JSONResponse:
        log.exception("unhandled error", extra={"request_id": request_id_of(request)})
        return JSONResponse(
            problem(request, 500, "internal", "Please try again; the error has been logged."),
            status_code=500,
            media_type=PROBLEM,
        )
