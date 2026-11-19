"""Feedback: thumbs on Suggestions, chat answers, Council opinions and Piece drafts, and
the thumbs per Model and per Council seat for the Models page."""

from __future__ import annotations

import json
from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field

from rudcon import feedback
from rudcon.db import Database
from rudcon.knowledge.service import NotFound
from rudcon.tables import ChatMessage, CouncilRound, Piece, Suggestion

router = APIRouter(prefix="/api/feedback")


class Thumb(BaseModel):
    target: Literal["suggestion", "chat_message", "council_round", "piece"]
    target_id: int
    # A Council seat: "2" for its opinion, "2r" for its reply.
    sub: str = Field("", max_length=10)
    up: bool | None
    reason: str = Field("", max_length=500)


def _about(db, body: Thumb) -> tuple[str, str, dict]:
    """The Model whose output it is, where a Lesson would belong, and anything else."""
    if body.target == "suggestion":
        item = db.get(Suggestion, body.target_id)
        if item:
            return item.model, "suggest", {"title": item.title}
    elif body.target == "chat_message":
        message = db.get(ChatMessage, body.target_id)
        if message and message.role == "model":
            return message.model, "chat", {}
    elif body.target == "piece":
        piece = db.get(Piece, body.target_id)
        if piece and piece.drafted_at:
            return piece.drafted_by, piece.channel, {"format": piece.format}
    else:
        found = db.get(CouncilRound, body.target_id)
        column = "replies" if body.sub.endswith("r") else "opinions"
        seat = body.sub.rstrip("r")
        entry = (
            next((e for e in json.loads(getattr(found, column)) if str(e["seat"]) == seat), None)
            if found
            else None
        )
        if entry:
            return entry["model"], "council", {"seat_name": entry["name"], "stage": column}
    raise NotFound("There is nothing to give a thumb to there.")


@router.put("/thumbs")
def thumbs(body: Thumb, db: Database) -> dict:
    model, place, extra = _about(db, body)
    given = feedback.give_thumb(
        db,
        body.target,
        body.target_id,
        body.sub,
        body.up,
        body.reason,
        model=model,
        place=place,
        extra=extra,
    )
    return {"thumb": given}


@router.get("/models")
def per_model(db: Database) -> dict:
    return feedback.by_model(db)


@router.get("/counts")
def counts(db: Database) -> dict:
    return {"all": feedback.counts(db), "since_review": feedback.counts(db, unreviewed=True)}
