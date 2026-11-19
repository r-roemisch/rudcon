"""Every test runs in its own data directory, with no .env and no RUDCON_ variables from
the machine it runs on, so the Author's real key and data are never touched. Nothing
reaches the internet: web pages come from a fake web, and Models are fakes."""

from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from rudcon import db, logs, tracing
from rudcon.config import get_settings
from rudcon.knowledge.fetch import FetchDoor, get_door
from rudcon.llm import catalogue, embeddings, openrouter
from tests.fakes import ConceptEmbedder, FakeOpenRouter, FakeWeb, adapter, decider

BASE_URL = "http://127.0.0.1:8000"
OWN_ORIGIN = "http://127.0.0.1:8000"
FAKE_KEY = "sk-or-v1-testtesttesttesttesttesttesttest"


def _forget() -> None:
    db.reset()
    logs.reset()
    get_settings.cache_clear()
    catalogue.load.cache_clear()
    tracing.reset()


@pytest.fixture(autouse=True)
def isolated(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    for name in list(os.environ):
        if name.startswith("RUDCON_"):
            monkeypatch.delenv(name)
    monkeypatch.setenv("RUDCON_ENV_FILE", str(tmp_path / "no-such.env"))
    monkeypatch.setenv("RUDCON_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("RUDCON_BACKGROUND_JOBS", "false")
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<!doctype html><title>Rudcon</title><div id=root>")
    (dist / "assets" / "app-1234.js").write_text("console.log('screens')")
    (dist / "favicon.svg").write_text("<svg xmlns='http://www.w3.org/2000/svg'/>")
    monkeypatch.setenv("RUDCON_FRONTEND_DIST", str(dist))
    monkeypatch.setattr(openrouter, "RETRY_WAITS", (0.0, 0.0))
    monkeypatch.setattr(openrouter, "TRANSPORT", None)
    _forget()
    yield tmp_path
    _forget()


@pytest.fixture
def web() -> FakeWeb:
    return FakeWeb()


@pytest.fixture
def door(web: FakeWeb) -> FetchDoor:
    return FetchDoor(
        max_bytes=200_000, timeout=5.0, max_redirects=3, transport=web.transport,
        resolver=web.resolve,
    )  # fmt: skip


@pytest.fixture
def with_key(monkeypatch: pytest.MonkeyPatch) -> str:
    monkeypatch.setenv("RUDCON_OPENROUTER_API_KEY", FAKE_KEY)
    get_settings.cache_clear()
    return FAKE_KEY


@pytest.fixture
def fake_embedding_model(with_key, monkeypatch: pytest.MonkeyPatch) -> None:
    """The fake embedding Models count as the one chosen on the Models page."""
    monkeypatch.setattr(embeddings, "current_model", lambda: "test/concepts")


@pytest.fixture
def concepts(with_key, monkeypatch: pytest.MonkeyPatch) -> ConceptEmbedder:
    """Search by meaning with a fake embedding Model."""
    embedder = ConceptEmbedder()
    monkeypatch.setattr(embeddings, "get_embedder", lambda: embedder)
    monkeypatch.setattr(embeddings, "current_model", lambda: embedder.model)
    return embedder


@pytest.fixture
def migrated() -> None:
    db.migrate()


@pytest.fixture
def app(migrated, door):
    from rudcon.app import create_app

    application = create_app()
    application.dependency_overrides[get_door] = lambda: door
    return application


@pytest.fixture
def client(app) -> Iterator[TestClient]:
    with TestClient(app, base_url=BASE_URL, raise_server_exceptions=False) as test_client:
        yield test_client


@pytest.fixture
def model(with_key, monkeypatch: pytest.MonkeyPatch):
    """Install a stand-in OpenRouter: `model()` drafts any Format; `model(a, b)` answers
    chat with a, then b. Decision questions are answered by the stand-in decider."""

    def install(*answers) -> FakeOpenRouter:
        fake = FakeOpenRouter(
            {"/v1/chat/completions": list(answers) or [adapter], "/alpha/decisions": [decider]}
        )
        monkeypatch.setattr(openrouter, "TRANSPORT", fake.transport)
        return fake

    return install
