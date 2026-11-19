"""Rudcon answers only on this machine, and only to its own screens."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from rudcon.cli import is_loopback, main
from rudcon.security import host_name
from tests.conftest import OWN_ORIGIN

REPORT = {"message": "boom", "stack": "", "path": "/ideas"}


def test_a_request_naming_another_host_is_refused(client):
    response = client.get("/api/health", headers={"Host": "rudcon.attacker.example"})
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "foreign_host"


def test_a_page_request_naming_another_host_is_refused_too(client):
    response = client.get("/", headers={"Host": "attacker.example:8000"})
    assert response.status_code == 400


@pytest.mark.parametrize("host", ["127.0.0.1:8000", "localhost:8000", "[::1]:8000", "localhost"])
def test_this_machines_own_names_are_answered(client, host):
    assert client.get("/api/health", headers={"Host": host}).status_code == 200


def test_a_change_sent_from_another_website_is_refused(client):
    response = client.post(
        "/api/client-errors", json=REPORT, headers={"Origin": "https://attacker.example"}
    )
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "cross_site"


def test_a_change_sent_from_a_sandboxed_page_is_refused(client):
    response = client.post("/api/client-errors", json=REPORT, headers={"Origin": "null"})
    assert response.status_code == 403


def test_a_change_from_rudcons_own_screens_is_accepted(client):
    response = client.post("/api/client-errors", json=REPORT, headers={"Origin": OWN_ORIGIN})
    assert response.status_code == 204


def test_a_change_from_a_tool_on_this_machine_without_a_browser_is_accepted(client):
    assert client.post("/api/client-errors", json=REPORT).status_code == 204


def test_any_api_request_the_browser_marks_as_cross_site_is_refused(client):
    response = client.get("/api/health", headers={"Sec-Fetch-Site": "cross-site"})
    assert response.status_code == 403


def test_opening_a_screen_from_a_link_on_another_website_still_works(client):
    response = client.get("/ideas", headers={"Sec-Fetch-Site": "cross-site"})
    assert response.status_code == 200


def test_the_vite_dev_server_is_accepted_only_in_dev_mode(migrated, monkeypatch):
    from rudcon.app import create_app
    from rudcon.config import get_settings

    vite = {"Origin": "http://localhost:5173"}
    with TestClient(create_app(), base_url="http://127.0.0.1:8000") as plain:
        assert plain.post("/api/client-errors", json=REPORT, headers=vite).status_code == 403

    monkeypatch.setenv("RUDCON_DEV", "1")
    get_settings.cache_clear()
    with TestClient(create_app(), base_url="http://127.0.0.1:8000") as dev:
        assert dev.post("/api/client-errors", json=REPORT, headers=vite).status_code == 204


def test_every_response_forbids_framing_and_outside_scripts(client):
    for response in (client.get("/api/health"), client.get("/"), client.get("/api/nothing")):
        assert response.headers["X-Frame-Options"] == "DENY"
        assert "frame-ancestors 'none'" in response.headers["Content-Security-Policy"]
        assert "script-src 'self'" in response.headers["Content-Security-Policy"]
        assert response.headers["X-Content-Type-Options"] == "nosniff"


def test_refusals_carry_the_security_headers_too(client):
    response = client.get("/api/health", headers={"Host": "attacker.example"})
    assert response.headers["X-Frame-Options"] == "DENY"


@pytest.mark.parametrize(
    ("header", "name"),
    [
        ("127.0.0.1:8000", "127.0.0.1"),
        ("[::1]:8000", "::1"),
        ("LocalHost", "localhost"),
        ("example.com", "example.com"),
    ],
)
def test_host_names_are_read_without_their_port(header, name):
    assert host_name(header) == name


@pytest.mark.parametrize("host", ["127.0.0.1", "::1", "localhost", "127.0.0.2"])
def test_loopback_addresses_are_recognised(host):
    assert is_loopback(host)


@pytest.mark.parametrize("host", ["0.0.0.0", "192.168.1.10", "::", "rudcon.example"])
def test_rudcon_refuses_to_listen_beyond_this_machine(host, monkeypatch, capsys):
    monkeypatch.setenv("RUDCON_HOST", host)
    assert main(["serve"]) == 2
    assert "only listens on this machine" in capsys.readouterr().err
