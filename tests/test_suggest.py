"""Suggestion runs and Sharpen, against a scripted stand-in Model."""

from __future__ import annotations

import pytest

from rudcon.chat import tools
from rudcon.db import session_scope
from rudcon.llm import openrouter
from rudcon.suggest import agent, service
from rudcon.tables import SuggestionRun
from tests.fakes import FakeOpenRouter, count_tool_runs, decider, stop_at_model_call
from tests.test_chat import Script, stop_during_the_second_search
from tests.test_pieces import _finished

SUGGESTION = {
    "title": "What an AI agent can do with your inbox, in one picture",
    "note": "Draw the three ingredients as a triangle and show which edge to cut.",
    "reason": "Your published texts explain it in words; nobody has shown it.",
    "subject": "AI security",
}


@pytest.fixture
def run(with_key, monkeypatch):
    def install(*decisions) -> Script:
        script = Script(*decisions)
        fake = FakeOpenRouter({"/v1/chat/completions": [script], "/alpha/decisions": [decider]})
        monkeypatch.setattr(openrouter, "TRANSPORT", fake.transport)
        return script

    return install


def _start(client, tools=("ideas", "knowledge_base"), subjects=()):
    return client.post(
        "/api/suggestions/run", json={"tools": list(tools), "subjects": list(subjects)}
    )


def test_a_run_uses_the_tools_and_says_what_each_suggestion_rests_on(client, run):
    subject = next(s for s in client.get("/api/subjects").json() if s["name"] == "AI security")
    added = client.post(
        f"/api/subjects/{subject['id']}/documents/note",
        json={
            "title": "Agent notes",
            "text": "Agents read inboxes and web pages.",
            "origin": "mine",
        },
    ).json()
    published = _finished(client)
    script = run(
        {"use": "ideas", "input": {}},
        {"use": "knowledge_base", "input": {"query": "agents inboxes"}},
        {"suggestions": [{**SUGGESTION, "rests_on": ["P1", f"Idea {published}"]}]},
    )
    page = _start(client, subjects=[subject["id"]]).json()
    assert page["run"]["status"] == "done"
    assert page["run"]["trail"] == [
        "Read the list of Ideas",
        "Searched the Knowledge base for “agents inboxes”",
    ]
    [item] = page["suggestions"]
    assert item["title"] == SUGGESTION["title"] and item["subject_id"] == subject["id"]
    kinds = [(r["kind"], r.get("document_id") or r.get("idea_id")) for r in item["rests_on"]]
    assert kinds == [("document", added["document"]["id"]), ("idea", published)]
    assert item["rests_on"][1]["title"] == "Why agents leak data"
    system = script.chat[0]["messages"][0]["content"]
    assert "Never repeat an Idea the author already has" in system
    assert "- web_search" not in system and "- ideas:" in system
    assert "AI security" in script.chat[0]["messages"][1]["content"]
    assert "AI development" not in script.chat[0]["messages"][1]["content"]


def test_a_run_keeps_the_length_limit_set_on_the_models_page(client, run):
    client.patch("/api/models/tasks/suggest", json={"max_tokens": 2345})
    script = run({"suggestions": [SUGGESTION]})
    assert _start(client).json()["run"]["status"] == "done"
    assert {body["max_tokens"] for body in script.chat} == {2345}


def test_a_web_search_waits_then_an_accepted_suggestion_keeps_its_sources(client, run):
    script = run(
        {"use": "web_search", "input": {"searches": ["agent security 2026"]}},
        {"suggestions": [{**SUGGESTION, "rests_on": ["W1"]}]},
    )
    waiting = _start(client, tools=["web_search"]).json()
    assert waiting["run"]["status"] == "waiting"
    assert waiting["run"]["search_plan"]["searches"] == ["agent security 2026"]
    assert script.web == []
    assert _start(client).status_code == 409  # one run at a time
    page = client.post(
        f"/api/suggestions/runs/{waiting['run']['id']}/search",
        json={"searches": ["agent security news"]},
    ).json()
    assert script.web[0]["messages"][0]["content"] == "agent security news"
    [item] = page["suggestions"]
    assert item["rests_on"][0]["url"] == "https://example.com/report"

    idea_id = client.post(f"/api/suggestions/{item['id']}/accept").json()["idea_id"]
    [idea] = [
        i
        for i in client.get("/api/ideas", params={"status": "open"}).json()["ideas"]
        if i["id"] == idea_id
    ]
    assert idea["title"] == SUGGESTION["title"]
    assert idea["note"].endswith("Why now: " + SUGGESTION["reason"])
    assert idea["links"] == [{"url": "https://example.com/report", "title": "A 2026 report"}]
    assert client.get("/api/suggestions").json()["suggestions"] == []
    assert client.post(f"/api/suggestions/{item['id']}/accept").status_code == 409


def test_a_dismissed_suggestion_leaves_the_list(client, run):
    run({"suggestions": [SUGGESTION, {**SUGGESTION, "title": "Another"}]})
    first, second = _start(client, tools=[]).json()["suggestions"]
    assert client.post(f"/api/suggestions/{second['id']}/dismiss").status_code == 204
    assert [s["id"] for s in client.get("/api/suggestions").json()["suggestions"]] == [first["id"]]


def test_suggestion_runs_do_not_judge(client, run):
    script = run({"suggestions": [SUGGESTION]})
    page = _start(client, tools=["judge", "ideas"]).json()
    assert "judge" not in [t["key"] for t in page["tools"]]
    [item] = page["suggestions"]
    assert "verdict" not in item
    assert client.post(f"/api/suggestions/{item['id']}/judge", json={}).status_code == 404
    system = script.chat[0]["messages"][0]["content"]
    assert "in at most 15 words. Count them" in system


def test_suggestions_come_in_groups_by_run_and_an_older_group_can_be_set_aside(client, run):
    from tests.test_feedback import _all

    run({"suggestions": [SUGGESTION, {**SUGGESTION, "title": "Older, second"}]},
        {"suggestions": [{**SUGGESTION, "title": "Newer"}]})  # fmt: skip
    older = _start(client, tools=[]).json()["suggestions"]
    page = _start(client, tools=[]).json()
    titles = [s["title"] for s in page["suggestions"]]
    assert titles == ["Newer", "Older, second", SUGGESTION["title"]]
    newer_run, older_run = page["suggestions"][0]["run_id"], older[0]["run_id"]
    assert newer_run != older_run and all(s["run_at"] for s in page["suggestions"])

    page = client.post(f"/api/suggestions/runs/{older_run}/set-aside").json()
    assert [s["title"] for s in page["suggestions"]] == ["Newer"]
    assert _all("suggestion") == []  # set aside unread: no Feedback
    assert client.post(f"/api/suggestions/{older[0]['id']}/accept").status_code == 409


def test_dropping_an_accepted_suggestion_names_the_model_that_suggested_it(client, run):
    from tests.test_feedback import _all

    run({"suggestions": [SUGGESTION]})
    [item] = _start(client, tools=[]).json()["suggestions"]
    idea = client.post(f"/api/suggestions/{item['id']}/accept").json()["idea_id"]
    client.post(f"/api/ideas/{idea}/decide")
    client.post(f"/api/ideas/{idea}/drop", json={"reason": "Too broad."})
    [dropped] = _all("drop")
    assert dropped["model"] == item["model"] and dropped["value"]["suggested"] is True


def test_no_usable_suggestions_fails_the_run_with_a_reason(client, run):
    run({"suggestions": [{"note": "no title"}]})
    page = _start(client, tools=[]).json()
    assert page["run"]["status"] == "failed"
    assert "no usable Suggestions" in page["run"]["error"]


def test_a_run_cut_off_by_a_restart_carries_on_from_its_saved_step(client, run, monkeypatch):
    script = run({"use": "ideas", "input": {}}, {"suggestions": [SUGGESTION]})
    _finished(client)
    runs = count_tool_runs(monkeypatch, tools, "ideas")
    stop_at_model_call(monkeypatch, agent, 2)  # after the Tool has run
    run_id = _start(client, tools=["ideas"]).json()["run"]["id"]
    with session_scope() as db:  # what a Rudcon that stopped mid-run leaves behind
        db.get(SuggestionRun, run_id).status = "working"
    assert service.recover_interrupted() == 1
    assert client.get("/api/suggestions").json()["run"]["status"] == "interrupted"

    page = client.post(f"/api/suggestions/runs/{run_id}/resume").json()
    assert page["run"]["status"] == "done" and len(page["suggestions"]) == 1
    # From the saved step: the Tool is not run again, and its outcome is still there.
    assert runs == [1] and page["run"]["trail"] == ["Read the list of Ideas"]
    assert "Why agents leak data" in script.chat[-1]["messages"][1]["content"]
    assert len(script.chat) == 2


def test_a_web_search_cut_off_after_it_was_confirmed_is_asked_for_again_on_resume(
    client, run, monkeypatch
):
    script = run(
        {"use": "web_search", "input": {"searches": ["first search", "second search"]}},
        {"suggestions": [{**SUGGESTION, "rests_on": ["W1"]}]},
    )
    run_id = _start(client, tools=["web_search"]).json()["run"]["id"]
    with monkeypatch.context() as stopping:
        stop_during_the_second_search(stopping)
        confirmed = {"searches": ["first search", "second search"]}
        client.post(f"/api/suggestions/runs/{run_id}/search", json=confirmed)
    with session_scope() as db:  # what a Rudcon that stopped mid-run leaves behind
        db.get(SuggestionRun, run_id).status = "working"
    assert service.recover_interrupted() == 1
    assert len(script.web) == 1  # the first search, before the stop

    again = client.post(f"/api/suggestions/runs/{run_id}/resume").json()["run"]
    # Nothing is searched, or paid for, a second time unasked: the plan is shown again.
    assert again["status"] == "waiting" and len(script.web) == 1
    assert again["search_plan"]["searches"] == ["first search", "second search"]
    page = client.post(
        f"/api/suggestions/runs/{run_id}/search", json={"searches": ["second search"]}
    ).json()
    assert page["run"]["status"] == "done" and len(script.web) == 2


# ── Sharpen ───────────────────────────────────────────────────────────────────────────


def test_sharpen_offers_variants_and_accepting_one_rewrites_the_idea(client, run):
    variants = [
        {"title": f"Variant {n}", "note": f"Angle {n}.", "reason": "Sharper."} for n in (1, 2, 3, 4)
    ]
    script = run({"variants": variants})
    idea = client.post("/api/ideas", json={"title": "something about agents"}).json()["id"]
    client.patch(f"/api/ideas/{idea}", json={"note": "maybe security?"})
    offered = client.post(f"/api/ideas/{idea}/sharpen").json()
    assert [v["title"] for v in offered] == ["Variant 1", "Variant 2", "Variant 3"]
    assert "something about agents" in script.chat[0]["messages"][1]["content"]
    client.post(f"/api/suggestions/{offered[1]['id']}/accept")
    [rewritten] = [
        i
        for i in client.get("/api/ideas", params={"status": "open"}).json()["ideas"]
        if i["id"] == idea
    ]
    assert rewritten["title"] == "Variant 2"
    assert rewritten["note"] == "Angle 2.\n\nOriginally: something about agents\nmaybe security?"
    assert client.get(f"/api/ideas/{idea}/sharpen").json() == []  # the others are set aside


def test_a_ticked_web_search_is_always_planned_before_the_suggestions(client, run):
    script = run({"suggestions": [{**SUGGESTION, "rests_on": ["W1"]}]})
    waiting = _start(client, tools=["web_search"]).json()
    # The Model wrote Suggestions at once; the run plans the searches first all the same.
    assert waiting["run"]["status"] == "waiting"
    assert waiting["run"]["search_plan"]["searches"]
    assert "use web_search before you write" in script.chat[0]["messages"][0]["content"]
    page = client.post(
        f"/api/suggestions/runs/{waiting['run']['id']}/search", json={"searches": None}
    ).json()
    assert page["run"]["status"] == "done"
    assert page["run"]["trail"] == ["Skipped the web search"]
    assert len(page["suggestions"]) == 1
