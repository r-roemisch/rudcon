"""Tracing to Langfuse: off without keys; with them, the LangGraph parts and their Model
calls are traced, here into memory instead of to Langfuse; a failure never reaches the
Author's work."""

from __future__ import annotations

import json

import pytest

from rudcon import prompt_versions, tracing
from rudcon.config import get_settings
from tests.fakes import chat_answer
from tests.test_pieces import _finished, _sent

langfuse = pytest.importorskip("langfuse")
from opentelemetry.sdk.trace.export.in_memory_span_exporter import (  # noqa: E402
    InMemorySpanExporter,
)


@pytest.fixture
def traced(monkeypatch) -> InMemorySpanExporter:
    monkeypatch.setenv("RUDCON_LANGFUSE_PUBLIC_KEY", "pk-lf-test")
    monkeypatch.setenv("RUDCON_LANGFUSE_SECRET_KEY", "sk-lf-test")
    monkeypatch.setenv("RUDCON_LANGFUSE_HOST", "http://127.0.0.1:9")
    get_settings.cache_clear()
    exporter = InMemorySpanExporter()
    monkeypatch.setattr(tracing, "SPAN_EXPORTER", exporter)
    tracing.reset()
    yield exporter
    tracing.reset()


def _spans(exporter: InMemorySpanExporter) -> list:
    tracing.flush()
    return list(exporter.get_finished_spans())


def test_tracing_is_off_without_keys(client):
    assert tracing.state() == {"on": False, "host": "",
                               "reason": "No Langfuse keys in .env."}  # fmt: skip
    assert tracing.graph_config("chat", "idea-1") == {}
    assert client.get("/api/settings").json()["tracing"]["on"] is False


def test_a_chat_turn_is_traced_with_its_graph_and_its_model_call(client, model, traced):
    fake = model()
    fake.answers["/v1/chat/completions"] = [chat_answer(json.dumps({"answer": "Shorter."}))]
    idea = _finished(client)
    client.post(f"/api/ideas/{idea}/chat", json={"text": "Help", "tools": []})
    names = [span.name for span in _spans(traced)]
    # The LangGraph run, through Langfuse's callback, and its nodes.
    assert "rudcon chat" in names and "decide" in names and "finish" in names
    # The Model call itself, as a generation.
    [generation] = [s for s in _spans(traced) if s.name == "chat: chat"]
    attributes = dict(generation.attributes)
    assert attributes.get("langfuse.observation.type") == "generation"
    assert attributes.get("langfuse.observation.model.name") == "anthropic/claude-sonnet-5.5"
    # It carries the version of the chat's instructions, as the ledger does.
    version = prompt_versions.of("chat")
    assert attributes.get("langfuse.version") == version
    assert json.loads(attributes.get("langfuse.observation.metadata.prompts")) == version
    assert client.get("/api/settings").json()["tracing"]["on"] is True


def test_adapting_is_not_traced(client, model, traced):
    model()
    piece = _sent(client, _finished(client), ("x", "x_post"))[-1]
    client.post(f"/api/pieces/{piece['id']}/draft", json={})
    assert not [s for s in _spans(traced) if s.name.startswith("adapt")]


def test_a_tracing_failure_never_reaches_the_authors_work(client, model, traced, monkeypatch):
    fake = model()
    fake.answers["/v1/chat/completions"] = [chat_answer(json.dumps({"answer": "Still here."}))]
    broken = tracing._get_client()

    def explode(*_args, **_kwargs):
        raise RuntimeError("Langfuse is down")

    monkeypatch.setattr(broken, "start_as_current_observation", explode)
    idea = _finished(client)
    page = client.post(f"/api/ideas/{idea}/chat", json={"text": "Help", "tools": []}).json()
    assert page["messages"][1]["text"] == "Still here."
    assert tracing.state()["on"] is False
    assert "stopped after an error" in tracing.state()["reason"]
