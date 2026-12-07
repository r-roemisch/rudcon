"""Every request has an id that is on its log lines, on the Model calls it pays for and in
its answer, and the Author's texts stay out of the log when the database fails."""

from __future__ import annotations

import logging
import re

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text

from rudcon import request_id, spending
from rudcon.config import get_settings
from rudcon.db import session_scope
from rudcon.tables import ModelCall
from tests.conftest import BASE_URL

SECRET_TEXT = "my unpublished thought about the merger"


@pytest.fixture
def probing_client(app):
    @app.get("/api/test/call")
    def call() -> dict:
        logging.getLogger("rudcon.test").info("working on it")
        with session_scope() as db:
            spending.record_call(db, task="chat", model="test/model", provider="openrouter")
        return {"id": request_id.current()}

    @app.post("/api/test/database-fails")
    def database_fails() -> None:
        with session_scope() as db:
            # The idea table needs more than a title, so the database refuses this.
            db.execute(text("INSERT INTO idea (title) VALUES (:title)"), {"title": SECRET_TEXT})

    app.router.routes.insert(0, app.router.routes.pop())
    app.router.routes.insert(0, app.router.routes.pop())
    with TestClient(app, base_url=BASE_URL, raise_server_exceptions=False) as test_client:
        yield test_client


def _log() -> str:
    return get_settings().log_path.read_text()


def test_every_answer_carries_a_request_id(client):
    first = client.get("/api/health").headers["x-request-id"]
    second = client.get("/api/health").headers["x-request-id"]
    assert re.fullmatch(r"[0-9a-f]{12}", first)
    assert first != second


def test_a_refused_request_carries_one_too(client):
    response = client.get("/api/health", headers={"host": "evil.example"})
    assert response.status_code == 400
    assert response.headers["x-request-id"]


def test_the_id_a_caller_sends_is_kept_when_it_is_shaped_like_one(client):
    response = client.get("/api/health", headers={"X-Request-ID": "run-42.a_b"})
    assert response.headers["x-request-id"] == "run-42.a_b"


@pytest.mark.parametrize("sent", ["x", "two words", "line\\nbreak [fake]", "a" * 65, "<b>"])
def test_an_id_that_could_write_into_the_log_is_replaced(client, sent):
    answered = client.get("/api/health", headers={"X-Request-ID": sent}).headers["x-request-id"]
    assert answered != sent
    assert re.fullmatch(r"[0-9a-f]{12}", answered)


def test_the_requests_log_lines_and_model_calls_carry_its_id(probing_client):
    response = probing_client.get("/api/test/call")
    marked = response.headers["x-request-id"]
    assert response.json() == {"id": marked}
    assert f"rudcon.test [{marked}]: working on it" in _log()
    with session_scope() as db:
        assert db.scalars(select(ModelCall.request_id)).all() == [marked]


def test_work_outside_a_request_is_logged_without_an_id(client):
    logging.getLogger("rudcon.test").info("the daily refresh")
    assert "rudcon.test [-]: the daily refresh" in _log()
    with session_scope() as db:
        call = spending.record_call(db, task="chat", model="test/model", provider="openrouter")
        assert call.request_id == ""


def test_a_failure_nobody_foresaw_names_its_id_and_the_log_has_it(probing_client):
    response = probing_client.post("/api/test/database-fails")
    assert response.status_code == 500
    marked = response.headers["x-request-id"]
    assert f"[{marked}]" in response.json()["error"]["message"]
    assert f"[{marked}]: unexpected error on POST /api/test/database-fails" in _log()


def test_a_database_failure_keeps_the_authors_text_out_of_the_log(probing_client):
    probing_client.post("/api/test/database-fails")
    log = _log()
    assert "IntegrityError" in log  # the failure itself is there, with its statement
    assert "INSERT INTO idea" in log
    assert SECRET_TEXT not in log
