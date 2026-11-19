"""Backups of the Author's own data: the database and the Knowledge base's original files,
in one zip file per backup (docs/USER_GUIDE.md, "Backups").

A backup is made at start when the last one is more than a day old, again once a day while
Rudcon runs, and whenever the Author asks. The newest 14 are kept. The database is copied
with SQLite's own backup, so a copy taken while Rudcon runs is whole. Demo mode's samples
are not backed up, and neither is the YouTube sign-in, which is a secret: connect again
after a restore.

`restore` puts a backup back while Rudcon is stopped; what it replaces is moved aside
first, never deleted.
"""

from __future__ import annotations

import asyncio
import logging
import shutil
import sqlite3
import time
import zipfile
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from rudcon.config import get_settings
from rudcon.errors import RudconError

log = logging.getLogger("rudcon.backup")

KEEP = 14
DUE_AFTER_SECONDS = 24 * 3600
CHECK_EVERY = 3600  # seconds between looks at whether a backup is due, while Rudcon runs
DATABASE = "rudcon.db"
DOCUMENTS = "documents"


@dataclass(frozen=True, slots=True)
class Backup:
    path: Path
    made_at: datetime
    size: int


def folder() -> Path:
    settings = get_settings()
    return settings.backup_dir or settings.data_dir / "backups"


def all_backups() -> list[Backup]:
    """Newest first."""
    found = []
    for path in folder().glob("rudcon-*.zip"):
        stat = path.stat()
        found.append(Backup(path, datetime.fromtimestamp(stat.st_mtime, UTC), stat.st_size))
    return sorted(found, key=lambda b: b.path.name, reverse=True)


def due() -> bool:
    newest = next(iter(all_backups()), None)
    return newest is None or time.time() - newest.made_at.timestamp() > DUE_AFTER_SECONDS


def make() -> Backup:
    """Back up the Author's own data now; returns the new backup."""
    settings = get_settings()
    database = settings.real_db_path
    if not database.is_file():
        raise RudconError("There is nothing to back up yet.", code="nothing_yet", status=409)
    target_dir = folder()
    target_dir.mkdir(parents=True, exist_ok=True)
    name = f"rudcon-{datetime.now().strftime('%Y-%m-%d-%H%M%S')}.zip"
    target = target_dir / name
    partial = target_dir / f".{name}.part"
    copy = target_dir / f".{name}.db"
    try:
        source, dest = sqlite3.connect(database), sqlite3.connect(copy)
        try:
            source.backup(dest)
        finally:
            dest.close()
            source.close()
        with zipfile.ZipFile(partial, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            archive.write(copy, DATABASE)
            documents = settings.data_dir / DOCUMENTS
            if documents.is_dir():
                for path in sorted(documents.rglob("*")):
                    if path.is_file():
                        archive.write(path, f"{DOCUMENTS}/{path.relative_to(documents)}")
        partial.replace(target)
    except OSError as failure:
        raise RudconError(f"The backup could not be written to {target_dir}: {failure}.",
                          code="backup_failed", status=500) from failure  # fmt: skip
    finally:
        copy.unlink(missing_ok=True)
        partial.unlink(missing_ok=True)
    for old in all_backups()[KEEP:]:
        old.path.unlink(missing_ok=True)
    log.info("backed up to %s", target)
    return next(b for b in all_backups() if b.path == target)


def make_if_due() -> Backup | None:
    """At start, and from the daily loop. A backup that fails is logged and does not stop
    Rudcon."""
    if not due():
        return None
    try:
        return make()
    except RudconError as failure:
        log.warning("no backup made: %s", failure.message)
        return None


async def daily_loop() -> None:
    """Runs while Rudcon runs (started in rudcon.app), so a Rudcon left running for days
    is still backed up once a day."""
    while True:
        await asyncio.sleep(CHECK_EVERY)
        try:
            await asyncio.to_thread(make_if_due)
        except Exception:
            log.exception("the daily backup failed")


def restore(backup: Path) -> Path:
    """Put a backup back, with Rudcon stopped. Returns the folder the replaced data was
    moved to."""
    settings = get_settings()
    try:
        archive = zipfile.ZipFile(backup)
    except (OSError, zipfile.BadZipFile) as failure:
        raise RudconError(f"{backup} is not a Rudcon backup: {failure}.",
                          code="not_a_backup") from failure  # fmt: skip
    with archive:
        names = archive.namelist()
        if DATABASE not in names:
            raise RudconError(f"{backup} is not a Rudcon backup: it holds no {DATABASE}.",
                              code="not_a_backup")  # fmt: skip
        data = settings.data_dir
        aside = data / f"before-restore-{datetime.now().strftime('%Y-%m-%d-%H%M%S')}"
        aside.mkdir(parents=True)
        for name in (DATABASE, f"{DATABASE}-wal", f"{DATABASE}-shm", DOCUMENTS):
            if (data / name).exists():
                shutil.move(data / name, aside / name)
        for name in names:
            if name == DATABASE or name.startswith(f"{DOCUMENTS}/"):
                archive.extract(name, data)
    log.info("restored %s; the data it replaced is in %s", backup, aside)
    return aside
