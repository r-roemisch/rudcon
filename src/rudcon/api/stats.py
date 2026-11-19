"""Statistics and Connections: a Channel's numbers, and connecting YouTube.

Google's sign-in comes back to /connect/youtube/callback, a page address outside /api:
the browser arrives there from Google's site, which the API would refuse as a request
from another website. The callback is safe all the same, because it is honoured only with
the one-time state and PKCE verifier this Rudcon made for that sign-in.
"""

from __future__ import annotations

from fastapi import APIRouter
from fastapi.responses import RedirectResponse
from sqlalchemy import select

from rudcon import demo
from rudcon.channels import BY_KEY
from rudcon.config import get_settings
from rudcon.db import Database, session_scope
from rudcon.errors import RudconError
from rudcon.knowledge.service import NotFound
from rudcon.stats import service, store, x, youtube
from rudcon.tables import PUBLISHED, Connection, Idea, Piece

router = APIRouter(prefix="/api")
pages = APIRouter()

KINDS = store.CONNECTION_KINDS


def view(db, channel: str) -> dict:
    if channel not in BY_KEY:
        raise NotFound(f"Rudcon has no Channel called {channel!r}.")
    kind = KINDS[channel]
    link = db.get(Connection, channel)
    # In Demo mode the numbers are samples and nothing is read: the screens say so.
    connection = {"kind": kind, **store.connection_view(link), "demo": demo.is_on()}
    if kind == "youtube":
        connection["set_up"] = get_settings().google_configured
        connection["signed_in"] = youtube.read_token() is not None
    numbers = store.summary(db, channel)
    if kind == "x":
        connection["credentials"] = get_settings().x_configured
        read = (numbers or {}).get("details", {}).get("posts_read")
        connection["monthly_cost_usd"] = x.monthly_cost(read) if read is not None else None
    rows = db.execute(
        select(Piece, Idea.title)
        .join(Idea, Idea.id == Piece.idea_id)
        .where(Piece.channel == channel, Piece.status == PUBLISHED)
        .order_by(Piece.published_at.desc())
    ).all()
    by_piece = store.latest_numbers(db, [piece.id for piece, _title in rows])
    fmt_names = {fmt.key: fmt.name for fmt in BY_KEY[channel].formats}
    return {
        "connection": connection,
        "numbers": numbers,
        "pieces": [
            {
                "id": piece.id,
                "idea_id": piece.idea_id,
                "idea_title": title,
                "format_name": fmt_names.get(piece.format, piece.format),
                "url": piece.url,
                "published_at": store._iso(piece.published_at),
                "numbers": by_piece.get(piece.id),
            }
            for piece, title in rows
        ],
    }


@router.get("/statistics/{channel}")
def statistics(channel: str, db: Database) -> dict:
    return view(db, channel)


@router.post("/connections/youtube/sign-in")
def sign_in() -> dict:
    service._no_reading_in_demo()
    return {"url": youtube.sign_in_address()}


@router.post("/connections/{channel}/refresh")
async def refresh(channel: str) -> dict:
    if KINDS.get(channel) in (None, "none"):
        raise NotFound(f"{channel} has no Connection.")
    with session_scope() as db:
        link = db.get(Connection, channel)
        if link is None or not link.on:
            raise RudconError(f"The {BY_KEY[channel].name} Connection is off.", code="off",
                              status=409)  # fmt: skip
    await service.refresh(channel)
    with session_scope() as db:
        return view(db, channel)


@router.post("/connections/x/on")
async def x_on() -> dict:
    """One test call, then the first read; from then on once a day."""
    await service.x_on()
    with session_scope() as db:
        return view(db, "x")


@router.post("/connections/x/off")
def x_off() -> dict:
    service.x_off()
    with session_scope() as db:
        return view(db, "x")


@router.delete("/connections/youtube")
async def disconnect() -> dict:
    await service.disconnect_youtube()
    with session_scope() as db:
        return view(db, "youtube")


@pages.get("/connect/youtube/callback", include_in_schema=False)
async def callback(state: str = "", code: str = "", error: str = "") -> RedirectResponse:
    back = "/channels/youtube?connection="
    if not youtube.started_here(state):
        # Not a sign-in this Rudcon started, or one from before a restart: any website can
        # send the browser here, so it changes nothing and says nothing.
        return RedirectResponse("/channels/youtube", status_code=303)
    try:
        if error or not code:
            youtube.drop_sign_in(state)
            raise youtube.YouTubeError(
                "The Google sign-in was cancelled, so YouTube is not connected."
                if error == "access_denied"
                else "Google did not complete the sign-in. Connect again.",
                code="cancelled",
            )
        await service.connect_youtube(state, code)
    except RudconError as failure:
        with session_scope() as db:
            store.connection(db, "youtube").last_error = failure.message[:500]
        return RedirectResponse(back + "failed", status_code=303)
    return RedirectResponse(back + "done", status_code=303)
