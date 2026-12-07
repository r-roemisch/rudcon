"""Feedback: each action of the Author leaves the right Feedback behind, kept with what it
refers to and the Model it is about."""

from __future__ import annotations

import json

from sqlalchemy import select

from rudcon.db import session_scope
from rudcon.tables import ChatMessage, Feedback, Verdict
from tests.fakes import DRAFTS, chat_answer
from tests.test_judge import _idea
from tests.test_pieces import _finished, _read, _sent


def _all(kind: str | None = None) -> list[dict]:
    with session_scope() as db:
        query = select(Feedback).order_by(Feedback.id)
        if kind:
            query = query.where(Feedback.kind == kind)
        return [
            {"kind": f.kind, "target": f.target, "target_id": f.target_id, "sub": f.sub,
             "model": f.model, "place": f.place, "value": json.loads(f.value)}
            for f in db.scalars(query)
        ]  # fmt: skip


def _drafted(client, channel="x", fmt="x_post") -> dict:
    piece = _sent(client, _finished(client), (channel, fmt))[-1]
    return client.post(f"/api/pieces/{piece['id']}/draft", json={}).json()


def _thumb(client, target, target_id, up, sub="", reason=""):
    return client.put(
        "/api/feedback/thumbs",
        json={"target": target, "target_id": target_id, "sub": sub, "up": up, "reason": reason},
    )


# ── Thumbs ────────────────────────────────────────────────────────────────────────────


def test_a_thumb_on_a_draft_is_kept_changed_and_taken_back(client, model):
    model()
    piece = _drafted(client)
    assert _thumb(client, "piece", piece["id"], True).json()["thumb"] == {"up": True, "reason": ""}
    _thumb(client, "piece", piece["id"], False, reason="Too salesy.")
    [given] = _all("thumb")
    assert given["model"] == "anthropic/claude-sonnet-5.5" and given["place"] == "x"
    assert given["value"]["up"] is False and given["value"]["reason"] == "Too salesy."
    assert client.get(f"/api/pieces/{piece['id']}").json()["thumb"]["up"] is False
    _thumb(client, "piece", piece["id"], None)
    assert _all("thumb") == []


def test_thumbs_on_chat_answers_and_council_opinions_name_their_model(client, model):
    fake = model()
    idea = _finished(client)
    fake.answers["/v1/chat/completions"] = [chat_answer(json.dumps({"answer": "Shorter."}))]
    page = client.post(f"/api/ideas/{idea}/chat", json={"text": "Help", "tools": []}).json()
    answer = page["messages"][1]
    _thumb(client, "chat_message", answer["id"], True)
    assert client.get(f"/api/ideas/{idea}/chat").json()["messages"][1]["thumb"]["up"] is True

    fake.answers["/v1/chat/completions"] = [chat_answer("It drags in the middle.")]
    asked = {"question": "Worth it?", "seats": [2]}
    [round_] = client.post(f"/api/ideas/{idea}/council", json=asked).json()["rounds"]
    _thumb(client, "council_round", round_["id"], False, sub="2", reason="Vague.")
    council = [f for f in _all("thumb") if f["target"] == "council_round"][0]
    assert council["model"] == "openai/gpt-6-luna" and council["place"] == "council"
    assert council["value"]["seat_name"] == "The Skeptic"
    shown = client.get(f"/api/ideas/{idea}/council").json()["rounds"][0]["opinions"][0]
    assert shown["thumb"] == {"up": False, "reason": "Vague."}
    assert _thumb(client, "council_round", round_["id"], True, sub="5").status_code == 404


def test_the_models_page_counts_thumbs_per_model_and_per_seat(client, model):
    model()
    first, second = _drafted(client), _drafted(client)
    _thumb(client, "piece", first["id"], True)
    _thumb(client, "piece", second["id"], False)
    page = client.get("/api/feedback/models").json()
    assert page["models"] == [{"model": "anthropic/claude-sonnet-5.5",
                               "name": "Claude Sonnet 5.5", "up": 1, "down": 1}]  # fmt: skip


# ── Collected without extra work ──────────────────────────────────────────────────────


def test_approving_an_edited_draft_keeps_what_was_changed(client, model):
    model()
    piece = _drafted(client)
    edit = {"fields": {"text": "My own words."}, "base_revision": piece["revision"]}
    client.put(f"/api/pieces/{piece['id']}", json=edit)
    client.post(f"/api/pieces/{piece['id']}/approve")
    [edit] = _all("edit")
    assert edit["place"] == "x" and edit["model"] == "anthropic/claude-sonnet-5.5"
    assert edit["value"]["changed"] == ["text"]
    assert edit["value"]["first"]["text"] == DRAFTS["X post"]["text"]
    assert edit["value"]["approved"]["text"] == "My own words."


def test_approving_an_untouched_draft_leaves_no_edit(client, model):
    model()
    piece = _drafted(client)
    client.post(f"/api/pieces/{piece['id']}/approve")
    assert _all("edit") == []


def test_a_redraft_note_is_feedback_on_the_draft_it_replaces(client, model):
    model()
    piece = _drafted(client, "linkedin", "linkedin_post")
    client.post(f"/api/pieces/{piece['id']}/draft", json={"note": "Less formal."})
    [note] = _all("redraft_note")
    assert note["place"] == "linkedin" and note["value"]["note"] == "Less formal."
    client.post(f"/api/pieces/{piece['id']}/draft", json={})  # no note, no Feedback
    assert len(_all("redraft_note")) == 1


def test_deciding_on_suggestions_is_kept(client, model):
    from tests.test_suggest import SUGGESTION

    fake = model()
    fake.answers["/v1/chat/completions"] = [
        chat_answer(json.dumps({"suggestions": [SUGGESTION, {**SUGGESTION, "title": "Second"}]}))
    ]
    page = client.post("/api/suggestions/run", json={"tools": []}).json()
    first, second = page["suggestions"]
    client.post(f"/api/suggestions/{first['id']}/accept")
    client.post(f"/api/suggestions/{second['id']}/dismiss")
    decided = {f["value"]["title"]: f["value"]["decision"] for f in _all("suggestion")}
    assert decided == {first["title"]: "accepted", second["title"]: "dismissed"}
    assert all(f["place"] == "suggest" for f in _all("suggestion"))


def test_correcting_a_verdict_is_kept_with_what_the_judge_said(client, model):
    model()
    verdict = client.post(f"/api/ideas/{_idea(client)}/judge", json={"criteria": ["fit"]}).json()
    url = f"/api/verdicts/{verdict['id']}/correction"
    client.put(url, json={"criterion": "fit", "value": 2})
    client.put(url, json={"criterion": "fit", "value": 1})
    [correction] = _all("correction")
    assert correction["sub"] == "fit" and correction["place"] == "judge"
    assert correction["model"] == "typesafe/jev-1.14"
    assert correction["value"]["judged"] == 3.8 and correction["value"]["corrected"] == 1
    assert correction["value"]["sure"] is True
    client.put(url, json={"criterion": "fit", "value": None})
    assert _all("correction") == []


def test_feedback_is_counted_since_the_last_review(client, model):
    model()
    piece = _drafted(client)
    _thumb(client, "piece", piece["id"], True)
    client.post(f"/api/pieces/{piece['id']}/draft", json={"note": "Shorter."})
    since_review = client.get("/api/lessons").json()["since_review"]
    assert since_review["thumb"] == 1 and since_review["redraft_note"] == 1
    assert since_review["edit"] == 0


# ── What was removed ──────────────────────────────────────────────────────────────────


def test_a_new_piece_with_a_withdrawn_ones_number_starts_clean(client, model):
    model()
    idea = _finished(client)
    old = _sent(client, idea, ("x", "x_post"))[-1]
    client.post(f"/api/pieces/{old['id']}/draft", json={})
    assert _read(client, old["id"])["ai_written"] is not None  # every draft is read for it
    _thumb(client, "piece", old["id"], False, reason="Too salesy.")
    client.post(f"/api/pieces/{old['id']}/draft", json={"note": "Calmer."})
    _read(client, old["id"])
    with session_scope() as db:
        [verdict] = db.scalars(select(Verdict.id).where(Verdict.target == "piece")).all()[-1:]
    client.put(f"/api/verdicts/{verdict}/correction",
               json={"criterion": "ai_written", "value": 20})  # fmt: skip
    assert client.delete(f"/api/pieces/{old['id']}").status_code == 204

    new = _sent(client, idea, ("x", "x_post"))[-1]
    assert new["id"] == old["id"]  # SQLite gave it the withdrawn one's number
    assert new["thumb"] is None and new["ai_written"] is None
    with session_scope() as db:
        assert db.scalars(select(Verdict).where(Verdict.target == "piece")).all() == []
        kept = db.scalars(select(Feedback).order_by(Feedback.id)).all()
        # Kept as learning material, marked as about something removed.
        assert {f.kind for f in kept} == {"thumb", "redraft_note", "correction"}
        assert all(f.target_gone for f in kept)
    # A thumb on the new Piece's draft is its own, not the old one changed.
    client.post(f"/api/pieces/{new['id']}/draft", json={})
    _thumb(client, "piece", new["id"], True)
    assert client.get(f"/api/pieces/{new['id']}").json()["thumb"]["up"] is True
    assert len(_all("thumb")) == 2


def test_discarding_a_chat_answer_or_council_round_marks_its_feedback(client, model):
    fake = model()
    idea = _finished(client)
    fake.answers["/v1/chat/completions"] = [chat_answer(json.dumps({"answer": "Shorter."}))]
    answer = client.post(f"/api/ideas/{idea}/chat", json={"text": "Help", "tools": []}).json()
    message = answer["messages"][1]["id"]
    _thumb(client, "chat_message", message, True)
    with session_scope() as db:
        # Only an unfinished answer can be discarded; as if this one had been cut off.
        db.get(ChatMessage, message).status = "interrupted"
    assert client.delete(f"/api/chat/{message}").status_code == 200
    with session_scope() as db:
        [thumb] = db.scalars(select(Feedback)).all()
        assert thumb.target_gone is True
    asked = {"question": "Worth it?", "seats": [1]}
    [round_] = client.post(f"/api/ideas/{idea}/council", json=asked).json()["rounds"]
    _thumb(client, "council_round", round_["id"], True, sub="1")
    client.delete(f"/api/council/{round_['id']}")
    with session_scope() as db:
        assert all(f.target_gone for f in db.scalars(select(Feedback)).all())
        assert len(db.scalars(select(Feedback)).all()) == 2
