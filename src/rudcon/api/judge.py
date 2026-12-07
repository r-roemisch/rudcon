"""The Judge: Criteria, Verdicts on Ideas and finished Core texts, Second opinions and
corrections. Pieces are judged when they are drafted (rudcon.api.pieces)."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Response
from pydantic import BaseModel, Field

from rudcon.db import Database, session_scope
from rudcon.judge import criteria as crit
from rudcon.judge import service

router = APIRouter(prefix="/api")


class Ticked(BaseModel):
    criteria: list[str] = Field(max_length=40)


class OwnCriterion(BaseModel):
    applies_to: Literal["idea", "text"]
    name: str = Field(max_length=60)
    sentence: str = Field(max_length=300)


class Opinion(BaseModel):
    criterion: str = Field(max_length=60)


class Correction(BaseModel):
    criterion: str = Field(max_length=60)
    value: int | None


def _criteria(db) -> dict:
    return {
        "idea": [crit.data(c) for c in crit.all_for(db, crit.IDEA)],
        "text": [crit.data(c) for c in crit.all_for(db, crit.TEXT)],
        "ai_written": crit.data(crit.AI_WRITTEN),
        "ticked": {"idea": crit.ticked(db, crit.IDEA), "text": crit.ticked(db, crit.TEXT)},
    }


@router.get("/criteria")
def criteria(db: Database) -> dict:
    return _criteria(db)


@router.post("/criteria", status_code=201)
def add_criterion(body: OwnCriterion, db: Database) -> dict:
    crit.add_own(db, body.applies_to, body.name, body.sentence)
    return _criteria(db)


@router.delete("/criteria/{key}", status_code=204)
def remove_criterion(key: str, db: Database) -> Response:
    crit.remove_own(db, key)
    return Response(status_code=204)


@router.post("/ideas/{idea_id}/judge")
async def judge_idea(idea_id: int, body: Ticked) -> dict:
    return await service.judge_idea(idea_id, body.criteria)


@router.get("/ideas/{idea_id}/verdicts")
def idea_verdicts(idea_id: int, db: Database) -> list[dict]:
    return service.history(db, "idea", idea_id)


@router.post("/ideas/{idea_id}/core-text/judge")
async def judge_core_text(idea_id: int, body: Ticked) -> dict:
    return await service.judge_core_text(idea_id, body.criteria)


@router.get("/ideas/{idea_id}/core-text/verdicts")
def core_text_verdicts(idea_id: int, db: Database) -> list[dict]:
    return service.history(db, "core_text", idea_id)


@router.post("/verdicts/{verdict_id}/second-opinion")
async def second_opinion(verdict_id: int, body: Opinion) -> dict:
    return await service.second_opinion(verdict_id, body.criterion)


@router.put("/verdicts/{verdict_id}/correction")
def correction(verdict_id: int, body: Correction) -> dict:
    with session_scope() as db:
        return service.correct(db, verdict_id, body.criterion, body.value)
