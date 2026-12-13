"""Which instructions a Model call was made with is recorded: with the call, with each
version of a draft, and it changes exactly when the shipped instructions change."""

from __future__ import annotations

import re

import pytest
from sqlalchemy import select

from rudcon import prompt_files, prompt_versions, spending
from rudcon.chat import agent as chat_agent
from rudcon.db import session_scope
from rudcon.tables import ChatMessage, ModelCall, PieceVersion, Suggestion
from tests.test_chat import _send, scripted  # noqa: F401  (a fixture)
from tests.test_pieces import _drafted, _finished
from tests.test_suggest import SUGGESTION, _start, run  # noqa: F401  (a fixture)


def test_every_task_with_instructions_has_a_version_of_twelve_characters():
    versions = prompt_versions.all_tasks()
    assert set(versions) == {
        "adapt", "chat", "suggest", "judge", "second_opinion", "council", "search",
    }  # fmt: skip
    assert all(re.fullmatch(r"[0-9a-f]{12}", version) for version in versions.values())
    assert len(set(versions.values())) == len(versions)


def test_a_task_without_instructions_has_none():
    assert prompt_versions.of("embedding") == ""
    assert prompt_versions.of("check") == ""


def test_the_version_stays_while_the_instructions_stay():
    assert prompt_versions.of("adapt") == prompt_versions.of("adapt")
    assert prompt_versions.of("chat") == prompt_versions.of("chat")


# Every prompt file Rudcon ships, and the one task whose instructions it belongs to.
TASK_OF = {
    "adapt": "adapt",
    "chat_system": "chat",
    "review_feedback": "chat",
    "suggest_system": "suggest",
    "sharpen": "suggest",
    "done_check": "suggest",
    "second_opinion": "second_opinion",
    "council": "council",
}


def _task_of(name: str) -> str:
    return TASK_OF.get(name) or TASK_OF[name.partition("_")[0]]


@pytest.mark.parametrize("name", sorted(p.stem for p in prompt_files.PROMPTS.glob("*.txt")))
def test_a_changed_prompt_file_changes_its_tasks_version_only(name):
    before = prompt_versions.all_tasks()
    with prompt_files.in_place_of(name, prompt_files.prompt(name).template + "\nBe brief."):
        after = prompt_versions.all_tasks()
    task = _task_of(name)  # a file no task counts would change nothing, and fail here
    assert after[task] != before[task]
    assert {k: v for k, v in after.items() if k != task} == {
        k: v for k, v in before.items() if k != task
    }
    assert prompt_versions.all_tasks() == before


def test_rules_written_in_code_count_too(monkeypatch):
    before = prompt_versions.of("chat")

    def other_rules(state):
        return [{"role": "system", "content": "Answer in rhyme."}]

    monkeypatch.setattr(chat_agent, "messages", other_rules)
    assert prompt_versions.of("chat") != before


def test_the_authors_own_words_do_not_change_the_version(client):
    before = prompt_versions.of("adapt")
    saved = client.put("/api/settings/voice-guide", json={"text": "Short sentences. No hype."})
    assert saved.status_code == 200 and saved.json()["voice_guide"] == "Short sentences. No hype."
    assert prompt_versions.of("adapt") == before


def test_a_model_call_records_the_version_of_its_tasks_instructions(migrated):
    with session_scope() as db:
        spending.record_call(db, task="adapt", model="test/model", provider="openrouter")
        spending.record_call(db, task="embedding", model="test/embed", provider="openrouter")
    with session_scope() as db:
        recorded = dict(db.execute(select(ModelCall.task, ModelCall.prompts)).all())
    assert recorded == {"adapt": prompt_versions.of("adapt"), "embedding": ""}


def test_each_version_of_a_draft_records_its_model_and_instructions(client, model):
    model()
    piece = _drafted(client, "x", "x_post")
    client.post(f"/api/pieces/{piece['id']}/draft", json={"note": "Make it funnier."})
    with session_scope() as db:
        kept = db.scalars(select(PieceVersion).order_by(PieceVersion.number)).all()
        assert [v.made_by for v in kept] == ["model", "redraft"]
        assert all(v.model == piece["drafted_by"] and v.model for v in kept)
        assert all(v.prompts == prompt_versions.of("adapt") for v in kept)
    shown = client.get(f"/api/pieces/{piece['id']}").json()
    assert {v["prompts"] for v in shown["versions"]["list"]} == {prompt_versions.of("adapt")}


# ── With an answer of the chat and with a Suggestion ──────────────────────────────────


def test_a_finished_answer_of_the_chat_records_its_instructions(client, scripted):  # noqa: F811
    scripted(
        {"use": "web_search", "input": {"searches": ["agent data leaks 2026"]}},
        {"answer": "A 2026 report backs this [W1].", "used": ["W1"]},
    )
    waiting = _send(client, _finished(client), "Recent evidence?", tools=["web_search"]).json()[
        "messages"][1]  # fmt: skip
    with session_scope() as db:
        asked, answer = db.scalars(select(ChatMessage).order_by(ChatMessage.id)).all()
        # Not the Author's message, and not an answer still waiting for the Author.
        assert (asked.role, asked.prompts) == ("author", "")
        assert (answer.status, answer.prompts) == ("waiting", "")
    client.post(f"/api/chat/{waiting['id']}/search", json={"searches": None})
    with session_scope() as db:
        answer = db.get(ChatMessage, waiting["id"])
        assert answer.status == "done" and answer.model
        assert answer.prompts == prompt_versions.of("chat")


def test_a_suggestion_and_a_sharpened_variant_record_their_instructions(client, run):  # noqa: F811
    run({"suggestions": [SUGGESTION]})
    assert _start(client, tools=[]).json()["run"]["status"] == "done"
    run({"variants": [{"title": "A sharper one", "note": "An angle.", "reason": "Clearer."}]})
    idea = client.post("/api/ideas", json={"title": "something about agents"}).json()["id"]
    assert len(client.post(f"/api/ideas/{idea}/sharpen").json()) == 1
    with session_scope() as db:
        kept = db.scalars(select(Suggestion).order_by(Suggestion.id)).all()
        assert [s.kind for s in kept] == ["suggest", "sharpen"]
        assert all(s.model and s.prompts == prompt_versions.of("suggest") for s in kept)
