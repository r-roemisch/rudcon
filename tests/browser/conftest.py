"""Rudcon in a real browser: Chromium, driven by Playwright, against a real Rudcon on a free
port, with Demo mode's sample data, stand-in Models, and the screens as built in
frontend/dist. Like every other test, each one has its own data, and nothing reaches the
internet.

    cd frontend && npm run build && cd .. && uv run pytest -m browser

A test fails when the browser reports an error it did not expect (`problems`).
"""

from __future__ import annotations

import asyncio
import json
import re
import socket
import threading
import time
from collections.abc import Iterator
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path

import httpx2 as httpx
import pytest
import uvicorn
from playwright import sync_api

from rudcon import db, demo
from rudcon.config import get_settings
from rudcon.llm import openrouter
from tests.fakes import FakeOpenRouter, adapter, chat_answer, chat_stream, decider

DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"

SUMMARY = {
    "agreements": ["The rule of three is the strongest part."],
    "disagreements": ["The Skeptic wants numbers; the Reader does not."],
    "proposals": [{"label": "A sharper close", "text": "Take one away today."}],
}
INSERT = "Picture an invoice that pays itself."
DONE_SUMMARY = "Plenty for developers; nothing for managers yet."
FOUND = {"url": "https://example.com/extensions", "title": "Browser extensions at work"}


class Models:
    """Stand-in Models for the screens: drafts, the Council's members and chair, and the
    chat, whose answer offers a passage to insert. `hold(kind)` keeps that kind of answer
    back until the test opens the gate it returns. `write_slowly()` has the chat use a Tool
    and then write its answer as a stream that stops after its first words, until the test
    opens the gate it returns."""

    def __init__(self) -> None:
        self.asked: list[dict] = []
        self._gates: dict[str, threading.Event] = {}
        self._slowly: threading.Event | None = None
        self._slow_calls = 0

    def write_slowly(self) -> threading.Event:
        self._slowly = threading.Event()
        self._slow_calls = 0
        return self._slowly

    def _written_slowly(self, request: httpx.Request, reply: dict) -> httpx.Response:
        gate = self._slowly
        self._slow_calls += 1
        if self._slow_calls == 1:
            return chat_stream(json.dumps({"use": "archive", "input": {}}))(request)
        text = json.dumps(reply)
        first = text.index(" picture")

        async def wait(event: int) -> None:
            # Event 0 only keeps the connection open; event 1 is the answer's first words.
            while event == 1 and not gate.is_set():
                await asyncio.sleep(0.05)

        return chat_stream(text[:first], text[first:], between=wait)(request)

    def hold(self, kind: str) -> threading.Event:
        gate = self._gates[kind] = threading.Event()
        return gate

    def chats(self) -> list[dict]:
        return [b for b in self.asked if "writing partner" in b["messages"][0]["content"]]

    async def __call__(self, request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        self.asked.append(body)
        system = body["messages"][0]["content"]
        if "plugins" in body:  # a web search
            cited = {**FOUND, "content": "Extensions read every page."}
            note = {"type": "url_citation", "url_citation": cited}
            message = {"role": "assistant", "content": "Found.", "annotations": [note]}
            usage = {"prompt_tokens": 400, "completion_tokens": 4, "cost": 0.008}
            return httpx.Response(200, json={
                "choices": [{"message": message, "finish_reason": "stop"}], "usage": usage,
            })  # fmt: skip
        if "An author is deciding whether an Idea" in system:
            kind, answer = "done_check", chat_answer(json.dumps({"summary": DONE_SUMMARY}))
        elif "You chair" in system:
            kind, answer = "summary", chat_answer(json.dumps(SUMMARY))
        elif "writing partner" in system:
            reply = {"answer": "Open with a picture.",
                     "insert": [{"label": "A new opening", "text": INSERT}]}  # fmt: skip
            if self._slowly is not None:
                return self._written_slowly(request, reply)
            kind, answer = "chat", chat_answer(json.dumps(reply))
        elif "Now read every member's answer" in system:
            kind, answer = "reply", chat_answer(f"{body['model']} agrees with some.")
        elif re.search(r"^Format: ", system, re.M):
            kind, answer = "draft", adapter(request)
        else:
            kind, answer = "opinion", chat_answer(f"{body['model']} thinks the opening drags.")
        gate = self._gates.get(kind)
        while gate is not None and not gate.is_set():
            await asyncio.sleep(0.05)
        return answer


class Rudcon:
    """The running Rudcon: its address, its stand-in Models, and its API for setting up."""

    def __init__(self, base: str, models: Models) -> None:
        self.base = base
        self.models = models
        self._client = httpx.Client(base_url=base, headers={"Origin": base}, timeout=30)
        self._pool = ThreadPoolExecutor(max_workers=4)

    def api(self, method: str, path: str, body: dict | None = None) -> httpx.Response:
        return self._client.request(method, path, json=body)

    def meanwhile(self, method: str, path: str, body: dict | None = None) -> Future:
        """A request that runs while the test goes on in the browser."""
        return self._pool.submit(self.api, method, path, body)

    def idea(self, title_start: str) -> int:
        """A sample Idea's number, found by the start of its title."""
        found = [
            idea["id"]
            for status in ("open", "closed", "discarded")
            for idea in self.api("GET", f"/api/ideas?status={status}").json()["ideas"]
            if idea["title"].startswith(title_start)
        ]
        assert len(found) == 1, f"no single sample Idea called {title_start!r}"
        return found[0]

    def close(self) -> None:
        self._pool.shutdown(wait=True)
        self._client.close()


def _free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


@pytest.fixture
def chromium():
    if not (DIST / "index.html").is_file():
        pytest.skip("The screens are not built: run `npm run build` in frontend/ first.")
    with sync_api.sync_playwright() as playwright:
        try:
            browser = playwright.chromium.launch()
        except sync_api.Error as missing:
            pytest.skip(f"Chromium for Playwright is missing: `uv run playwright install "
                        f"chromium`. ({str(missing).splitlines()[0]})")  # fmt: skip
        yield browser
        browser.close()


@pytest.fixture
def rudcon(chromium, with_key, monkeypatch) -> Iterator[Rudcon]:
    port = _free_port()
    monkeypatch.setenv("RUDCON_FRONTEND_DIST", str(DIST))
    monkeypatch.setenv("RUDCON_PORT", str(port))
    get_settings.cache_clear()
    models = Models()
    fake = FakeOpenRouter({"/v1/chat/completions": [models], "/alpha/decisions": [decider]})
    monkeypatch.setattr(openrouter, "TRANSPORT", fake.transport)
    db.migrate()
    demo.switch(True)

    from rudcon.app import create_app

    server = uvicorn.Server(uvicorn.Config(create_app(), host="127.0.0.1", port=port,
                                           log_config=None, log_level="warning"))  # fmt: skip
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 15
    while not server.started:
        assert thread.is_alive() and time.monotonic() < deadline, "Rudcon did not start"
        time.sleep(0.05)
    running = Rudcon(f"http://127.0.0.1:{port}", models)
    yield running
    running.close()
    server.should_exit = True
    thread.join(timeout=15)


@pytest.fixture
def problems() -> list[str]:
    """What the browser reported: errors and warnings in its console, and uncaught errors.
    A test that causes one on purpose removes it."""
    return []


@pytest.fixture
def page(chromium, rudcon, problems):
    context = chromium.new_context(base_url=rudcon.base, viewport={"width": 1440, "height": 1000})
    context.set_default_timeout(10_000)
    page = context.new_page()
    page.on("console", lambda message: problems.append(f"console.{message.type}: {message.text}")
            if message.type in ("error", "warning") else None)  # fmt: skip
    page.on("pageerror", lambda error: problems.append(f"uncaught: {error}"))
    yield page
    context.close()
    assert problems == [], "the browser reported problems"
