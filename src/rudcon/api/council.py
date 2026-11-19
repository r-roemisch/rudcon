"""The Council: its seats (set up on the Models page), and its rounds in the Content
Workshop."""

from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel, Field
from sqlalchemy import select

from rudcon.council import flow
from rudcon.council import seats as seat_config
from rudcon.db import Database, session_scope
from rudcon.llm.catalogue import load
from rudcon.tables import CoreText

router = APIRouter(prefix="/api")


class SeatsIn(BaseModel):
    seats: list[dict] = Field(min_length=6, max_length=6)


class Question(BaseModel):
    question: str = Field(max_length=4000)
    seats: list[int] = Field(max_length=6)
    strong: bool = False


class Choice(BaseModel):
    seats: list[int] = Field(max_length=6)
    strong: bool = False


def _seats_page(db) -> dict:
    return {
        "seats": [seat_config.data(s) for s in seat_config.read(db)],
        "models": [
            {"id": s.id, "name": s.name, "maker": s.maker, "tier": s.tier}
            for s in load().of_kind("language")
        ],
    }


def _words(db, idea_id: int) -> int:
    core = db.scalar(select(CoreText).where(CoreText.idea_id == idea_id))
    return len(core.text.split()) if core else 0


def _page(idea_id: int) -> dict:
    with session_scope() as db:
        seats = seat_config.read(db)
        filled = [s for s in seats if s.model]
        return {
            "rounds": flow.rounds(db, idea_id),
            "seats": [seat_config.data(s) for s in filled],
            "estimate": seat_config.estimate(filled, False, _words(db, idea_id)),
            "estimate_strong": seat_config.estimate(filled, True, _words(db, idea_id)),
        }


@router.get("/council/seats")
def seats(db: Database) -> dict:
    return _seats_page(db)


@router.put("/council/seats")
def save_seats(body: SeatsIn, db: Database) -> dict:
    seat_config.save(db, body.seats)
    return _seats_page(db)


@router.get("/ideas/{idea_id}/council")
def council(idea_id: int) -> dict:
    return _page(idea_id)


@router.post("/ideas/{idea_id}/council/estimate")
def estimate(idea_id: int, body: Choice, db: Database) -> dict:
    chosen = [s for s in seat_config.read(db) if s.model and s.seat in body.seats]
    return seat_config.estimate(chosen, body.strong, _words(db, idea_id))


@router.post("/ideas/{idea_id}/council")
async def ask(idea_id: int, body: Question) -> dict:
    """Each member answers alone; the round then waits for the Author."""
    await flow.ask(idea_id, body.question, body.seats, body.strong)
    return _page(idea_id)


@router.post("/council/{round_id}/discuss")
async def discuss(round_id: int) -> dict:
    return _page(await flow.let_them_discuss(round_id))


@router.post("/council/{round_id}/seats/{seat}/retry")
async def retry(round_id: int, seat: int) -> dict:
    return _page(await flow.retry_seat(round_id, seat))


@router.post("/council/{round_id}/summary/retry")
async def retry_summary(round_id: int) -> dict:
    return _page(await flow.retry_summary(round_id))


@router.post("/council/{round_id}/resume")
async def resume(round_id: int) -> dict:
    return _page(await flow.resume(round_id))


@router.delete("/council/{round_id}")
def discard(round_id: int) -> dict:
    with session_scope() as db:
        idea_id = flow.discard(db, round_id)
    return _page(idea_id)
