"""Saved runs (data/runs.db): a run's steps are kept while it may need them, and forgotten
once it has finished, so the file does not grow without end."""

from __future__ import annotations

import sqlite3

from rudcon import demo, runs
from rudcon.db import session_scope
from rudcon.tables import ChatMessage
from tests import test_chat, test_council
from tests.test_chat import _send
from tests.test_council import _ask
from tests.test_pieces import _finished

# The stand-in Models of the chat's and the Council's tests.
scripted = test_chat.scripted
members = test_council.members

SEARCH = {"use": "web_search", "input": {"searches": ["agent leaks 2026"]}}


def _saved() -> set[str]:
    """The runs with steps in data/runs.db."""
    with sqlite3.connect(runs.checkpoints_file()) as conn:
        try:
            return {t for (t,) in conn.execute("SELECT DISTINCT thread_id FROM checkpoints")}
        except sqlite3.OperationalError:
            return set()


def _thread(answer_id: int) -> str:
    with session_scope() as db:
        return db.get(ChatMessage, answer_id).thread


def test_a_finished_answer_forgets_its_steps_and_a_waiting_one_keeps_them(client, scripted):
    scripted(SEARCH, {"answer": "Here is what the web says."})
    idea = _finished(client)
    waiting = _send(client, idea, "Anything new?", tools=["web_search"]).json()["messages"][1]
    assert waiting["status"] == "waiting" and _thread(waiting["id"]) in _saved()
    done = client.post(f"/api/chat/{waiting['id']}/search", json={"searches": None})
    assert done.json()["messages"][1]["status"] == "done"
    assert _thread(waiting["id"]) not in _saved()


def test_a_council_round_forgets_its_steps_once_done(client, members):
    idea = _finished(client)
    [round_] = _ask(client, idea).json()["rounds"]
    assert round_["status"] == "ready" and len(_saved()) == 1  # waiting for the Author
    [round_] = client.post(f"/api/council/{round_['id']}/discuss").json()["rounds"]
    assert round_["status"] == "done" and _saved() == set()


def test_at_start_the_steps_no_run_needs_are_forgotten(client, scripted):
    scripted(SEARCH)

    def waiting() -> dict:
        idea = _finished(client)
        sent = _send(client, idea, "Anything new?", tools=["web_search"]).json()["messages"][1]
        assert sent["status"] == "waiting"
        return sent

    kept, finished, discarded = waiting(), waiting(), waiting()
    with session_scope() as db:
        db.get(ChatMessage, finished["id"]).status = "done"  # as if finished long ago
    assert client.delete(f"/api/chat/{discarded['id']}").status_code == 200
    assert len(_saved()) == 3

    assert runs.forget_finished() == 2
    assert _saved() == {_thread(kept["id"])}
    assert runs.forget_finished() == 0


def test_an_unfinished_run_in_demo_mode_keeps_its_steps(client, scripted):
    scripted(SEARCH)
    demo.switch(True)
    idea = _finished(client)
    waiting = _send(client, idea, "Anything new?", tools=["web_search"]).json()["messages"][1]
    thread = _thread(waiting["id"])
    demo.switch(False)
    assert runs.forget_finished() == 0 and thread in _saved()
