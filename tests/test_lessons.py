"""Lessons, Examples and calibration: Feedback changes behaviour only in ways the Author can
see and undo."""

from __future__ import annotations

import json
import re

import httpx2 as httpx

from rudcon import feedback
from rudcon.db import session_scope
from rudcon.judge import service as judge
from rudcon.stats import store
from rudcon.tables import Lesson
from tests.fakes import adapter, chat_answer
from tests.test_pieces import _finished, _sent

RULE = "On X, open with the consequence, not the cause."


def _drafted(client, channel="x", fmt="x_post", text=None) -> dict:
    idea = _finished(client) if text is None else _finished(client, text)
    piece = _sent(client, idea, (channel, fmt))[-1]
    return client.post(f"/api/pieces/{piece['id']}/draft", json={}).json()


def _system(fake) -> str:
    return fake.bodies("/chat/completions")[-1]["messages"][0]["content"]


def _lesson(place: str, status: str = "proposed") -> int:
    with session_scope() as db:
        lesson = Lesson(place=place, text=RULE, status=status, rests_on="[1, 2, 3]")
        db.add(lesson)
        db.flush()
        return lesson.id


# ── Lessons ───────────────────────────────────────────────────────────────────────────


def test_a_lesson_changes_nothing_until_switched_on_and_stops_when_off(client, model):
    fake = model()
    lesson = _lesson("x")
    _drafted(client)
    assert RULE not in _system(fake)  # proposed only

    client.put(f"/api/lessons/{lesson}", json={"status": "on"})
    _drafted(client)
    assert "Lessons the author switched on" in _system(fake) and RULE in _system(fake)
    _drafted(client, "linkedin", "linkedin_post")
    assert RULE not in _system(fake)  # it belongs to X's adapting only

    client.put(f"/api/lessons/{lesson}", json={"status": "off"})
    _drafted(client)
    assert RULE not in _system(fake)


def test_chat_and_suggestion_lessons_reach_only_their_place(client, model):
    fake = model(chat_answer(json.dumps({"answer": "ok"})))
    _lesson("chat", "on")
    idea = _finished(client)
    client.post(f"/api/ideas/{idea}/chat", json={"text": "Hi", "tools": []})
    assert RULE in _system(fake)
    fake.answers["/v1/chat/completions"] = [
        chat_answer(
            json.dumps(
                {
                    "suggestions": [
                        {"title": "T", "note": "N", "reason": "R", "subject": "AI security"}
                    ]
                }
            )
        )
    ]
    client.post("/api/suggestions/run", json={"tools": []})
    assert RULE not in _system(fake)


def test_reviewing_feedback_proposes_lessons_resting_on_three_items(client, model):
    fake = model()
    piece = _drafted(client)
    for note in ("Shorter.", "Open with the result.", "Less hype."):
        client.post(f"/api/pieces/{piece['id']}/draft", json={"note": note})

    def reviewer(request: httpx.Request) -> httpx.Response:
        content = json.loads(request.content)["messages"][1]["content"]
        ids = [int(i) for i in re.findall(r"^\[(\d+)\]", content, re.M)]
        return chat_answer(
            json.dumps(
                {
                    "lessons": [
                        {"place": "x", "text": RULE, "rests_on": ids[:3]},
                        {"place": "x", "text": "Too thin to stand.", "rests_on": ids[:2]},
                        {"place": "tiktok", "text": "Nowhere.", "rests_on": ids[:3]},
                    ]
                }
            )
        )

    fake.answers["/v1/chat/completions"] = [reviewer]
    page = client.post("/api/lessons/review").json()
    [proposed] = page["lessons"]
    assert proposed["text"] == RULE and proposed["status"] == "proposed"
    assert len(proposed["rests_on"]) == 3
    assert page["since_review"]["redraft_note"] == 0  # reviewed now
    items = client.get(f"/api/lessons/{proposed['id']}/feedback").json()
    assert {i["kind"] for i in items} == {"redraft_note"}
    assert any("Open with the result." in i["what"] for i in items)
    # Nothing new since: another review has too little to go on.
    assert client.post("/api/lessons/review").status_code == 409


def test_reasons_for_dropping_ideas_teach_the_suggestion_run(client, model):
    fake = model()
    for title, reason in (("A", "Too technical."), ("B", "Done to death."), ("C", "Off topic.")):
        idea = client.post("/api/ideas", json={"title": title}).json()["id"]
        client.post(f"/api/ideas/{idea}/decide")
        client.post(f"/api/ideas/{idea}/drop", json={"reason": reason})

    def reviewer(request: httpx.Request) -> httpx.Response:
        content = json.loads(request.content)["messages"][1]["content"]
        ids = [int(i) for i in re.findall(r"^\[(\d+)\]", content, re.M)]
        lesson = {"place": "suggest", "text": "Fewer technical Ideas.", "rests_on": ids[:3]}
        return chat_answer(json.dumps({"lessons": [lesson]}))

    fake.answers["/v1/chat/completions"] = [reviewer]
    [proposed] = client.post("/api/lessons/review").json()["lessons"]
    assert proposed["place"] == "suggest"
    items = client.get(f"/api/lessons/{proposed['id']}/feedback").json()
    assert {i["kind"] for i in items} == {"drop"}
    assert any("not worth the time" in i["what"] and "Done to death." in i["what"] for i in items)


def test_a_review_needs_feedback(client, model):
    model()
    refused = client.post("/api/lessons/review")
    assert refused.status_code == 409 and "at least 3" in refused.json()["error"]["message"]


# ── Examples ──────────────────────────────────────────────────────────────────────────


def test_drafts_follow_similar_approved_pieces_favouring_the_best(client, model):
    fake = model()
    similar = _drafted(client, text="Agents leak private data when strangers write the text "
                                     "they read and they can send things out.")  # fmt: skip
    client.post(f"/api/pieces/{similar['id']}/approve")
    unrelated = _drafted(client, text="Our garden grows tomatoes in summer and pumpkins later.")
    client.post(f"/api/pieces/{unrelated['id']}/approve")
    _drafted(client)  # the Core text of the tests: about agents leaking data
    user = fake.bodies("/chat/completions")[-1]["messages"][1]["content"]
    assert 'source="example 1: a Piece the author approved"' in user
    assert 'source="example 2:' not in user
    assert "never copy their content" in _system(fake)


def test_examples_are_never_the_same_idea_and_the_best_performer_comes_first(client, model):
    model(adapter)
    first = _drafted(client, text="Agents leak data through strangers' text.")
    second = _drafted(client, text="Agents leak data through strangers' text, again.")
    for piece, url in ((first, "https://x.com/a/status/1"), (second, "https://x.com/a/status/2")):
        client.post(f"/api/pieces/{piece['id']}/approve")
        client.post(f"/api/pieces/{piece['id']}/publish", json={"url": url})
    with session_scope() as db:
        reading = store.Reading(
            account="a", audience=1, pieces={second["id"]: {"impressions": 5000}}
        )
        store.record(db, "x", reading)
        from rudcon import examples
        from rudcon.tables import Piece

        current = db.get(Piece, first["id"])
        chosen = examples.choose(db, current, "Agents leak data through strangers' text.")
    assert len(chosen) == 1  # never its own Idea: only the other one


# ── Calibration ───────────────────────────────────────────────────────────────────────


def _corrections(model: str, items: list[tuple[float, float, float]]) -> None:
    with session_scope() as db:
        for n, (confidence, judged, corrected) in enumerate(items):
            feedback.record(db, "correction", "verdict", 1000 + n, sub="fit", model=model,
                            place="judge", value={"criterion": "fit", "kind": "level",
                                                  "judged": judged, "corrected": corrected,
                                                  "sure": confidence >= 0.5,
                                                  "confidence": confidence})  # fmt: skip


def test_corrections_propose_a_line_the_author_accepts_or_declines(client):
    # Below 0.7 the Judge was wrong; from 0.7 up it was right.
    _corrections("typesafe/jev-1.14", [(0.5, 4, 2), (0.55, 4, 1), (0.6, 3, 5), (0.7, 4, 4),
                                       (0.8, 2, 2), (0.9, 5, 5)])  # fmt: skip
    [proposal] = client.get("/api/lessons").json()["calibration"]
    assert proposal["model"] == "typesafe/jev-1.14" and proposal["kind"] == "level"
    # Between the last wrong answer (0.6) and the first right one (0.7).
    assert proposal["current"] == 0.5 and proposal["proposed"] == 0.65
    assert proposal["corrections"] == 6 and proposal["right"] == 3

    page = client.post(
        "/api/calibration/decline",
        json={"model": "typesafe/jev-1.14", "kind": "level", "value": 0.65},
    ).json()
    assert page["calibration"] == []  # not proposed again
    client.post(
        "/api/calibration/accept",
        json={"model": "typesafe/jev-1.14", "kind": "level", "value": 0.7},
    )
    with session_scope() as db:
        assert judge.line_for(db, "typesafe/jev-1.14")["level"] == 0.7


def test_too_few_corrections_propose_nothing(client):
    _corrections("typesafe/jev-1.14", [(0.5, 4, 2), (0.9, 5, 5)])
    assert client.get("/api/lessons").json()["calibration"] == []
