"""Rudcon starts with no keys and serves its screens."""

from __future__ import annotations

import os
import time

from rudcon import frontend
from rudcon.config import Settings, get_settings


def test_rudcon_starts_and_answers_with_no_env_file_and_no_keys(client):
    assert not get_settings().openrouter_api_key.get_secret_value()
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_settings_carried_over_from_the_first_rudcon_do_not_stop_it(tmp_path, monkeypatch):
    old = tmp_path / "old.env"
    old.write_text("RUDCON_LLM_PROVIDER=fake\nRUDCON_PROJECTS_ROOT=/x\nRUDCON_PORT=8123\n")
    settings = Settings(_env_file=str(old))
    assert settings.port == 8123


def test_every_screen_address_gets_the_screens(client):
    for path in ("/", "/ideas", "/channels/youtube", "/settings", "/no-such-screen"):
        response = client.get(path)
        assert response.status_code == 200
        assert "<div id=root>" in response.text
        assert response.headers["Cache-Control"] == "no-cache"


def test_built_files_are_served_and_cached(client):
    response = client.get("/assets/app-1234.js")
    assert response.status_code == 200
    assert "immutable" in response.headers["Cache-Control"]
    assert client.get("/favicon.svg").status_code == 200


def test_a_missing_script_fails_as_a_missing_script(client):
    assert client.get("/assets/gone-9999.js").status_code == 404


def test_files_outside_the_screens_cannot_be_reached(client, isolated):
    (isolated / "secret.txt").write_text("not for the browser")
    for path in ("/../secret.txt", "/%2e%2e/secret.txt", "/assets/..%2f..%2fsecret.txt"):
        response = client.get(path)
        assert "not for the browser" not in response.text


def test_without_built_screens_the_page_says_how_to_build_them(client, isolated):
    (isolated / "dist" / "index.html").unlink()
    response = client.get("/ideas")
    assert response.status_code == 503
    assert "uv run rudcon serve" in response.text


def _touch(path, when):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("x")
    os.utime(path, (when, when))


def test_the_screens_are_built_when_missing_or_older_than_their_sources(tmp_path):
    screens = tmp_path / "frontend"
    now = time.time()
    _touch(screens / "src" / "main.tsx", now - 100)
    assert frontend.needs_build(screens)  # never built
    _touch(screens / "dist" / "index.html", now - 50)
    assert not frontend.needs_build(screens)  # built after the last change
    _touch(screens / "src" / "pages" / "Ideas.tsx", now)
    assert frontend.needs_build(screens)  # a source changed since


def test_a_failed_build_says_so_in_plain_words(tmp_path, monkeypatch):
    import subprocess

    import pytest

    monkeypatch.setattr(frontend.shutil, "which", lambda _name: "/usr/bin/npm")
    (tmp_path / "node_modules").mkdir()
    (tmp_path / "node_modules" / ".package-lock.json").write_text("{}")

    def failing(cmd, cwd):
        return subprocess.CompletedProcess(cmd, 1)

    with pytest.raises(frontend.BuildFailed, match="Building the screens failed"):
        frontend.build(tmp_path, say=lambda _m: None, run=failing)


def test_building_without_node_explains_what_to_install(tmp_path, monkeypatch):
    import pytest

    monkeypatch.setattr(frontend.shutil, "which", lambda _name: None)
    with pytest.raises(frontend.BuildFailed, match="Node.js"):
        frontend.build(tmp_path)
