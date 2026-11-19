"""Suggestions and Sharpen on the Ideas screen."""

from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel, Field

from rudcon.db import Database, session_scope
from rudcon.judge import service as judge
from rudcon.suggest import service

router = APIRouter(prefix="/api")


class RunRequest(BaseModel):
    subjects: list[int] = Field(default_factory=list, max_length=20)
    tools: list[str] = Field(default_factory=list, max_length=10)


class Searches(BaseModel):
    searches: list[str] | None = Field(None, max_length=3)


class Ticked(BaseModel):
    criteria: list[str] | None = Field(None, max_length=40)


def _page() -> dict:
    with session_scope() as db:
        return service.page(db)


@router.get("/suggestions")
def suggestions(db: Database) -> dict:
    return service.page(db)


@router.post("/suggestions/run")
async def run(body: RunRequest) -> dict:
    """Waits for the Suggestions, or for the Author to confirm the web searches."""
    await service.start(body.subjects, body.tools)
    return _page()


@router.post("/suggestions/runs/{run_id}/search")
async def search(run_id: int, body: Searches) -> dict:
    await service.confirm_search(run_id, body.searches)
    return _page()


@router.post("/suggestions/runs/{run_id}/resume")
async def resume(run_id: int) -> dict:
    await service.resume(run_id)
    return _page()


@router.delete("/suggestions/runs/{run_id}")
def discard(run_id: int) -> dict:
    with session_scope() as db:
        service.discard(db, run_id)
    return _page()


@router.post("/suggestions/{suggestion_id}/accept")
def accept(suggestion_id: int, db: Database) -> dict:
    return {"idea_id": service.accept(db, suggestion_id)}


@router.post("/suggestions/{suggestion_id}/dismiss", status_code=204)
def dismiss(suggestion_id: int, db: Database) -> None:
    service.dismiss(db, suggestion_id)


@router.post("/suggestions/{suggestion_id}/judge")
async def judge_suggestion(suggestion_id: int, body: Ticked) -> dict:
    return await judge.judge_suggestion(suggestion_id, body.criteria)


@router.get("/ideas/{idea_id}/sharpen")
def variants(idea_id: int, db: Database) -> list[dict]:
    return service.variants(db, idea_id)


@router.post("/ideas/{idea_id}/sharpen")
async def sharpen(idea_id: int) -> list[dict]:
    await service.sharpen(idea_id)
    with session_scope() as db:
        return service.variants(db, idea_id)
