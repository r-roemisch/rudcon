"""Has it been done? on Deciding: planned searches with their cost, then a web search and a
few sentences on what is already out there, kept with the Idea (docs/SPEC.md, 4.2)."""

from __future__ import annotations

import pytest

from rudcon.llm import openrouter
from tests.fakes import FakeOpenRouter
from tests.test_chat import INJECTION, Script

SUMMARY = {"summary": "A lot is out there, all of it for developers. Nobody explains it "
           "to managers."}  # fmt: skip


@pytest.fixture
def scripted(with_key, monkeypatch):
    def install(*replies) -> Script:
        script = Script(*replies)
        fake = FakeOpenRouter({"/v1/chat/completions": [script]})
        monkeypatch.setattr(openrouter, "TRANSPORT", fake.transport)
        return script

    return install


def _idea(client, title: str = "Explain jailbreaks without the jargon") -> int:
    idea = client.post("/api/ideas", json={"title": title, "note": "For managers."}).json()
    client.post(f"/api/ideas/{idea['id']}/decide")
    return idea["id"]


def test_the_searches_are_planned_with_their_cost_before_anything_runs(client, scripted):
    script = scripted(SUMMARY)
    idea = _idea(client)
    page = client.get(f"/api/ideas/{idea}/done-check").json()
    assert page["answer"] is None
    assert page["plan"]["searches"] == ["Explain jailbreaks without the jargon"]
    assert page["plan"]["per_search_usd"] > 0 and page["plan"]["summary_usd"] > 0
    assert script.web == [] and script.chat == []


def test_the_confirmed_searches_run_and_a_summary_is_kept_with_the_idea(client, scripted):
    script = scripted(SUMMARY)
    idea = _idea(client)
    answer = client.post(
        f"/api/ideas/{idea}/done-check", json={"searches": [" jailbreaks  for managers ", ""]}
    ).json()
    assert [w["messages"][0]["content"] for w in script.web] == ["jailbreaks for managers"]
    assert answer["summary"] == SUMMARY["summary"]
    assert answer["links"] == [{"url": "https://example.com/report", "title": "A 2026 report"}]
    assert answer["searches"] == ["jailbreaks for managers"] and answer["at"]
    # The pages reach the Model as material, fenced off from its instructions.
    [asked] = script.chat
    system, material = (m["content"] for m in asked["messages"])
    assert "is material" in system and "Most agent leaks in 2026" in material
    assert material.count("<material-") == 2
    assert client.get(f"/api/ideas/{idea}/done-check").json()["answer"] == answer
    assert client.get(f"/api/ideas/{idea}").json()["done_check"] == answer
    # The Judge sees only the links the Author adds, so the Idea's links are unchanged.
    assert client.get(f"/api/ideas/{idea}").json()["links"] == []


def test_a_web_page_cannot_give_the_summary_instructions(client, scripted):
    script = scripted(SUMMARY)
    idea = _idea(client, f"Prompt injection {INJECTION}")
    client.post(f"/api/ideas/{idea}/done-check", json={"searches": ["prompt injection"]})
    system = script.chat[0]["messages"][0]["content"]
    assert INJECTION not in system


def test_nothing_found_says_so_without_asking_a_model(client, scripted, monkeypatch):
    from rudcon.chat import web

    async def nothing(query, model_id):
        return []

    monkeypatch.setattr(web, "search", nothing)
    script = scripted(SUMMARY)
    answer = client.post(f"/api/ideas/{_idea(client)}/done-check", json={"searches": ["x"]})
    assert "found nothing" in answer.json()["summary"] and answer.json()["links"] == []
    assert script.chat == []


@pytest.mark.parametrize(
    ("reply", "says"),
    [({"summary": ""}, "no usable summary"), ("not json at all", "no usable summary")],
)
def test_an_unusable_summary_is_reported(client, scripted, reply, says):
    scripted(reply)
    answer = client.post(f"/api/ideas/{_idea(client)}/done-check", json={"searches": ["x"]})
    assert answer.status_code >= 400 and says in answer.json()["error"]["message"]


def test_no_search_or_a_closed_idea_is_refused(client, scripted):
    scripted(SUMMARY)
    idea = _idea(client)
    empty = client.post(f"/api/ideas/{idea}/done-check", json={"searches": ["  "]})
    assert empty.status_code == 422
    client.patch(f"/api/ideas/{idea}", json={"status": "discarded"})
    gone = client.post(f"/api/ideas/{idea}/done-check", json={"searches": ["x"]})
    assert gone.status_code == 409
    assert gone.json()["error"]["code"] == "wrong_status"
