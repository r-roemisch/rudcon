"""Every test runs in its own data directory, with no .env and no RUDCON_ variables from
the machine it runs on, so the Author's real key and data are never touched."""

from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from rudcon import db, logs
from rudcon.config import get_settings

BASE_URL = "http://127.0.0.1:8000"
OWN_ORIGIN = "http://127.0.0.1:8000"


def _forget() -> None:
    db.reset()
    logs.reset()
    get_settings.cache_clear()


@pytest.fixture(autouse=True)
def isolated(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    for name in list(os.environ):
        if name.startswith("RUDCON_"):
            monkeypatch.delenv(name)
    monkeypatch.setenv("RUDCON_ENV_FILE", str(tmp_path / "no-such.env"))
    monkeypatch.setenv("RUDCON_DATA_DIR", str(tmp_path / "data"))
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<!doctype html><title>Rudcon</title><div id=root>")
    (dist / "assets" / "app-1234.js").write_text("console.log('screens')")
    (dist / "favicon.svg").write_text("<svg xmlns='http://www.w3.org/2000/svg'/>")
    monkeypatch.setenv("RUDCON_FRONTEND_DIST", str(dist))
    _forget()
    yield tmp_path
    _forget()


@pytest.fixture
def migrated() -> None:
    db.migrate()


@pytest.fixture
def app(migrated):
    from rudcon.app import create_app

    return create_app()


@pytest.fixture
def client(app) -> Iterator[TestClient]:
    with TestClient(app, base_url=BASE_URL, raise_server_exceptions=False) as test_client:
        yield test_client
