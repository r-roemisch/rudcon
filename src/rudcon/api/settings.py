"""Settings kept in Rudcon: the Voice guide, the Blog post folder, the name the Preview
shows, and Demo mode.

Subjects have their own routes (rudcon.api.subjects).
"""

from __future__ import annotations

import os
from pathlib import Path

from fastapi import APIRouter
from pydantic import BaseModel, Field

from rudcon import backup, demo, settings_store, tracing
from rudcon.config import PROJECT_ROOT
from rudcon.db import Database
from rudcon.errors import RudconError
from rudcon.pieces import FOLDER_KEY, PREVIEW_NAME_KEY, VOICE_KEY

router = APIRouter(prefix="/api/settings")


class VoiceGuide(BaseModel):
    text: str = Field(max_length=20_000)


class Folder(BaseModel):
    path: str = Field(max_length=1000)


class PreviewName(BaseModel):
    name: str = Field(max_length=60)


class DemoSwitch(BaseModel):
    on: bool


def _view(db) -> dict:
    return {
        "voice_guide": settings_store.get(db, VOICE_KEY) or "",
        "blog_folder": settings_store.get(db, FOLDER_KEY) or "",
        "preview_name": settings_store.get(db, PREVIEW_NAME_KEY) or "",
        "demo": demo.is_on(),
        "tracing": tracing.state(),
    }


@router.get("")
def read(db: Database) -> dict:
    return _view(db)


@router.put("/voice-guide")
def voice_guide(body: VoiceGuide, db: Database) -> dict:
    settings_store.put(db, VOICE_KEY, body.text.strip())
    return _view(db)


@router.put("/preview-name")
def preview_name(body: PreviewName, db: Database) -> dict:
    """The name the Preview shows each Piece under. Empty: "You"."""
    settings_store.put(db, PREVIEW_NAME_KEY, " ".join(body.name.split()))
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


def _backups() -> dict:
    found = backup.all_backups()
    newest = found[0] if found else None
    return {
        "folder": str(backup.folder().resolve()),
        "count": len(found),
        "keep": backup.KEEP,
        "latest": {
            "name": newest.path.name,
            "made_at": newest.made_at.isoformat(timespec="seconds").replace("+00:00", "Z"),
            "size": newest.size,
        } if newest else None,
    }  # fmt: skip


@router.get("/backups")
def backups() -> dict:
    return _backups()


@router.post("/backups")
def back_up_now() -> dict:
    """Back up the Author's own data now, even in Demo mode."""
    backup.make()
    return _backups()


@router.put("/demo")
def demo_mode(body: DemoSwitch) -> dict:
    """Switch Demo mode. The sample data is kept apart from the Author's own, which is never
    touched; switching back shows it again as it was."""
    demo.switch(body.on)
    return {"demo": demo.is_on()}
