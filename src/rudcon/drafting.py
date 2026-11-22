"""Drafting new Pieces on the server, several at a time (docs/SPEC.md, section 4.9).

When the Author sends a Core text to Channels, the new Pieces are drafted here, AT_ONCE at
a time, while the screens go on: they finish whether the Author stays on the page, opens
another or reloads. Every Piece waiting for its turn already counts as being drafted
(rudcon.running), so every screen shows it as such and looks again until it is ready, and
switching Demo mode waits for all of them. Each draft, here or asked for by hand, is then
read for whether it sounds AI-written in the same way, after the draft is in (read_soon).

A draft that fails leaves its Piece waiting for its first draft, with the reason kept for
the screens (rudcon.pieces.draft_failure). When the reason holds for every Piece, such as
the spending cap or a missing key, the Pieces not started yet are not tried: they keep the
same reason.
"""

from __future__ import annotations

import asyncio
import logging
import weakref
from contextlib import AbstractContextManager

from rudcon import pieces, running
from rudcon.errors import RudconError
from rudcon.judge import service as judge

log = logging.getLogger("rudcon.drafting")

AT_ONCE = 3

# Tasks are kept until they end, so none is collected while it runs.
_tasks: set[asyncio.Task] = set()
# One gate per event loop: AT_ONCE drafts at a time, however many Sends asked for them.
_gates: weakref.WeakKeyDictionary[asyncio.AbstractEventLoop, asyncio.Semaphore] = (
    weakref.WeakKeyDictionary()
)


def _gate() -> asyncio.Semaphore:
    loop = asyncio.get_running_loop()
    gate = _gates.get(loop)
    if gate is None:
        gate = _gates[loop] = asyncio.Semaphore(AT_ONCE)
    return gate


class _Batch:
    """The Pieces of one Send. A failure that holds for all of them stops the rest."""

    def __init__(self) -> None:
        self.stopped: RudconError | None = None


def draft_all(piece_ids: list[int]) -> None:
    """Start drafting these new Pieces on the server and return at once. Called from a
    request, on the event loop; each Piece counts as being drafted from now on."""
    batch = _Batch()
    loop = asyncio.get_running_loop()
    for piece_id in piece_ids:
        claim = running.job("draft", piece_id, refuse=pieces.DRAFTING)
        try:
            claim.__enter__()
        except RudconError as busy:
            log.info("piece %d not queued: %s", piece_id, busy.message)
            continue
        pieces.forget_failure(piece_id)
        task = loop.create_task(_draft_one(piece_id, batch, claim))
        _tasks.add(task)
        task.add_done_callback(_tasks.discard)


async def _draft_one(piece_id: int, batch: _Batch, claim: AbstractContextManager) -> None:
    drafted = False
    try:
        async with _gate():
            if batch.stopped is not None:
                pieces.draft_failed(piece_id, batch.stopped.message)
                return
            try:
                await pieces._draft(piece_id, "")
                drafted = True
            except RudconError as failed:
                pieces.draft_failed(piece_id, failed.message)
                if not failed.retry:
                    batch.stopped = failed
                log.info("piece %d not drafted: %s", piece_id, failed.message)
            except Exception:  # noqa: BLE001 - the task has no one else to tell
                log.exception("piece %d not drafted", piece_id)
                pieces.draft_failed(piece_id, "Drafting failed unexpectedly. Try Draft it again.")
    finally:
        claim.__exit__(None, None, None)
    if drafted:
        read_soon(piece_id)


def read_soon(piece_id: int) -> None:
    """Read a new draft for whether it sounds AI-written, after the draft and without
    holding the page (docs/SPEC.md, section 4.9): the Piece counts as being read until the
    reading is in, and the screens show it as pending."""
    claim = running.job("ai reading", piece_id)
    try:
        claim.__enter__()
    except RudconError as refused:  # Demo mode is being switched: read it again later
        log.info("piece %d not read: %s", piece_id, refused.message)
        return
    task = asyncio.get_running_loop().create_task(_read(piece_id, claim))
    _tasks.add(task)
    task.add_done_callback(_tasks.discard)


async def _read(piece_id: int, claim: AbstractContextManager) -> None:
    """Every draft is read for whether it sounds AI-written. It only advises: a failure
    leaves the draft as it is, and the Piece can be read again on its own."""
    try:
        await judge.judge_piece(piece_id)
    except RudconError as failure_:
        log.info("piece %d not judged: %s", piece_id, failure_.message)
    except Exception:  # noqa: BLE001
        log.exception("piece %d not judged", piece_id)
    finally:
        claim.__exit__(None, None, None)
