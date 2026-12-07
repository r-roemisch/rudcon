"""The Model catalogue, the tasks' Models, the monthly cap, and the Model check."""

from __future__ import annotations

from pathlib import Path

import httpx2 as httpx
import pytest
from sqlalchemy import select

from rudcon.db import session_scope
from rudcon.llm import catalogue, openrouter
from rudcon.llm.catalogue import CatalogueError, parse
from rudcon.tables import ModelCall
from tests.fakes import FakeOpenRouter, chat_answer, decision_answer, embedding_answer

GOOD = """
[tasks]
suggest = "a/lang"
chat = "a/lang"
adapt = "a/lang"
judge = "a/decide"
second_opinion = "a/lang"
embedding = "a/embed"

[[models]]
id = "a/lang"
name = "Lang"
maker = "A"
kind = "language"
price_in = 1.0
price_out = 2.0

[[models]]
id = "a/decide"
name = "Decide"
maker = "A"
kind = "decision"
price_in = 0.1

[[models]]
id = "a/embed"
name = "Embed"
maker = "A"
kind = "embedding"
price_in = 0.02
"""


def _write(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "models.toml"
    path.write_text(text)
    return path


# ── The catalogue ─────────────────────────────────────────────────────────────────────


def test_the_shipped_catalogue_is_valid_and_every_task_has_a_fitting_default():
    loaded = catalogue.load()
    assert {"language", "decision", "embedding"} <= {spec.kind for spec in loaded.models.values()}
    assert loaded.defaults["judge"] in {spec.id for spec in loaded.of_kind("decision")}
    assert loaded.defaults["embedding"] == "openai/text-embedding-3-small"


def test_a_small_valid_catalogue_is_read(tmp_path):
    loaded = parse(_write(tmp_path, GOOD))
    assert set(loaded.models) == {"a/lang", "a/decide", "a/embed"}
    assert loaded.models["a/lang"].temperature is False  # not accepted unless said so


@pytest.mark.parametrize(
    ("change", "says"),
    [
        (('kind = "language"', 'kind = "poetry"'), "has kind 'poetry'"),
        (('embedding = "a/embed"', 'embedding = "a/missing"'), "which is not listed"),
        (('judge = "a/decide"', 'judge = "a/lang"'), "judge a language Model"),
        (('provider = "x"', ""), None),
        (("price_in = 1.0", "price_in = -1.0"), "negative price"),
        (('id = "a/decide"', 'id = "a/lang"'), "listed twice"),
        (('chat = "a/lang"\n', ""), "names no Model for chat"),
        (('name = "Lang"', "name = "), "has a mistake"),
    ],
)
def test_a_catalogue_with_a_mistake_says_where(tmp_path, change, says):
    old, new = change
    if says is None:  # an unknown provider
        text = GOOD.replace('kind = "language"', 'kind = "language"\nprovider = "local"', 1)
        says = "only openrouter works so far"
    else:
        text = GOOD.replace(old, new, 1)
    with pytest.raises(CatalogueError) as caught:
        parse(_write(tmp_path, text))
    assert says in caught.value.message


def test_a_missing_catalogue_is_reported(tmp_path):
    with pytest.raises(CatalogueError, match="was not found"):
        parse(tmp_path / "nowhere.toml")


def test_rudcon_will_not_start_with_a_broken_catalogue(tmp_path, monkeypatch, capsys):
    from rudcon.cli import main
    from rudcon.config import get_settings

    monkeypatch.setenv("RUDCON_MODELS_FILE", str(_write(tmp_path, "[[models]]\nid = 3")))
    monkeypatch.setenv("RUDCON_PORT", "18765")
    get_settings.cache_clear()
    catalogue.load.cache_clear()
    assert main(["serve"]) == 1
    assert "Model catalogue models.toml has a mistake" in capsys.readouterr().err


# ── The tasks' Models ─────────────────────────────────────────────────────────────────


def _page(client) -> dict:
    response = client.get("/api/models")
    assert response.status_code == 200
    return response.json()


def _task(client, key: str) -> dict:
    return next(task for task in _page(client)["tasks"] if task["key"] == key)


def test_the_page_lists_every_task_with_its_default_model(client):
    page = _page(client)
    assert [task["key"] for task in page["tasks"]] == [
        "suggest", "chat", "adapt", "judge", "second_opinion", "embedding",
    ]  # fmt: skip
    chat = _task(client, "chat")
    assert chat["model"] == chat["default_model"] == "anthropic/claude-sonnet-5.5"
    assert chat["max_tokens"] == 3000
    assert chat["usage"] == {"calls": 0, "input_tokens": 0, "output_tokens": 0,
                             "reasoning_tokens": 0, "cost_usd": 0.0}  # fmt: skip
    assert _task(client, "judge")["max_tokens"] is None
    assert page["key_set"] is False
    assert page["spending"]["cap_usd"] == 25.0
    assert len(page["catalogue"]) == len(catalogue.load().models)


def test_a_task_gets_another_model_of_the_right_kind(client):
    response = client.patch("/api/models/tasks/chat", json={"model": "openai/gpt-6.2-sol"})
    assert response.status_code == 200
    assert _task(client, "chat")["model"] == "openai/gpt-6.2-sol"

    wrong = client.patch("/api/models/tasks/chat", json={"model": "typesafe/jev-1.14"})
    assert wrong.status_code == 422
    assert "needs a language Model" in wrong.json()["error"]["message"]

    unknown = client.patch("/api/models/tasks/chat", json={"model": "nobody/nothing"})
    assert unknown.status_code == 422
    assert "not in the Model catalogue" in unknown.json()["error"]["message"]


def test_temperature_is_set_only_where_the_model_takes_it(client):
    refused = client.patch("/api/models/tasks/chat", json={"temperature": 0.7})
    assert refused.status_code == 422
    assert "does not accept a temperature" in refused.json()["error"]["message"]

    client.patch("/api/models/tasks/chat", json={"model": "google/gemini-3.8-flash"})
    assert client.patch("/api/models/tasks/chat", json={"temperature": 0.7}).status_code == 200
    assert _task(client, "chat")["temperature"] == 0.7
    assert client.patch("/api/models/tasks/chat", json={"temperature": 2.5}).status_code == 422

    # Back to a Model without temperature: the setting goes with it.
    client.patch("/api/models/tasks/chat", json={"model": "anthropic/claude-haiku-5.5"})
    assert _task(client, "chat")["temperature"] is None


def test_the_page_shows_the_thinking_tokens_per_task_and_per_model(client):
    from rudcon import spending

    with session_scope() as db:
        spending.record_call(
            db,
            task="council",
            model="anthropic/claude-haiku-5.5",
            provider="openrouter",
            output_tokens=900,
            reasoning_tokens=700,
        )
        spending.record_call(
            db,
            task="council",
            model="anthropic/claude-haiku-5.5",
            provider="openrouter",
            output_tokens=200,
        )
        spending.record_call(db, task="chat", model="anthropic/claude-sonnet-5.5",
                             provider="openrouter", output_tokens=500,
                             reasoning_tokens=300)  # fmt: skip
    page = _page(client)
    haiku = next(m for m in page["catalogue"] if m["id"] == "anthropic/claude-haiku-5.5")
    assert (haiku["usage"]["calls"], haiku["usage"]["reasoning_tokens"]) == (2, 700)
    council = next(row for row in page["other_usage"] if row["task"] == "council")
    assert council["reasoning_tokens"] == 700
    assert _task(client, "chat")["usage"]["reasoning_tokens"] == 300


def test_the_length_limit_fits_language_tasks_only(client):
    assert client.patch("/api/models/tasks/adapt", json={"max_tokens": 1800}).status_code == 200
    assert _task(client, "adapt")["max_tokens"] == 1800
    assert client.patch("/api/models/tasks/adapt", json={"max_tokens": 10}).status_code == 422
    refused = client.patch("/api/models/tasks/judge", json={"max_tokens": 1000})
    assert refused.status_code == 422
    assert "has no length limit" in refused.json()["error"]["message"]


def test_an_unknown_task_is_reported(client):
    response = client.patch("/api/models/tasks/poetry", json={"model": "openai/gpt-6.2-sol"})
    assert response.status_code == 404


def test_a_new_embedding_model_makes_every_document_searchable_again(client, monkeypatch):
    from rudcon.config import get_settings
    from rudcon.llm import embeddings
    from tests.conftest import FAKE_KEY
    from tests.fakes import ConceptEmbedder

    monkeypatch.setenv("RUDCON_OPENROUTER_API_KEY", FAKE_KEY)
    get_settings.cache_clear()
    embedder = ConceptEmbedder(model="openai/text-embedding-3-small")
    monkeypatch.setattr(embeddings, "get_embedder", lambda: embedder)
    subject = client.get("/api/subjects").json()[1]["id"]
    client.post(f"/api/subjects/{subject}/documents/note", json={"text": "Cars need service."})
    assert client.get(f"/api/subjects/{subject}/documents").json()[0]["searchable_by_meaning"]

    client.patch("/api/models/tasks/embedding", json={"model": "openai/text-embedding-3-large"})
    [listed] = client.get(f"/api/subjects/{subject}/documents").json()
    assert listed["searchable_by_meaning"] is False
    assert client.get("/api/knowledge/status").json()["embedding_model"] == (
        "openai/text-embedding-3-large"
    )

    embedder.model = "openai/text-embedding-3-large"
    assert client.post(f"/api/subjects/{subject}/meaning").json()["ready"] is True
    [listed] = client.get(f"/api/subjects/{subject}/documents").json()
    assert listed["searchable_by_meaning"] is True


# ── The cap ───────────────────────────────────────────────────────────────────────────


def test_the_cap_is_changed_on_the_page(client):
    response = client.put("/api/spending/cap", json={"cap_usd": 10})
    assert response.status_code == 200
    assert response.json()["cap_usd"] == 10.0
    assert _page(client)["spending"]["cap_usd"] == 10.0
    assert client.put("/api/spending/cap", json={"cap_usd": -1}).status_code == 422


# ── The check ─────────────────────────────────────────────────────────────────────────


def test_the_check_needs_the_key(client):
    response = client.post("/api/models/check", json={})
    assert response.status_code == 409
    assert "RUDCON_OPENROUTER_API_KEY" in response.json()["error"]["message"]


@pytest.fixture
def router(with_key, monkeypatch):
    def install(answers: dict) -> FakeOpenRouter:
        fake = FakeOpenRouter(answers)
        monkeypatch.setattr(openrouter, "TRANSPORT", fake.transport)
        return fake

    return install


def test_the_check_asks_every_kind_of_model_and_keeps_the_results(client, router):
    def by_model(request: httpx.Request) -> httpx.Response:
        import json

        if json.loads(request.content)["model"] == "qwen/qwen3.8-flash":
            return httpx.Response(
                404, json={"error": {"message": "No endpoints found matching your data policy"}}
            )
        return chat_answer("OK")

    fake = router(
        {
            "/v1/chat/completions": [by_model],
            "/v1/embeddings": [embedding_answer()],
            "/alpha/decisions": [decision_answer()],
        }
    )
    response = client.post(
        "/api/models/check",
        json={"models": ["anthropic/claude-haiku-5.5", "qwen/qwen3.8-flash",
                         "openai/text-embedding-3-small", "typesafe/jev-1.14"]},
    )  # fmt: skip
    assert response.status_code == 200
    results = {result["model"]: result for result in response.json()}
    assert results["anthropic/claude-haiku-5.5"]["ok"] is True
    assert results["qwen/qwen3.8-flash"]["ok"] is False
    assert "privacy settings" in results["qwen/qwen3.8-flash"]["message"]
    assert results["openai/text-embedding-3-small"]["ok"] is True
    assert results["typesafe/jev-1.14"]["ok"] is True

    [decision] = fake.bodies("/alpha/decisions")
    assert decision["questions"]["check"]["type"] == "noul"
    assert str(fake.requests[-1].url).startswith("https://openrouter.ai/api/")

    shown = {entry["id"]: entry["check"] for entry in _page(client)["catalogue"]}
    assert shown["qwen/qwen3.8-flash"]["ok"] is False
    assert shown["anthropic/claude-opus-5.5"] is None  # not checked
    with session_scope() as db:
        tasks_logged = set(db.scalars(select(ModelCall.task)))
    assert tasks_logged == {"check"}
    assert {row["task"] for row in _page(client)["other_usage"]} == {"check"}


def test_a_model_that_reasons_past_the_short_allowance_still_counts_as_answering(client, router):
    router({"/v1/chat/completions": [chat_answer("", finish="length")]})
    [result] = client.post("/api/models/check", json={"models": ["openai/gpt-6.2-sol"]}).json()
    assert result["ok"] is True
    assert "reasons before it replies" in result["message"]


def test_the_check_stops_at_the_cap(client, router):
    fake = router({"/v1/chat/completions": [chat_answer()]})
    client.put("/api/spending/cap", json={"cap_usd": 0})
    response = client.post("/api/models/check", json={"models": ["openai/gpt-6.2-sol"]})
    assert response.status_code == 402
    assert response.json()["error"]["action"]["to"] == "/models"
    assert fake.requests == []


# ── Every Model at once: the cheapest, or back to the defaults ────────────────────────


def _seat_models(client) -> list[str]:
    return [seat["model"] for seat in client.get("/api/council/seats").json()["seats"]]


def test_the_cheapest_of_each_kind_is_found_by_the_price_of_a_typical_call():
    from rudcon.llm import all_models

    # Claude Haiku 5.5 and GPT-6 Luna cost the same; Haiku is listed first.
    assert all_models.cheapest("language").id == "anthropic/claude-haiku-5.5"
    assert all_models.cheapest("decision").id == "typesafe/jev-1.14"
    # Qwen3.8 Flash writes for less, but reads for more, so a typical call costs more.
    qwen = catalogue.load().models["qwen/qwen3.8-flash"]
    assert all_models.typical_price(qwen) > all_models.typical_price(
        all_models.cheapest("language")
    )


def test_every_task_and_seat_goes_to_the_cheapest_model_and_back_to_the_defaults(client):
    client.patch("/api/models/tasks/embedding", json={"model": "openai/text-embedding-3-large"})
    client.patch("/api/models/tasks/chat", json={"max_tokens": 2500})
    preview = _page(client)["all_models"]["cheapest"]
    assert [change["what"] for change in preview] == [
        "Suggestions and Sharpen", "Chat", "Adapting", "Second opinions",
        "Council: The Skeptic", "Council: The Spark", "Council: The Editor",
    ]  # fmt: skip
    assert preview[0] == {"what": "Suggestions and Sharpen", "before": "Claude Sonnet 5.5",
                          "after": "Claude Haiku 5.5"}  # fmt: skip
    assert _page(client)["all_models"]["defaults"] == []  # all on the defaults already

    response = client.post("/api/models/all/cheapest")
    assert response.status_code == 200
    assert len(response.json()["changed"]) == 7
    page = _page(client)
    by_key = {task["key"]: task for task in page["tasks"]}
    assert {by_key[key]["model"] for key in ("suggest", "chat", "adapt", "second_opinion")} == {
        "anthropic/claude-haiku-5.5"
    }
    assert by_key["judge"]["model"] == "typesafe/jev-1.14"
    assert by_key["chat"]["max_tokens"] == 2500  # the settings stay
    # Search by meaning is left alone: a new embedding Model empties the meaning index.
    assert by_key["embedding"]["model"] == "openai/text-embedding-3-large"
    assert _seat_models(client) == ["anthropic/claude-haiku-5.5"] * 4 + ["", ""]
    assert page["all_models"]["cheapest"] == []

    assert len(page["all_models"]["defaults"]) == 7
    assert client.post("/api/models/all/defaults").status_code == 200
    by_key = {task["key"]: task for task in _page(client)["tasks"]}
    assert by_key["chat"]["model"] == "anthropic/claude-sonnet-5.5"
    assert by_key["second_opinion"]["model"] == "openai/gpt-6.1-terra"
    assert by_key["embedding"]["model"] == "openai/text-embedding-3-large"
    assert _seat_models(client) == [
        "anthropic/claude-haiku-5.5", "openai/gpt-6-luna", "google/gemini-3.1-flash-lite",
        "deepseek/deepseek-v4.1-flash", "", "",
    ]  # fmt: skip


def test_a_seat_the_author_filled_goes_cheap_but_has_no_default_to_go_back_to(client):
    seats = client.get("/api/council/seats").json()["seats"]
    seats[4] |= {"name": "The Lawyer", "stance": "What could get the author sued?",
                 "model": "openai/gpt-6.2-sol"}  # fmt: skip
    seats[3]["model"] = ""  # The Editor is emptied: it stays empty
    assert client.put("/api/council/seats", json={"seats": seats}).status_code == 200

    client.post("/api/models/all/cheapest")
    assert _seat_models(client) == ["anthropic/claude-haiku-5.5"] * 3 + [
        "", "anthropic/claude-haiku-5.5", "",
    ]  # fmt: skip
    seats = client.get("/api/council/seats").json()["seats"]
    assert (seats[4]["name"], seats[4]["stance"]) == (
        "The Lawyer",
        "What could get the author sued?",
    )
    assert seats[0]["chair"] is True  # the chair stays

    client.post("/api/models/all/defaults")
    assert _seat_models(client)[4] == "anthropic/claude-haiku-5.5"


def test_only_the_two_known_targets_are_accepted(client):
    assert client.post("/api/models/all/strongest").status_code == 422
