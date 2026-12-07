"""Work running in this Rudcon right now, such as a Model drafting a Piece.

Two things ask here. A second request to draft the same Piece learns that it must wait,
since drafting keeps no status in the database. And switching Demo mode, which changes the
database all work writes into, waits until nothing runs and keeps new work out while it
switches: otherwise a chat answer asked for on the Author's data could land in the sample
database (docs/adr/0003).

Every request that may write counts as running work while it runs (CountWork, below), and
so does the daily statistics refresh. Rudcon runs as one process, so a record in memory is
enough; a restart ends all work anyway.
"""

from __future__ import annotations

import json
import threading
from collections import Counter
from collections.abc import Hashable, Iterator
from contextlib import contextmanager

from starlette.types import ASGIApp, Receive, Scope, Send

from rudcon.errors import RudconError, error_body

_lock = threading.Lock()
_running: Counter[tuple[str, Hashable]] = Counter()
_switching = False

SWITCHING = "Rudcon is switching Demo mode. Try again in a moment."

# How running work is named when the Author is told to wait for it.
NAMES = {
    "draft": "a Piece being drafted",
    "ai reading": "a Piece being read for whether it sounds AI-written",
    "part options": "a part of a Piece being rewritten",
    "council seat": "a Council member's answer",
    "council summary": "a Council summary",
    "statistics refresh": "a statistics refresh",
}


@contextmanager
def job(kind: str, key: Hashable = None, *, refuse: str = "") -> Iterator[None]:
    """Count the work as running while the block runs. With `refuse`, the same kind of work
    on the same key, already running, is refused with that message. Nothing starts while
    Demo mode is being switched."""
    entry = (kind, key)
    with _lock:
        if _switching:
            raise RudconError(SWITCHING, code="switching", status=503, retry=True)
        if refuse and _running[entry]:
            raise RudconError(refuse, code="busy", status=409)
        _running[entry] += 1
    try:
        yield
    finally:
        with _lock:
            _running[entry] -= 1
            if _running[entry] <= 0:
                del _running[entry]


def is_running(kind: str, key: Hashable = None) -> bool:
    with _lock:
        return _running[(kind, key)] > 0


def _named() -> list[str]:
    """What is running now, in the Author's words. Called holding the lock."""
    return sorted({str(k) if kind == "request" else NAMES.get(kind, kind) for kind, k in _running})


def what_runs() -> list[str]:
    with _lock:
        return _named()


@contextmanager
def alone(what: str) -> Iterator[None]:
    """Run the block only when no other work runs, and keep new work out until it ends."""
    global _switching
    with _lock:
        busy = _named()
        if busy:
            listed = busy[0] if len(busy) == 1 else ", ".join(busy[:-1]) + " and " + busy[-1]
            raise RudconError(f"{what} has to wait until Rudcon has finished {listed}.",
                              code="busy", status=409, retry=True)  # fmt: skip
        _switching = True
    try:
        yield
    finally:
        with _lock:
            _switching = False


def switching() -> bool:
    with _lock:
        return _switching


# ── Requests ──────────────────────────────────────────────────────────────────────────

DEMO_SWITCH = "/api/settings/demo"

# The first entry found in a request's path names the work it does.
_WORK = (
    ("/draft", "a Piece being drafted"),
    ("/second-opinion", "a second opinion"),
    ("/judge", "a Verdict"),
    ("/meaning", "making documents searchable by meaning"),
    ("/sharpen", "a Sharpen"),
    ("/chat", "a chat answer"),
    ("/council", "a Council round"),
    ("/suggestions", "a Suggestion run"),
    ("/lessons/review", "a review of your Feedback"),
    ("/models/check", "the Model check"),
    ("/connections", "a statistics refresh"),
    ("/start/refresh", "a statistics refresh"),
    ("/connect/", "the YouTube sign-in"),
    ("/documents", "a document being added"),
    ("/backups", "a backup"),
)


def _what(path: str) -> str:
    return next((name for part, name in _WORK if part in path), "a change being saved")


class CountWork:
    """Pure ASGI middleware: a request that may write counts as running work while it runs,
    and no request is let in while Demo mode is being switched."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        path = scope.get("path", "")
        ours = path.startswith(("/api/", "/connect/"))
        if scope["type"] != "http" or not ours or path == DEMO_SWITCH:
            await self.app(scope, receive, send)
            return
        writes = path.startswith("/connect/") or scope.get("method") not in ("GET", "HEAD")
        try:
            if writes:
                with job("request", _what(path)):
                    await self.app(scope, receive, send)
                return
            if switching():
                raise RudconError(SWITCHING, code="switching", status=503, retry=True)
        except RudconError as refused:
            if refused.code != "switching":
                raise
            body = json.dumps(error_body(refused.code, refused.message, retry=True)).encode()
            await send({"type": "http.response.start", "status": 503,
                        "headers": [(b"content-type", b"application/json"),
                                    (b"content-length", str(len(body)).encode())]})  # fmt: skip
            await send({"type": "http.response.body", "body": body})
            return
        await self.app(scope, receive, send)
