"""The Archive: published Pieces grouped by Idea, and making its texts searchable."""

from __future__ import annotations

from fastapi import APIRouter

from rudcon import archive
from rudcon.channels import BY_KEY
from rudcon.db import Database
from rudcon.knowledge.service import NotFound

router = APIRouter(prefix="/api/archive")


@router.get("")
def read(db: Database, channel: str = "") -> dict:
    if channel and channel not in BY_KEY:
        raise NotFound(f"Rudcon has no Channel called {channel!r}.")
    return archive.view(db, channel or None)


@router.post("/meaning")
async def make_searchable() -> dict:
    """Try again to make the Archive's texts searchable by meaning."""
    meaning = await archive.make_searchable()
    return {"ready": meaning.ready, "reason": meaning.reason}
