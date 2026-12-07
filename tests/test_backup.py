"""Backups: the Author's database and Knowledge base files in one zip, made at start when a
day has passed and on request, the newest 14 kept, and put back with what they replace
kept aside."""

from __future__ import annotations

import asyncio
import os
import sqlite3
import time
import zipfile

import pytest
from fastapi.testclient import TestClient

from rudcon import backup, cli, db, demo
from rudcon.app import create_app
from rudcon.config import get_settings
from rudcon.errors import RudconError
from rudcon.stats import service as stats_service


def _ideas_in(database) -> list[str]:
    with sqlite3.connect(database) as conn:
        return [title for (title,) in conn.execute("SELECT title FROM idea ORDER BY id")]


def _new_idea(client, title: str) -> None:
    assert client.post("/api/ideas", json={"title": title}).status_code == 201


def test_a_backup_holds_the_database_and_the_knowledge_base_files(client, tmp_path):
    _new_idea(client, "Kept in the backup")
    subject = client.get("/api/subjects").json()[0]["id"]
    notes = {"file": ("notes.md", b"# Notes\n\nAgents read the web.")}
    added = client.post(f"/api/subjects/{subject}/documents/file", data={"origin": "mine"},
                        files=notes)  # fmt: skip
    assert added.status_code == 201
    made = backup.make()
    with zipfile.ZipFile(made.path) as archive:
        names = archive.namelist()
        archive.extract(backup.DATABASE, tmp_path)
    assert "Kept in the backup" in _ideas_in(tmp_path / backup.DATABASE)
    assert any(n.startswith("documents/") and n.endswith("notes.md") for n in names)
    assert made.path.parent == get_settings().data_dir / "backups"


def test_the_newest_fourteen_are_kept(client):
    folder = backup.folder()
    folder.mkdir(parents=True)
    for n in range(20):
        (folder / f"rudcon-2026-01-01-0000{n:02d}.zip").write_bytes(b"old")
    newest = backup.make()
    kept = backup.all_backups()
    assert len(kept) == 14 and kept[0] == newest
    assert not (folder / "rudcon-2026-01-01-000000.zip").exists()


def test_a_backup_is_due_once_a_day(client):
    assert backup.due()
    made = backup.make()
    assert not backup.due() and backup.make_if_due() is None
    a_day_ago = time.time() - 25 * 3600
    os.utime(made.path, (a_day_ago, a_day_ago))
    assert backup.due() and backup.make_if_due() is not None


def test_a_rudcon_left_running_backs_up_once_a_day(client, monkeypatch):
    made = backup.make()
    yesterday = made.path.rename(made.path.with_name("rudcon-2026-01-01-000000.zip"))
    a_day_ago = time.time() - 25 * 3600
    os.utime(yesterday, (a_day_ago, a_day_ago))
    monkeypatch.setattr(backup, "CHECK_EVERY", 0.01)

    async def a_while() -> None:
        loop = asyncio.create_task(backup.daily_loop())
        while len(backup.all_backups()) < 2:
            await asyncio.sleep(0.01)
        await asyncio.sleep(0.1)  # a newest backup is fresh: no third one
        loop.cancel()

    asyncio.run(asyncio.wait_for(a_while(), timeout=10))
    assert len(backup.all_backups()) == 2


def test_the_running_app_starts_the_daily_backup(monkeypatch):
    started = []
    monkeypatch.setenv("RUDCON_BACKGROUND_JOBS", "true")
    get_settings.cache_clear()
    monkeypatch.setattr(backup, "daily_loop", lambda: started.append("backup") or asyncio.sleep(0))
    monkeypatch.setattr(stats_service, "daily_loop", lambda: asyncio.sleep(0))
    with TestClient(create_app()):
        pass
    assert started == ["backup"]


def test_a_backup_is_put_back_and_what_it_replaces_is_kept(client):
    _new_idea(client, "Before the backup")
    made = backup.make()
    _new_idea(client, "After the backup")
    db.reset()  # Rudcon is stopped while restoring
    aside = backup.restore(made.path)
    assert _ideas_in(get_settings().real_db_path) == ["Before the backup"]
    assert _ideas_in(aside / backup.DATABASE) == ["Before the backup", "After the backup"]
    titles = [i["title"] for i in client.get("/api/ideas").json()["ideas"]]
    assert titles == ["Before the backup"]


def test_demo_mode_backs_up_the_authors_own_data(client, tmp_path):
    _new_idea(client, "My own Idea")
    demo.switch(True)
    made = backup.make()
    with zipfile.ZipFile(made.path) as archive:
        archive.extract(backup.DATABASE, tmp_path)
    assert _ideas_in(tmp_path / backup.DATABASE) == ["My own Idea"]


def test_the_settings_screen_shows_and_makes_backups(client):
    page = client.get("/api/settings/backups").json()
    assert page["latest"] is None and page["keep"] == 14
    page = client.post("/api/settings/backups").json()
    assert page["count"] == 1 and page["latest"]["name"].startswith("rudcon-")


def test_the_commands_back_up_and_refuse_to_restore_while_rudcon_runs(client, monkeypatch, capsys):
    assert cli.main(["backup"]) == 0
    assert "Backed up to" in capsys.readouterr().out
    [made] = backup.all_backups()
    monkeypatch.setattr(cli, "port_free", lambda host, port: False)
    assert cli.main(["restore", str(made.path)]) == 1
    assert "Stop Rudcon first" in capsys.readouterr().err


def test_a_file_that_is_not_a_backup_is_refused(client, tmp_path):
    bad = tmp_path / "rudcon-x.zip"
    with zipfile.ZipFile(bad, "w") as archive:
        archive.writestr("something.txt", "hello")
    db.reset()
    with pytest.raises(RudconError) as refused:
        backup.restore(bad)
    assert "holds no rudcon.db" in refused.value.message
    assert get_settings().real_db_path.is_file()
