"""Refreshing the Connections' numbers: on the Author's request, and once a day while
Rudcon runs (docs/SPEC.md, section 7).

A refresh that fails keeps the last numbers and records why (section 9, rule 6). Numbers
read from YouTube whose access could not be re-checked for 30 days are deleted.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import timedelta

from sqlalchemy import select

from rudcon import running
from rudcon.config import get_settings
from rudcon.db import session_scope
from rudcon.errors import RudconError
from rudcon.stats import store, x, youtube
from rudcon.tables import PUBLISHED, Connection, Piece, utcnow

log = logging.getLogger("rudcon.stats")

DAILY = timedelta(hours=20)  # "once a day", with room for when Rudcon was started
CHECK_EVERY = 1800  # seconds between looks at what is due


def _published(channel: str) -> dict[int, str]:
    with session_scope() as db:
        rows = db.execute(
            select(Piece.id, Piece.url).where(Piece.channel == channel, Piece.status == PUBLISHED)
        ).all()
        return {row.id: row.url for row in rows if row.url}


async def _read(channel: str):
    if channel == "youtube":
        return await youtube.read(_published(channel))
    if channel == "x":
        return await x.read(_published(channel))
    raise RudconError(f"{channel} has no Connection.", code="no_connection", status=404)


_running: dict[str, asyncio.Lock] = {}


def _no_reading_in_demo() -> None:
    if get_settings().demo_on:
        raise RudconError(
            "Demo mode shows sample numbers, so nothing is read from YouTube or X. Switch "
            "Demo mode off in Settings to use your own Connections.",
            code="demo",
            status=409,
            action=("Open Settings", "/settings#demo-mode"),
        )


async def refresh(channel: str) -> None:
    """Read a Channel's numbers now. Raises the platform's error after recording it."""
    _no_reading_in_demo()
    lock = _running.setdefault(channel, asyncio.Lock())
    # Counted as running work: Demo mode is not switched under a refresh writing its numbers.
    with running.job("statistics refresh", channel):
        await _refresh(channel, lock)


async def _refresh(channel: str, lock: asyncio.Lock) -> None:
    async with lock:
        try:
            reading = await _read(channel)
        except RudconError as error:
            with session_scope() as db:
                store.record_failure(db, channel, error.message)
            log.info("refreshing %s failed: %s", channel, error.message)
            raise
        with session_scope() as db:
            store.record(db, channel, reading)
        log.info("refreshed %s", channel)


async def connect_youtube(state: str, code: str) -> None:
    """Finish Google's sign-in, mark YouTube connected, and read its numbers at once."""
    _no_reading_in_demo()
    await youtube.finish_sign_in(state, code)
    with session_scope() as db:
        link = store.connection(db, "youtube")
        link.on = True
        link.connected_at = utcnow()
        link.last_error = ""
    try:
        await refresh("youtube")
    except RudconError:
        pass  # connected all the same; the page shows why the first refresh failed


async def disconnect_youtube() -> None:
    """Withdraw the access. The numbers already read stay until 30 days after the last
    successful refresh, then go (YouTube's rule)."""
    await youtube.revoke()
    with session_scope() as db:
        link = store.connection(db, "youtube")
        link.on = False
        link.last_error = ""


async def x_on() -> None:
    """Turn the X Connection on: one test call, then the first read."""
    _no_reading_in_demo()
    profile = await x.me()
    with session_scope() as db:
        link = store.connection(db, "x")
        link.on = True
        link.account = f"@{profile['username']}" if profile["username"] else ""
        link.connected_at = utcnow()
        link.last_error = ""
    try:
        await refresh("x")
    except RudconError:
        pass  # on all the same; the page shows why the first read failed


def x_off() -> None:
    with session_scope() as db:
        link = store.connection(db, "x")
        link.on = False
        link.last_error = ""


async def refresh_due() -> None:
    """Refresh every Connection that is on and was not refreshed for a day, and delete
    numbers whose access could not be re-checked for 30 days. Nothing in Demo mode."""
    if get_settings().demo_on:
        return
    now = utcnow()
    with session_scope() as db:
        links = db.scalars(select(Connection)).all()
        due = [
            link.channel
            for link in links
            if link.on and (link.last_refresh_at is None or now - link.last_refresh_at >= DAILY)
        ]
        for link in links:
            if link.channel == "youtube":
                store.purge_unverified(db, link.channel, now)
    for channel in due:
        try:
            await refresh(channel)
        except RudconError:
            pass  # recorded; tried again tomorrow
        except Exception:
            log.exception("refreshing %s failed unexpectedly", channel)


# How old numbers may be before opening the start page reads them again: YouTube's reads
# are free; X is read once a day, as promised when it was turned on.
STALE_AFTER = {"youtube": timedelta(hours=1), "x": DAILY}


async def refresh_stale(force: bool = False) -> None:
    """Read again every Connection that is on and whose numbers are old: when the start
    page is opened, or all of them on request. Failures are recorded, not raised."""
    if get_settings().demo_on:
        return
    now = utcnow()
    with session_scope() as db:
        due = [
            link.channel
            for link in db.scalars(select(Connection)).all()
            if link.on
            and (
                force
                or link.last_refresh_at is None
                or now - link.last_refresh_at >= STALE_AFTER.get(link.channel, DAILY)
            )
        ]
    for channel in due:
        try:
            await refresh(channel)
        except RudconError:
            pass
        except Exception:
            log.exception("refreshing %s failed unexpectedly", channel)


async def daily_loop() -> None:
    """Runs while Rudcon runs (started in rudcon.app)."""
    while True:
        try:
            await refresh_due()
        except Exception:
            log.exception("the daily refresh failed")
        await asyncio.sleep(CHECK_EVERY)
