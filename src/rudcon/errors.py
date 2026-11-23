"""How failures reach the screen.

Every error the API returns has the same shape, so the screens can always show it:

    {"error": {"code": "cap_reached", "message": "...", "retry": false,
               "action": {"label": "Open Models", "to": "/models"}}}

`message` is plain words for the Author: what failed, and what to do next. `retry` says
whether trying again can help. `action`, when present, points to the screen that fixes it
(docs/SPEC.md, section 9).
"""

from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from rudcon import request_id

log = logging.getLogger("rudcon.errors")


def error_body(
    code: str, message: str, *, retry: bool = False, action: tuple[str, str] | None = None
) -> dict:
    error: dict = {"code": code, "message": message, "retry": retry}
    if action:
        error["action"] = {"label": action[0], "to": action[1]}
    return {"error": error}


class RudconError(Exception):
    """A failure Rudcon can explain. Subclasses set the defaults."""

    status = 400
    code = "error"
    retry = False
    action: tuple[str, str] | None = None

    def __init__(
        self,
        message: str,
        *,
        code: str | None = None,
        status: int | None = None,
        retry: bool | None = None,
        action: tuple[str, str] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        if code is not None:
            self.code = code
        if status is not None:
            self.status = status
        if retry is not None:
            self.retry = retry
        if action is not None:
            self.action = action

    def body(self) -> dict:
        return error_body(self.code, self.message, retry=self.retry, action=self.action)


def _rudcon_error(_request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, RudconError)
    if exc.status >= 500:
        log.error("%s: %s", exc.code, exc.message)
    return JSONResponse(exc.body(), status_code=exc.status)


def _http_error(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, StarletteHTTPException)
    path = request.url.path
    if exc.status_code == 404:
        body = error_body("not_found", f"There is nothing at {path}.")
    elif exc.status_code == 405:
        body = error_body("method_not_allowed", f"{request.method} is not possible on {path}.")
    else:
        detail = exc.detail if isinstance(exc.detail, str) else "The request failed."
        body = error_body(f"http_{exc.status_code}", detail)
    return JSONResponse(body, status_code=exc.status_code, headers=exc.headers)


def _invalid_input(_request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, RequestValidationError)
    problems = []
    for problem in exc.errors()[:5]:
        where = ".".join(str(part) for part in problem.get("loc", ())[1:]) or "the request"
        problems.append(f"{where}: {problem.get('msg', 'not valid')}")
    message = "What was sent is not valid. " + "; ".join(problems) + "."
    return JSONResponse(error_body("invalid_input", message), status_code=422)


def install(app: FastAPI, *, log_file: str) -> None:
    """Answer every failure in the shape above. `log_file` is named in the message for
    failures nobody foresaw, so the Author knows where the details are."""

    def unexpected(request: Request, exc: Exception) -> JSONResponse:
        log.error("unexpected error on %s %s", request.method, request.url.path, exc_info=exc)
        message = f"Something went wrong inside Rudcon. The details are in its log, {log_file}"
        marked = request_id.current()
        message += f", on the lines marked [{marked}]." if marked else "."
        headers = {request_id.HEADER: marked} if marked else None
        return JSONResponse(
            error_body("internal", message, retry=True), status_code=500, headers=headers
        )

    app.add_exception_handler(RudconError, _rudcon_error)
    app.add_exception_handler(StarletteHTTPException, _http_error)
    app.add_exception_handler(RequestValidationError, _invalid_input)
    app.add_exception_handler(Exception, unexpected)
