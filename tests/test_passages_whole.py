"""A passage of the Knowledge base reaches a Model whole, and a text that is cut for a Model
is marked as cut (docs/SPEC.md, section 6.7). Before, a passage longer than 1,200
characters lost its end and was still cited as the passage."""

from __future__ import annotations

import asyncio
import json

import pytest

from rudcon import done_check
from rudcon.chat import tools, web
from rudcon.council import flow
from rudcon.db import session_scope
from rudcon.fence import Fence
from rudcon.knowledge.text import CUT_MARK, LONGEST_PASSAGE, cut, split_passages
from rudcon.tables import ChatMessage
from tests.test_chat import _send, scripted  # noqa: F401  (a fixture)
from tests.test_pieces import _finished

# One paragraph of about 1,700 characters: the splitter keeps it as one passage. What
# answers the question is its last sentence, beyond the old cut at 1,200.
FILLER = "Agents read mail, browse pages and call other programs on the author's behalf. "
ANSWER = "The defence that held in every test was the rule of two."
LONG_PARAGRAPH = FILLER * 21 + ANSWER


def _long_note(client) -> int:
    subject = client.get("/api/subjects").json()[1]["id"]
    client.post(
        f"/api/subjects/{subject}/documents/note",
        json={"title": "Field notes", "origin": "someone_else", "text": LONG_PARAGRAPH},
    )
    return subject


def test_the_long_paragraph_is_one_passage_longer_than_the_old_cut():
    [passage] = split_passages(LONG_PARAGRAPH)
    assert 1200 < len(passage) <= LONGEST_PASSAGE


def test_a_long_passage_is_found_whole(client):
    subject = _long_note(client)
    found = asyncio.run(tools.search_subjects([subject], "rule of two defence", 1))
    [passage] = found.passages
    assert passage["text"] == LONG_PARAGRAPH
    assert passage["text"].endswith(ANSWER) and CUT_MARK not in found.text


def test_a_long_passage_reaches_the_chats_model_whole(client, scripted):  # noqa: F811
    subject = _long_note(client)
    script = scripted(
        {"use": "knowledge_base", "input": {"query": "rule of two defence"}},
        {"answer": "The rule of two held in every test [P1].", "used": ["P1"]},
    )
    idea = _finished(client)
    client.patch(f"/api/ideas/{idea}", json={"subject_id": subject})
    answer = _send(client, idea, "Which defence held?").json()["messages"][1]
    assert ANSWER in script.chat[1]["messages"][1]["content"]  # before: cut off before it
    assert answer["sources"][0]["text"].endswith(ANSWER)


@pytest.mark.parametrize(
    "text",
    [
        "word " * 2000,  # one paragraph without a sentence end
        "x" * 5000,  # no space to cut at
        ("A sentence of middling length that goes on for a while. " * 60 + "\n\n") * 3,
        "Short.\n\n" + "y" * 1800 + "\n\n" + "Another short one.",
    ],
)
def test_no_passage_is_longer_than_what_a_model_is_given(text):
    assert max(len(p) for p in split_passages(text)) <= LONGEST_PASSAGE
    assert tools.PASSAGE_CHARS >= LONGEST_PASSAGE


def test_a_cut_text_is_marked_and_a_whole_one_is_not():
    assert cut("short", 10) == "short"
    assert cut("exactly ten", 11) == "exactly ten"
    assert cut("one two three four", 8) == "one two" + CUT_MARK


def test_a_web_page_cut_for_the_model_is_marked_as_cut(monkeypatch):
    async def search(query, model_id):
        return [
            {"url": "https://example.com/long", "title": "A long page", "content": "a" * 2000},
            {"url": "https://example.com/short", "title": "A short page", "content": "All of it."},
        ]

    monkeypatch.setattr(web, "search", search)
    found = asyncio.run(tools.web_search(["agent leaks"], "anthropic/claude-sonnet-5.5", 1))
    long_page, short_page = found.passages
    assert long_page["text"] == "a" * tools.WEB_CHARS + CUT_MARK
    assert short_page["text"] == "All of it."


def test_the_done_check_marks_a_page_it_cut(monkeypatch):
    asked: list[list[dict]] = []

    async def complete(task, messages, **_kwargs):
        asked.append(messages)
        return type("Answer", (), {"text": json.dumps({"summary": "Much is out there."})})()

    monkeypatch.setattr(done_check.language, "complete", complete)
    pages = [{"url": "https://example.com/long", "title": "A long page", "content": "b" * 2000}]
    asyncio.run(done_check._sum_up("An Idea", "", pages))
    assert "b" * done_check.PAGE_CHARS + CUT_MARK in asked[0][1]["content"]


def test_the_council_is_shown_a_long_passage_marked_as_cut(client):
    idea = _finished(client)
    sources = [{"id": "P1", "title": "Field notes", "text": LONG_PARAGRAPH}]
    with session_scope() as db:
        db.add(ChatMessage(idea_id=idea, role="model", text="See [P1].", model="m", status="done",
                           sources=json.dumps(sources)))  # fmt: skip
        db.flush()
        material = flow._material(db, idea, 1, Fence())
    assert f"[P1] Field notes: {cut(LONG_PARAGRAPH, flow.SOURCE_CHARS)}" in material
    assert LONG_PARAGRAPH[: flow.SOURCE_CHARS].rstrip() + CUT_MARK in material
