"""The Channel pages: Pieces in work, waiting for Hand-off, and the Adaptation rules."""

from __future__ import annotations

import json
import logging
from datetime import date

from fastapi import APIRouter, Response
from pydantic import BaseModel, Field
from sqlalchemy import select

from rudcon import archive, drafting, feedback, lessons, pieces, running, settings_store
from rudcon.channels import BY_KEY, find_format, format_data
from rudcon.db import Database, session_scope
from rudcon.errors import RudconError
from rudcon.judge import service as judge
from rudcon.knowledge.service import NotFound
from rudcon.tables import APPROVED, DRAFT, Idea, Piece, Subject, utcnow

router = APIRouter(prefix="/api")
log = logging.getLogger("rudcon.pieces")


class Redraft(BaseModel):
    note: str = Field("", max_length=4000)
    # Bring the Core text's changes since the draft into it, instead of following a note.
    update: bool = False


class PartRewrite(BaseModel):
    part: str = Field(max_length=40)
    # For a thread: which post, counted from 0.
    post: int | None = Field(None, ge=0, le=100)


class SelectionRewrite(BaseModel):
    part: str = Field(max_length=40)
    post: int | None = Field(None, ge=0, le=100)
    # The selected words, as character offsets into the part, end not included.
    start: int = Field(ge=0, le=100_000)
    end: int = Field(ge=1, le=100_000)
    # "shorter", "sharper", "concrete", or "note" with the Author's own note.
    how: str = Field(max_length=20)
    note: str = Field("", max_length=1000)


class PieceSave(BaseModel):
    fields: dict
    base_revision: int


class PieceChange(BaseModel):
    planned_for: date | None = None


class Publish(BaseModel):
    url: str = Field(max_length=2000)


class Rules(BaseModel):
    rules: str = Field(max_length=8000)


def _channel_or_404(key: str):
    channel = BY_KEY.get(key)
    if channel is None:
        raise NotFound(f"Rudcon has no Channel called {key!r}.")
    return channel


@router.get("/channels/{key}")
def channel_page(key: str, db: Database) -> dict:
    channel = _channel_or_404(key)
    rows = db.scalars(
        select(Piece)
        .join(Idea, Idea.id == Piece.idea_id)
        .where(Piece.channel == key, Piece.status.in_((DRAFT, APPROVED)))
        .order_by(Piece.planned_for.is_(None), Piece.planned_for, Piece.id)
    ).all()
    views = [pieces.view(db, piece) for piece in rows]
    return {
        "channel": {"key": channel.key, "name": channel.name},
        "formats": [
            {
                **format_data(fmt),
                "rules": pieces.rules_for(db, fmt),
                "default_rules": fmt.rules,
            }
            for fmt in channel.formats
        ],
        "in_work": [v for v in views if v["status"] == DRAFT],
        "waiting": [v for v in views if v["status"] == APPROVED],
        "voice_guide_set": bool((settings_store.get(db, pieces.VOICE_KEY) or "").strip()),
        "blog_folder": settings_store.get(db, pieces.FOLDER_KEY) or "",
    }


@router.put("/channels/{key}/rules/{format_key}")
def change_rules(key: str, format_key: str, body: Rules, db: Database) -> dict:
    _channel_or_404(key)
    found = find_format(key, format_key)
    if found is None:
        raise NotFound(f"There is no Format {format_key!r} on this Channel.")
    rules = body.rules.strip()
    # Rules equal to Rudcon's default, or empty, mean the default.
    stored = None if not rules or rules == found[1].rules else rules
    settings_store.put(db, pieces.rules_key(format_key), stored)
    return {"rules": pieces.rules_for(db, found[1]), "default_rules": found[1].rules}


@router.get("/pieces/{piece_id}")
def piece(piece_id: int, db: Database) -> dict:
    return pieces.view(db, pieces.piece_or_404(db, piece_id))


@router.get("/pieces/{piece_id}/page")
def piece_page(piece_id: int, db: Database) -> dict:
    """The Piece's own page: the Piece, its Channel and Format, and what its Preview and
    Hand-off need."""
    found = pieces.piece_or_404(db, piece_id)
    channel, fmt = pieces.channel_format(found)
    idea = db.get(Idea, found.idea_id)
    subject = db.get(Subject, idea.subject_id) if idea and idea.subject_id else None
    return {
        "piece": pieces.view(db, found),
        "channel": {"key": channel.key, "name": channel.name},
        "format": format_data(fmt),
        "voice_guide_set": bool((settings_store.get(db, pieces.VOICE_KEY) or "").strip()),
        "blog_folder": settings_store.get(db, pieces.FOLDER_KEY) or "",
        "preview_name": settings_store.get(db, pieces.PREVIEW_NAME_KEY) or "",
        # Next Piece: where this one is among the Pieces waiting, across all Channels.
        "queue": pieces.queue(db, found),
        # After its last Piece is published, the Idea can be closed. A Blog post's file
        # header carries the Subject.
        "idea": {
            "status": idea.status if idea else "",
            "pieces_left": pieces.pieces_left(db, found.idea_id),
            "subject": subject.name if subject else "",
        },
        # What the Model was told when it drafted: the Adaptation rules, the Voice guide and
        # the Lessons switched on for this Channel, as they are now.
        "told": {
            "rules": pieces.rules_for(db, fmt),
            "voice_guide": settings_store.get(db, pieces.VOICE_KEY) or "",
            "lessons": lessons.active(db, channel.key),
        },
    }


@router.post("/pieces/{piece_id}/draft")
async def draft(piece_id: int, body: Redraft) -> dict:
    """Draft a Piece, redraft it following the Author's note, or bring the Core text's
    changes into it. Waits for the Model."""
    await pieces.draft(piece_id, body.note, update=body.update)
    # Every draft is read for whether it sounds AI-written: afterwards, so the draft can be
    # worked on at once while the reading is shown as pending.
    drafting.read_soon(piece_id)
    with session_scope() as db:
        return pieces.view(db, pieces.piece_or_404(db, piece_id))


@router.post("/pieces/{piece_id}/part-options")
async def part_options(piece_id: int, body: PartRewrite) -> dict:
    """Three versions of one part of a draft to choose from. Changes nothing."""
    return {"options": await pieces.part_options(piece_id, body.part, body.post)}


@router.post("/pieces/{piece_id}/selection-options")
async def selection_options(piece_id: int, body: SelectionRewrite) -> dict:
    """Three new versions of words selected in one part, for those words only. Changes
    nothing."""
    options = await pieces.selection_options(
        piece_id, body.part, body.post, body.start, body.end, body.how, body.note
    )
    return {"options": options}


@router.post("/pieces/{piece_id}/judge")
async def judge_piece(piece_id: int) -> dict:
    """Read again whether the Piece reads as AI-written, after the Author's edits."""
    with session_scope() as db:
        pieces.piece_or_404(db, piece_id)
    with running.job("ai reading", piece_id):
        await judge.judge_piece(piece_id)
    with session_scope() as db:
        return pieces.view(db, pieces.piece_or_404(db, piece_id))


@router.put("/pieces/{piece_id}")
def save(piece_id: int, body: PieceSave, db: Database) -> dict:
    piece = pieces.piece_or_404(db, piece_id)
    pieces.save(db, piece, body.fields, body.base_revision)
    view = pieces.view(db, piece)
    return {"revision": view["revision"], "problems": view["problems"]}


@router.patch("/pieces/{piece_id}")
def change(piece_id: int, body: PieceChange, db: Database) -> dict:
    piece = pieces.piece_or_404(db, piece_id)
    if piece.status not in (DRAFT, APPROVED):
        raise RudconError("A published Piece keeps its day.", code="wrong_status", status=409)
    if "planned_for" in body.model_fields_set:
        piece.planned_for = body.planned_for
        piece.updated_at = utcnow()
    return pieces.view(db, piece)


@router.post("/pieces/{piece_id}/approve")
def approve(piece_id: int, db: Database) -> dict:
    piece = pieces.piece_or_404(db, piece_id)
    pieces.approve(piece)
    if piece.first_draft:  # a Piece the Author wrote alone holds no Model's draft to compare
        _channel, fmt = pieces.channel_format(piece)
        first = json.loads(piece.first_draft)
        feedback.draft_edited(db, piece, fmt, first, pieces.fields_of(piece))
    return pieces.view(db, piece)


@router.post("/pieces/{piece_id}/write-myself")
def write_myself(piece_id: int, db: Database) -> dict:
    """Start the Piece by hand instead of having a Model draft it."""
    piece = pieces.piece_or_404(db, piece_id)
    pieces.write_myself(db, piece)
    return pieces.view(db, piece)


@router.post("/pieces/{piece_id}/versions/{number}")
def show_version(piece_id: int, number: int, db: Database) -> dict:
    """Bring back one version of the draft; every other version stays kept."""
    piece = pieces.piece_or_404(db, piece_id)
    pieces.show_version(db, piece, number)
    return pieces.view(db, piece)


@router.post("/pieces/{piece_id}/back-to-draft")
def back_to_draft(piece_id: int, db: Database) -> dict:
    piece = pieces.piece_or_404(db, piece_id)
    pieces.back_to_draft(piece)
    return pieces.view(db, piece)


@router.post("/pieces/{piece_id}/export")
def export(piece_id: int, db: Database) -> dict:
    piece = pieces.piece_or_404(db, piece_id)
    path = pieces.export(db, piece)
    return {"path": str(path), "piece": pieces.view(db, piece)}


@router.post("/pieces/{piece_id}/publish")
async def publish(piece_id: int, body: Publish) -> dict:
    """Mark a Piece published: it enters the Archive, and the search index with it."""
    with session_scope() as db:
        piece = pieces.piece_or_404(db, piece_id)
        pieces.publish(piece, body.url)
        archive.index_published(db, piece)
    await archive.make_searchable()  # never fails the publishing
    with session_scope() as db:
        return pieces.view(db, pieces.piece_or_404(db, piece_id))


@router.put("/pieces/{piece_id}/address")
def change_address(piece_id: int, body: Publish, db: Database) -> dict:
    piece = pieces.piece_or_404(db, piece_id)
    pieces.change_address(piece, body.url)
    return pieces.view(db, piece)


@router.delete("/channels/{key}/rules/{format_key}", status_code=204)
def reset_rules(key: str, format_key: str, db: Database) -> Response:
    _channel_or_404(key)
    if find_format(key, format_key) is None:
        raise NotFound(f"There is no Format {format_key!r} on this Channel.")
    settings_store.put(db, pieces.rules_key(format_key), None)
    return Response(status_code=204)
