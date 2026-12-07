"""The Content Workshop: an Idea's Core text, written, finished and sent to Channels.

The Core text is saved as the Author types (docs/SPEC.md, section 9, rule 1). Each save
names the revision it was written on; if the text has changed since (in another window),
the save is refused instead of overwriting it. Sending a finished Core text to Channels
makes one Piece per Format chosen; a Model then drafts them (rudcon.pieces).
"""

from __future__ import annotations

from fastapi import APIRouter, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from rudcon import channels, drafting, feedback, running, settings_store
from rudcon import pieces as pieces_service
from rudcon.api.ideas import idea_or_404
from rudcon.api.ideas import view as idea_view
from rudcon.db import Database, session_scope
from rudcon.errors import RudconError
from rudcon.knowledge.service import NotFound
from rudcon.tables import (
    DRAFT,
    FINISHED,
    IN_WORK,
    OPEN,
    CoreText,
    Idea,
    Piece,
    utcnow,
)

router = APIRouter(prefix="/api")

MAX_CORE_CHARS = 500_000
# The Formats ticked at the last Send.
SENT_KEY = "send_formats"


class Save(BaseModel):
    text: str = Field(max_length=MAX_CORE_CHARS)
    base_revision: int


class Target(BaseModel):
    channel: str = Field(max_length=20)
    format: str = Field(max_length=30)


class Send(BaseModel):
    targets: list[Target] = Field(max_length=20)
    # Draft the new Pieces on the server right away, several at a time (rudcon.drafting).
    # The screens ask for it; without it the Pieces wait for their first draft.
    draft: bool = False


def words(text: str) -> int:
    return len(text.split())


def _iso(moment) -> str | None:
    return moment.isoformat(timespec="seconds") + "Z" if moment else None


def core_view(core: CoreText) -> dict:
    return {
        "text": core.text,
        "status": core.status,
        "revision": core.revision,
        "words": words(core.text),
        "updated_at": _iso(core.updated_at),
        "finished_at": _iso(core.finished_at),
    }


def core_or_404(db: Session, idea_id: int) -> CoreText:
    core = db.scalar(select(CoreText).where(CoreText.idea_id == idea_id))
    if core is None:
        raise NotFound(
            "This Idea has no Core text yet. Open it on Deciding and press Go: write the Core text."
        )
    return core


def last_sent(db: Session) -> list[dict]:
    """The Formats the Author sent a Core text to last time, which come ticked next time.
    A Format Rudcon no longer has is left out."""
    stored = settings_store.get(db, SENT_KEY) or []
    return [
        {"channel": t["channel"], "format": t["format"]}
        for t in stored
        if isinstance(t, dict) and channels.find_format(t.get("channel"), t.get("format"))
    ]


def _detail(db: Session, idea: Idea, core: CoreText) -> dict:
    pieces = db.scalars(select(Piece).where(Piece.idea_id == idea.id).order_by(Piece.id)).all()
    return {
        "idea": idea_view(idea, core.status),
        "core": core_view(core),
        "pieces": [pieces_service.view(db, piece) for piece in pieces],
        "channels": channels.as_data(),
        "last_sent": last_sent(db),
    }


@router.get("/workshop")
def workshop(db: Database) -> list[dict]:
    """Open Ideas that have a Core text, most recently changed first."""
    counts = dict(db.execute(select(Piece.idea_id, func.count()).group_by(Piece.idea_id)).all())
    rows = db.execute(
        select(Idea, CoreText)
        .join(CoreText, CoreText.idea_id == Idea.id)
        .where(Idea.status == OPEN)
        .order_by(CoreText.updated_at.desc())
    ).all()
    return [
        {
            "idea_id": idea.id,
            "title": idea.title,
            "subject_id": idea.subject_id,
            "status": core.status,
            "words": words(core.text),
            "updated_at": _iso(core.updated_at),
            "pieces": int(counts.get(idea.id, 0)),
        }
        for idea, core in rows
    ]


@router.post("/ideas/{idea_id}/core-text")
def start(idea_id: int, response: Response, db: Database) -> dict:
    """Take an Idea into the Workshop. Starting twice opens the same Core text."""
    idea = idea_or_404(db, idea_id)
    core = db.scalar(select(CoreText).where(CoreText.idea_id == idea_id))
    if core is None:
        if idea.status != OPEN:
            raise RudconError(
                f"A {idea.status} Idea cannot go into the Workshop. "
                + ("Reopen it first." if idea.status == "closed" else "Restore it first."),
                code="wrong_status",
                status=409,
            )
        core = CoreText(idea_id=idea_id, text="", status=IN_WORK, revision=0)
        # Go on Deciding: the Idea leaves Deciding for the Workshop.
        idea.deciding_since = None
        db.add(core)
        db.flush()
        response.status_code = 201
    return _detail(db, idea, core)


@router.get("/ideas/{idea_id}/core-text")
def read(idea_id: int, db: Database) -> dict:
    idea = idea_or_404(db, idea_id)
    return _detail(db, idea, core_or_404(db, idea_id))


@router.put("/ideas/{idea_id}/core-text")
def save(idea_id: int, body: Save, db: Database) -> dict:
    """Save the Core text as written on `base_revision`. A save based on an older revision
    is refused, so a text changed in another window is never overwritten."""
    idea_or_404(db, idea_id)
    core = core_or_404(db, idea_id)
    if body.base_revision != core.revision:
        raise RudconError(
            "The Core text was changed in another window since this page loaded it. Keep the "
            "version on this page, or load the latest instead.",
            code="conflict",
            status=409,
        )
    if body.text != core.text:
        core.text = body.text
        core.revision += 1
        core.updated_at = utcnow()
    return {
        "revision": core.revision,
        "words": words(core.text),
        "updated_at": _iso(core.updated_at),
    }


@router.post("/ideas/{idea_id}/core-text/finish")
def finish(idea_id: int, db: Database) -> dict:
    idea = idea_or_404(db, idea_id)
    core = core_or_404(db, idea_id)
    if not core.text.strip():
        raise RudconError(
            "There is nothing to finish yet. Write the Core text first.",
            code="empty",
            status=409,
        )
    if core.status != FINISHED:
        core.status = FINISHED
        core.finished_at = utcnow()
    return _detail(db, idea, core)


@router.post("/ideas/{idea_id}/pieces", status_code=201)
async def send(idea_id: int, body: Send) -> dict:
    """Send a finished Core text to Channels: one Piece per Format chosen. With `draft`,
    the new Pieces are drafted on the server while the Author goes on."""
    with session_scope() as db:
        made = _make_pieces(db, idea_id, body)
    # Only once the Pieces are stored: the drafting reads them in sessions of its own.
    if body.draft:
        drafting.draft_all(made)
    with session_scope() as db:
        return _detail(db, idea_or_404(db, idea_id), core_or_404(db, idea_id))


def _make_pieces(db: Session, idea_id: int, body: Send) -> list[int]:
    idea = idea_or_404(db, idea_id)
    core = core_or_404(db, idea_id)
    if core.status != FINISHED:
        raise RudconError(
            "Finish the Core text before sending it to Channels.", code="not_finished", status=409
        )
    if idea.status != OPEN:
        raise RudconError("Reopen the Idea before sending more.", code="wrong_status", status=409)
    if not body.targets:
        raise RudconError("Tick at least one Format to send the Core text to.",
                          code="invalid_input", status=422)  # fmt: skip
    for target in body.targets:
        if channels.find_format(target.channel, target.format) is None:
            raise RudconError(
                f"There is no Format {target.format!r} on {target.channel!r}.",
                code="invalid_input",
                status=422,
            )
    # What was ticked comes ticked next time (docs/SPEC.md, section 4.9).
    sent = {(t.channel, t.format): {"channel": t.channel, "format": t.format} for t in body.targets}
    settings_store.put(db, SENT_KEY, list(sent.values()))
    made = [
        Piece(
            idea_id=idea_id,
            channel=target.channel,
            format=target.format,
            status=DRAFT,
            text="",
            made_from_revision=core.revision,
        )
        for target in body.targets
    ]
    db.add_all(made)
    db.flush()
    return [piece.id for piece in made]


WITHDRAW_DRAFTING = "A Model is drafting this Piece. Withdraw it once its draft is in."
WITHDRAW_READING = (
    "This Piece's draft is being read for whether it sounds AI-written. Withdraw it once the "
    "reading is in."
)


@router.delete("/pieces/{piece_id}", status_code=204)
def withdraw(piece_id: int) -> Response:
    """Take back a Piece sent by mistake. Only a draft can be withdrawn, and not while a
    Model drafts it or reads it: SQLite may give the next Piece sent the withdrawn one's
    number, and the Model's work would land on that Piece. Until the Piece is gone, no
    draft of it starts, and nothing kept under its number is left for the next one."""
    with (
        running.job("draft", piece_id, refuse=WITHDRAW_DRAFTING),
        running.job("ai reading", piece_id, refuse=WITHDRAW_READING),
        session_scope() as db,
    ):
        piece = db.get(Piece, piece_id)
        if piece is None:
            raise NotFound("That Piece does not exist. It may have been withdrawn.")
        if piece.status != DRAFT:
            raise RudconError(
                f"An {piece.status} Piece cannot be withdrawn.", code="wrong_status", status=409
            )
        feedback.removed(db, "piece", [piece.id])
        pieces_service.forget_failure(piece.id)
        db.delete(piece)
    return Response(status_code=204)
