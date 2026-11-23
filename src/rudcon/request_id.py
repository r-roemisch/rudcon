"""An id for each request, so one failure can be followed through the log and the ledger.

Every request gets a short id: the one the caller sent as X-Request-ID when it is shaped
like one, or else a new one. It is on every log line the request causes, on every Model
call it pays for (the ledger's `request_id`), in the answer's X-Request-ID header, and in
the message of a failure nobody foresaw. Work a request starts and leaves running (a chat
turn, a Suggestion run, a draft) keeps the id of the request that started it. Work Rudcon
starts by itself, the daily refresh and the daily backup, has none and is logged as "-"
(docs/SPEC.md, section 9).
"""

from __future__ import annotations

import logging
import re
import secrets
from contextvars import ContextVar

from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

HEADER = "X-Request-ID"
NONE = "-"

# What a caller may send as an id: short and plain, so it cannot write lines of its own
# into the log.
_SHAPE = re.compile(r"^[A-Za-z0-9._-]{4,64}$")
_current: ContextVar[str] = ContextVar("rudcon_request_id", default="")


def current() -> str:
    """The id of the request being answered, or "" outside one."""
    return _current.get()


def new() -> str:
    return secrets.token_hex(6)


class RequestId:
    """Pure ASGI middleware: gives every request its id and sends it back in the answer."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        sent = Headers(scope=scope).get(HEADER, "")
        request_id = sent if _SHAPE.match(sent) else new()
        token = _current.set(request_id)

        async def send_with_id(message: Message) -> None:
            if message["type"] == "http.response.start":
                MutableHeaders(scope=message)[HEADER] = request_id
            await send(message)

        await self.app(scope, receive, send_with_id)
        # Not reached when the request fails in a way nobody foresaw: the id then stays set
        # for the handler that logs and answers it, which runs outside this middleware, in
        # the same task. The task ends with the request, and the id with it.
        _current.reset(token)


class InLog(logging.Filter):
    """Puts the request's id on every log record, as `request_id`."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = current() or NONE
        return True
