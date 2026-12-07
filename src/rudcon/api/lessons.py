"""Lessons and calibration in Settings: reviewing Feedback, switching Lessons, and the
Judge's sure/unsure line."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field

from rudcon import feedback, lessons
from rudcon.db import Database, session_scope
from rudcon.judge import calibration

router = APIRouter(prefix="/api")


class Switch(BaseModel):
    status: Literal["on", "off", "discarded"]


class Line(BaseModel):
    model: str = Field(max_length=120)
    kind: Literal["level", "percent"]
    value: float = Field(ge=0, le=1)


def _page(db) -> dict:
    return {
        "lessons": lessons.listed(db),
        "since_review": feedback.counts(db, unreviewed=True),
        "calibration": calibration.proposals(db),
        "places": lessons.PLACES,
    }


@router.get("/lessons")
def page(db: Database) -> dict:
    return _page(db)


@router.post("/lessons/review")
async def review() -> dict:
    """A Model proposes Lessons from the Feedback since the last review."""
    await lessons.review()
    with session_scope() as db:
        return _page(db)


@router.put("/lessons/{lesson_id}")
def switch(lesson_id: int, body: Switch, db: Database) -> dict:
    lessons.switch(db, lesson_id, body.status)
    return _page(db)


@router.get("/lessons/{lesson_id}/feedback")
def rests_on(lesson_id: int, db: Database) -> list[dict]:
    return lessons.rests_on(db, lesson_id)


@router.post("/calibration/accept")
def accept(body: Line, db: Database) -> dict:
    calibration.accept(db, body.model, body.kind, body.value)
    return _page(db)


@router.post("/calibration/decline")
def decline(body: Line, db: Database) -> dict:
    calibration.decline(db, body.model, body.kind, body.value)
    return _page(db)
