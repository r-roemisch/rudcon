"""A Tool that fails in a way nobody foresaw does not end the turn or the run (docs/SPEC.md,
section 9): the Model is told and goes on, the Author sees it among the steps, and the
details are in the log. The pause before a web search is no failure and still pauses."""

from __future__ import annotations

import logging
import sqlite3

from rudcon.chat import tools
from tests.test_chat import _send, scripted  # noqa: F401  (a fixture)
from tests.test_pieces import _finished
from tests.test_suggest import SUGGESTION, _start, run  # noqa: F401  (a fixture)


def _locked(*_args, **_kwargs):
    raise sqlite3.OperationalError("database is locked")


def test_an_unforeseen_failure_in_a_tool_is_told_to_the_model_and_the_turn_goes_on(
    client,
    scripted,  # noqa: F811
    monkeypatch,
    caplog,
):
    script = scripted({"use": "ideas", "input": {}}, {"answer": "Without the list: here it is."})
    monkeypatch.setattr(tools, "ideas", _locked)
    with caplog.at_level(logging.ERROR, logger="rudcon.chat.tools"):
        done = _send(client, _finished(client), "Do I have this already?", tools=["ideas"]).json()[
            "messages"][1]  # fmt: skip
    assert done["status"] == "done"  # before: failed, "The answer failed unexpectedly."
    assert done["text"] == "Without the list: here it is."
    assert done["trail"] == ["ideas failed"]
    assert (
        "The Tool failed unexpectedly. Answer with what you have, or use another Tool."
        in script.chat[1]["messages"][1]["content"]
    )
    [logged] = [r for r in caplog.records if r.name == "rudcon.chat.tools"]
    assert logged.getMessage() == "the Tool ideas failed unexpectedly"
    assert "database is locked" in str(logged.exc_info[1])


def test_the_pause_before_a_web_search_is_not_taken_for_a_failure(client, scripted):  # noqa: F811
    script = scripted({"use": "web_search", "input": {"searches": ["agent data leaks 2026"]}})
    waiting = _send(client, _finished(client), "Is there recent evidence?",
                    tools=["web_search"]).json()["messages"][1]  # fmt: skip
    assert waiting["status"] == "waiting"
    assert waiting["search_plan"]["searches"] == ["agent data leaks 2026"]
    assert waiting["trail"] == [] and script.web == []


def test_a_web_search_that_breaks_after_it_was_confirmed_goes_on_too(
    client,
    scripted,  # noqa: F811
    monkeypatch,
):
    async def broken(*_args, **_kwargs):
        raise KeyError("annotations")

    scripted(
        {"use": "web_search", "input": {"searches": ["agent data leaks 2026"]}},
        {"answer": "The web search did not work; from the Core text alone: ..."},
    )
    monkeypatch.setattr(tools, "web_search", broken)
    waiting = _send(client, _finished(client), "Is there recent evidence?",
                    tools=["web_search"]).json()["messages"][1]  # fmt: skip
    confirmed = {"searches": ["agent data leaks 2026"]}
    done = client.post(f"/api/chat/{waiting['id']}/search", json=confirmed).json()["messages"][1]
    assert done["status"] == "done"
    assert done["trail"] == ["web_search failed"]


def test_in_a_run_an_unforeseen_failure_is_told_in_the_runs_own_words(
    client,
    run,  # noqa: F811
    monkeypatch,
):
    script = run({"use": "ideas", "input": {}}, {"suggestions": [{**SUGGESTION, "rests_on": []}]})
    monkeypatch.setattr(tools, "ideas", _locked)
    page = _start(client, tools=["ideas"]).json()
    assert page["run"]["status"] == "done"
    assert page["run"]["trail"] == ["ideas failed"]
    assert len(page["suggestions"]) == 1
    assert (
        "The Tool failed unexpectedly. Write the Suggestions with what you have, or use "
        "another Tool."
    ) in script.chat[1]["messages"][1]["content"]
