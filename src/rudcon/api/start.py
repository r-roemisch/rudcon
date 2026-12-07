"""The start page, and reading the Connections again when it is opened."""

from __future__ import annotations

from fastapi import APIRouter

from rudcon import start
from rudcon.db import Database, session_scope
from rudcon.stats import service

router = APIRouter(prefix="/api/start")


@router.get("")
def read(db: Database) -> dict:
    return start.view(db)


@router.post("/refresh")
async def refresh(force: bool = False) -> dict:
    """Read the Connections whose numbers are old, or all of them with force."""
    await service.refresh_stale(force=force)
    with session_scope() as db:
        return start.view(db)
