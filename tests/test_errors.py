"""Every failure reaches the screen in plain words, in one shape, and the log keeps the
details without any keys."""

from __future__ import annotations

import logging

import pytest
from fastapi.testclient import TestClient

from rudcon import logs
from rudcon.config import get_settings
from rudcon.errors import RudconError
from tests.conftest import BASE_URL

FAKE_KEY = "sk-or-v1-0123456789abcdef0123456789abcdef"


def _error(response) -> dict:
    body = response.json()
    assert set(body) == {"error"}
    assert {"code", "message", "retry"} <= set(body["error"])
    return body["error"]


@pytest.fixture
def failing_client(app):
    @app.get("/api/test/crash")
    def crash() -> None:
        raise RuntimeError(f"the provider said no to key {FAKE_KEY}")

    @app.get("/api/test/explained")
    def explained() -> None:
        raise RudconError(
            "The OpenRouter key is not set.",
            code="missing_key",
            status=409,
            action=("Open Settings", "/settings"),
        )

    # The catch-all routes were added first; move the test routes in front of them.
    app.router.routes.insert(0, app.router.routes.pop())
    app.router.routes.insert(0, app.router.routes.pop())
    with TestClient(app, base_url=BASE_URL, raise_server_exceptions=False) as test_client:
        yield test_client


def test_an_unknown_api_address_is_answered_in_plain_words(client):
    response = client.get("/api/no-such-thing")
    assert response.status_code == 404
    error = _error(response)
    assert error["code"] == "not_found"
    assert "/api/no-such-thing" in error["message"]


def test_an_unknown_api_address_is_not_found_for_changes_either(client):
    response = client.post("/api/no-such-thing", json={})
    assert response.status_code == 404
    assert _error(response)["code"] == "not_found"


def test_a_wrong_method_is_explained(client):
    response = client.delete("/api/health")
    assert response.status_code in (404, 405)
    assert _error(response)["code"] in ("not_found", "method_not_allowed")


def test_invalid_input_names_what_is_wrong(client):
    response = client.post("/api/client-errors", json={"stack": "x"})
    assert response.status_code == 422
    error = _error(response)
    assert error["code"] == "invalid_input"
    assert "message" in error["message"]


def test_an_unforeseen_failure_says_where_the_details_are_and_shows_no_internals(failing_client):
    response = failing_client.get("/api/test/crash")
    assert response.status_code == 500
    error = _error(response)
    assert error["code"] == "internal"
    assert error["retry"] is True
    assert "rudcon.log" in error["message"]
    assert "RuntimeError" not in response.text
    assert FAKE_KEY not in response.text


def test_an_unforeseen_failure_is_logged_with_its_traceback_and_without_the_key(failing_client):
    failing_client.get("/api/test/crash")
    log = get_settings().log_path.read_text()
    assert "Traceback" in log
    assert "RuntimeError" in log
    assert FAKE_KEY not in log
    assert "[redacted]" in log


def test_an_explained_failure_keeps_its_status_message_and_action(failing_client):
    response = failing_client.get("/api/test/explained")
    assert response.status_code == 409
    error = _error(response)
    assert error == {
        "code": "missing_key",
        "message": "The OpenRouter key is not set.",
        "retry": False,
        "action": {"label": "Open Settings", "to": "/settings"},
    }


def test_a_screen_failure_reported_by_the_browser_is_logged(client):
    client.post(
        "/api/client-errors",
        json={"message": "Cannot read x of undefined", "stack": "at Ideas", "path": "/ideas"},
    )
    log = get_settings().log_path.read_text()
    assert "a screen failed at /ideas: Cannot read x of undefined" in log


def test_the_installations_own_key_never_reaches_the_log(monkeypatch):
    monkeypatch.setenv("RUDCON_OPENROUTER_API_KEY", "my-own-very-secret-value-42")
    get_settings.cache_clear()
    logs.setup(get_settings())
    logging.getLogger("rudcon.test").warning("calling with my-own-very-secret-value-42")
    log = get_settings().log_path.read_text()
    assert "my-own-very-secret-value-42" not in log
    assert "calling with [redacted]" in log


@pytest.mark.parametrize(
    "line",
    [
        "Authorization: Bearer abcdef123456.token",
        f"key {FAKE_KEY} refused",
        "api_key=abcd1234efgh",
        'token: "zzzz9999yyyy"',
    ],
)
def test_anything_shaped_like_a_key_is_left_out(line):
    redacted = logs.redact(line, [])
    assert "[redacted]" in redacted
    for secret in ("abcdef123456.token", FAKE_KEY, "abcd1234efgh", "zzzz9999yyyy"):
        assert secret not in redacted


def test_ordinary_words_about_tokens_survive():
    assert logs.redact("input_tokens=1200 output_tokens=300", []) == (
        "input_tokens=1200 output_tokens=300"
    )
