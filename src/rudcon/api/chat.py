"""The chat beside the Core text: its conversation, a message, confirming web searches,
and resuming or discarding an interrupted answer."""

from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel, Field

from rudcon.chat import service
from rudcon.db import Database, session_scope
from rudcon.suggest import service as suggest_service

router = APIRouter(prefix="/api")


class Message(BaseModel):
    text: str = Field(max_length=8000)
    model: str = Field("", max_length=120)
    tools: list[str] = Field(default_factory=list, max_length=10)
    selection: str = Field("", max_length=8000)


class Searches(BaseModel):
    # None: skip the web search and answer without it.
    searches: list[str] | None = Field(None, max_length=3)


class ToolDefaults(BaseModel):
    defaults: dict[str, bool]


def _page(idea_id: int) -> dict:
    with session_scope() as db:
        return service.conversation(db, idea_id)


@router.get("/ideas/{idea_id}/chat")
def conversation(idea_id: int, db: Database) -> dict:
    return service.conversation(db, idea_id)


@router.post("/ideas/{idea_id}/chat")
async def send(idea_id: int, body: Message) -> dict:
    """Waits for the answer, or for the Author to confirm a web search."""
    await service.send(idea_id, body.text, body.model, body.tools, body.selection)
    return _page(idea_id)


@router.post("/chat/{message_id}/search")
async def search(message_id: int, body: Searches) -> dict:
    return _page(await service.confirm_search(message_id, body.searches))


@router.post("/chat/{message_id}/resume")
async def resume(message_id: int) -> dict:
    return _page(await service.resume(message_id))


@router.delete("/chat/{message_id}")
def discard(message_id: int) -> dict:
    with session_scope() as db:
        idea_id = service.discard(db, message_id)
    return _page(idea_id)


@router.get("/settings/tools")
def tool_defaults(db: Database) -> dict:
    return {"defaults": suggest_service.tool_defaults(db)}


@router.put("/settings/tools")
def change_tool_defaults(body: ToolDefaults, db: Database) -> dict:
    service.set_tool_defaults(db, body.defaults)
    return {"defaults": suggest_service.tool_defaults(db)}
