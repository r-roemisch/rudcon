"""Settings kept in Rudcon: the Voice guide and the Blog post folder.

Subjects have their own routes (rudcon.api.subjects).
"""

from __future__ import annotations

import os
from pathlib import Path

from fastapi import APIRouter
from pydantic import BaseModel, Field

from rudcon import settings_store
from rudcon.config import PROJECT_ROOT
from rudcon.db import Database
from rudcon.errors import RudconError
from rudcon.pieces import FOLDER_KEY, VOICE_KEY

router = APIRouter(prefix="/api/settings")


class VoiceGuide(BaseModel):
    text: str = Field(max_length=20_000)


class Folder(BaseModel):
    path: str = Field(max_length=1000)


def _view(db) -> dict:
    return {
        "voice_guide": settings_store.get(db, VOICE_KEY) or "",
        "blog_folder": settings_store.get(db, FOLDER_KEY) or "",
    }


@router.get("")
def read(db: Database) -> dict:
    return _view(db)


@router.put("/voice-guide")
def voice_guide(body: VoiceGuide, db: Database) -> dict:
    settings_store.put(db, VOICE_KEY, body.text.strip())
    return _view(db)


@router.put("/blog-folder")
def blog_folder(body: Folder, db: Database) -> dict:
    """The folder Blog posts are written into. A relative path is taken from the rudcon
    folder. Empty clears it."""
    given = body.path.strip()
    if not given:
        settings_store.put(db, FOLDER_KEY, "")
        return _view(db)
    path = Path(given).expanduser()
    if not path.is_absolute():
        path = PROJECT_ROOT / path
    path = path.resolve()
    if not path.is_dir():
        raise RudconError(
            f"{path} is not a folder that exists. Create it first, or choose another.",
            code="invalid_input",
            status=422,
        )
    if not os.access(path, os.W_OK):
        raise RudconError(f"Rudcon may not write into {path}.", code="invalid_input", status=422)
    settings_store.put(db, FOLDER_KEY, str(path))
    return _view(db)
