"""The Judge, against a stand-in decision Model: Criteria, Verdicts on Ideas, finished Core
texts and Pieces, what it is shown, sure and unsure, Second opinions and corrections."""

from __future__ import annotations

import json
import re

import httpx2 as httpx

from rudcon import settings_store
from rudcon.db import session_scope
from tests.fakes import chat_answer
from tests.test_pieces import CORE, _finished, _read, _sent


def _idea(client, title="Explain prompt injection to managers", links=()) -> int:
    idea = client.post("/api/ideas", json={"title": title}).json()["id"]
    client.patch(
        f"/api/ideas/{idea}",
        json={"note": "With one picture.", "links": [{"url": u, "title": "News"} for u in links]},
    )
    return idea


def _asked(fake) -> dict:
    return fake.bodies("/alpha/decisions")[-1]


# ── Criteria ──────────────────────────────────────────────────────────────────────────


def test_the_criteria_come_in_two_sets_and_all_are_ticked_at_first(client):
    page = client.get("/api/criteria").json()
    assert [c["name"] for c in page["idea"]] == [
        "Fit",
        "Timeliness",
        "Originality",
        "Depth",
        "Reach potential",
        "Effort",
    ]
    assert len(page["text"]) == 7 and all(len(c["levels"]) == 5 for c in page["text"])
    assert page["ai_written"]["kind"] == "percent"
    assert page["ticked"]["idea"] == [c["key"] for c in page["idea"]]


def test_an_own_criterion_has_the_standard_ladder_and_can_be_removed(client):
    page = client.post(
        "/api/criteria",
        json={"applies_to": "idea", "name": "Fits my book", "sentence": "Does it fit the book?"},
    ).json()
    own = page["idea"][-1]
    assert own["own"] is True and own["levels"][0] == "Not at all" and own["levels"][4] == "Fully"
    assert own["key"] in page["ticked"]["idea"]
    again = client.post(
        "/api/criteria", json={"applies_to": "idea", "name": "fits my book", "sentence": "Again."}
    )
    assert again.status_code == 409
    client.delete(f"/api/criteria/{own['key']}")
    assert own["key"] not in [c["key"] for c in client.get("/api/criteria").json()["idea"]]


# ── Judging an Idea ───────────────────────────────────────────────────────────────────


def test_an_idea_is_judged_on_the_ticked_criteria_with_written_levels(client, model):
    fake = model()
    idea = _idea(client)
    verdict = client.post(f"/api/ideas/{idea}/judge",
                          json={"criteria": ["fit", "timeliness", "depth"]}).json()  # fmt: skip
    asked = _asked(fake)
    assert asked["model"] == "typesafe/jev-1.14"
    # Timeliness needs web sources; this Idea has none, so it is not asked.
    assert list(asked["questions"]) == ["fit", "depth"]
    fit = asked["questions"]["fit"]
    assert fit["type"] == "score" and len(fit["criteria"]) == 5
    assert fit["criteria"][0].startswith("Level 1: ")
    assert asked["state"]["idea"] == {"title": "Explain prompt injection to managers",
                                      "note": "With one picture."}  # fmt: skip
    assert len(asked["state"]["author_subjects"]) == 3
    [first, second] = verdict["results"]
    assert first["key"] == "fit" and first["level"] == 3.8 and first["sure"] is True
    assert first["probabilities"] == {"3": 0.2, "4": 0.8}
    assert verdict["model"] == "typesafe/jev-1.14"  # as chosen, not the dated snapshot
    # What was ticked is the default next time, Timeliness included.
    assert client.get("/api/criteria").json()["ticked"]["idea"] == ["fit", "timeliness", "depth"]
    assert client.get(f"/api/ideas/{idea}/verdicts").json()[0]["id"] == verdict["id"]


def test_timeliness_is_judged_from_the_attached_sources(client, model):
    fake = model()
    idea = _idea(client, links=["https://example.com/news"])
    client.post(f"/api/ideas/{idea}/judge", json={"criteria": ["timeliness"]})
    asked = _asked(fake)
    assert list(asked["questions"]) == ["timeliness"]
    assert asked["state"]["web_sources_attached"] == [
        {"title": "News", "url": "https://example.com/news"}
    ]


def test_the_judge_is_shown_similar_past_core_texts_and_the_best_pieces(client, model):
    fake = model()
    past = _finished(client)  # "Why agents leak data", about strangers' text
    piece = _sent(client, past, ("x", "x_post"))[-1]
    client.post(f"/api/pieces/{piece['id']}/draft", json={})
    client.post(f"/api/pieces/{piece['id']}/approve")
    client.post(f"/api/pieces/{piece['id']}/publish", json={"url": "https://x.com/a/status/1"})
    idea = _idea(client, title="When an AI agent reads text from strangers")
    client.post(f"/api/ideas/{idea}/judge", json={"criteria": ["originality"]})
    state = _asked(fake)["state"]
    assert [p["title"] for p in state["author_past_core_texts"]] == ["Why agents leak data"]
    assert state["author_past_core_texts"][0]["text"] == CORE
    # A Second opinion reads the same material, not only the titles.
    verdict = client.get(f"/api/ideas/{idea}/verdicts").json()[0]
    assert "material" not in verdict["shown"]
    fake.answers["/v1/chat/completions"] = [chat_answer('{"level": 3, "reason": "Close."}')]
    client.post(f"/api/verdicts/{verdict['id']}/second-opinion", json={"criterion": "originality"})
    assert CORE[:60] in fake.bodies("/chat/completions")[-1]["messages"][1]["content"]


def test_a_refused_criterion_leaves_the_rest_standing(client, model):
    def partly(request):
        answers = {"fit": {"type": "refusal"},
                   "depth": {"type": "score", "score": 1.0, "confidence": 0.3}}  # fmt: skip
        return httpx.Response(200, json={"answers": answers, "model": "m"})

    fake = model()
    fake.answers["/alpha/decisions"] = [partly]
    verdict = client.post(f"/api/ideas/{_idea(client)}/judge",
                          json={"criteria": ["fit", "depth"]}).json()  # fmt: skip
    fit, depth = verdict["results"]
    assert fit["refused"] is True and fit["level"] is None
    assert depth["level"] == 2.0 and depth["sure"] is False  # confidence under the line


def test_when_the_decisions_endpoint_fails_the_judge_says_so(client, model):
    fake = model()
    fake.answers["/alpha/decisions"] = [httpx.Response(503, json={"error": {"message": "down"}})]
    idea = _idea(client)
    response = client.post(f"/api/ideas/{idea}/judge", json={"criteria": ["fit"]})
    assert response.status_code >= 500
    assert response.json()["error"]["message"]
    assert client.get(f"/api/ideas/{idea}/verdicts").json() == []


def test_nothing_ticked_is_refused(client, model):
    model()
    response = client.post(f"/api/ideas/{_idea(client)}/judge", json={"criteria": []})
    assert response.status_code == 422


def test_each_decision_model_has_its_own_line_between_sure_and_unsure(client, model):
    model()
    with session_scope() as db:
        settings_store.put(db, "judge:line:typesafe/jev-1.14", {"level": 0.9})
    verdict = client.post(f"/api/ideas/{_idea(client)}/judge", json={"criteria": ["fit"]}).json()
    assert verdict["results"][0]["sure"] is False  # 0.72 is under this Model's line


# ── Finished Core texts and Pieces ────────────────────────────────────────────────────


def test_a_core_text_is_judged_once_finished_with_the_voice_guide(client, model):
    fake = model()
    client.put("/api/settings/voice-guide", json={"text": "Short sentences."})
    idea = client.post("/api/ideas", json={"title": "Draft only"}).json()["id"]
    client.post(f"/api/ideas/{idea}/core-text")
    refused = client.post(f"/api/ideas/{idea}/core-text/judge", json={"criteria": ["opening"]})
    assert refused.status_code == 409
    finished = _finished(client)
    verdict = client.post(f"/api/ideas/{finished}/core-text/judge",
                          json={"criteria": ["opening", "voice"]}).json()  # fmt: skip
    state = _asked(fake)["state"]
    assert state["core_text"] == CORE and state["voice_guide"] == "Short sentences."
    assert verdict["target"] == "core_text" and verdict["judged"] == CORE
    assert client.get("/api/criteria").json()["ticked"]["text"] == ["opening", "voice"]


def test_every_draft_is_read_for_whether_it_sounds_ai_written(client, model):
    fake = model()
    [piece] = _sent(client, _finished(client), ("x", "x_post"))
    drafted = client.post(f"/api/pieces/{piece['id']}/draft", json={}).json()
    reading = _read(client, piece["id"])["ai_written"]
    assert reading["percent"] == 31 and reading["sure"] is False and reading["outdated"] is False
    assert _asked(fake)["questions"] == {"ai_written": {
        "type": "noul", "instructions": reading["question"]}}  # fmt: skip

    edit = {"fields": {"text": "My own words."}, "base_revision": drafted["revision"]}
    client.put(f"/api/pieces/{piece['id']}", json=edit)
    assert client.get(f"/api/pieces/{piece['id']}").json()["ai_written"]["outdated"] is True
    again = client.post(f"/api/pieces/{piece['id']}/judge").json()
    assert again["ai_written"]["outdated"] is False
    assert _asked(fake)["state"]["text"] == "My own words."


def test_a_draft_stands_when_the_judge_fails(client, model):
    fake = model()
    fake.answers["/alpha/decisions"] = [httpx.Response(400, json={"error": {"message": "no"}})]
    [piece] = _sent(client, _finished(client), ("x", "x_post"))
    drafted = client.post(f"/api/pieces/{piece['id']}/draft", json={})
    assert drafted.status_code == 200
    assert drafted.json()["drafted"] is True
    assert _read(client, piece["id"])["ai_written"] is None


# ── Second opinions and corrections ───────────────────────────────────────────────────


def test_a_second_opinion_gives_a_level_and_a_reason(client, model):
    fake = model()
    verdict = client.post(f"/api/ideas/{_idea(client)}/judge", json={"criteria": ["fit"]}).json()
    fake.answers["/v1/chat/completions"] = [
        chat_answer(json.dumps({"level": 2, "reason": "Managers are not the audience."}))
    ]
    answer = client.post(f"/api/verdicts/{verdict['id']}/second-opinion",
                         json={"criterion": "fit"}).json()  # fmt: skip
    opinion = answer["results"][0]["second_opinion"]
    assert opinion["level"] == 2 and opinion["reason"] == "Managers are not the audience."
    assert opinion["model"] == "openai/gpt-6.1-terra"
    asked = fake.bodies("/chat/completions")[-1]
    assert asked["model"] == "openai/gpt-6.1-terra"
    assert "5. Exactly what this author's audience" in asked["messages"][0]["content"]
    assert "Explain prompt injection to managers" in asked["messages"][1]["content"]
    # What the Judge read is material, in a fence a text inside it cannot close.
    system, material = (m["content"] for m in asked["messages"])
    tag = re.search(r"<(material-[0-9a-f]{8})>", system).group(1)
    assert material.startswith(f'<{tag} source="what the Judge read">')
    assert material.endswith(f"</{tag}>")


def test_a_second_opinion_may_say_the_material_is_not_enough_to_judge(client, model):
    fake = model()
    verdict = client.post(f"/api/ideas/{_idea(client)}/judge", json={"criteria": ["fit"]}).json()
    missing = "Nothing in the material says who the readers are."
    unsure = {"level": None, "reason": missing}
    fake.answers["/v1/chat/completions"] = [chat_answer(json.dumps(unsure))]
    answer = client.post(f"/api/verdicts/{verdict['id']}/second-opinion",
                         json={"criterion": "fit"}).json()  # fmt: skip
    opinion = answer["results"][0]["second_opinion"]
    assert opinion["level"] is None and opinion["reason"] == missing
    assert "answer null" in fake.bodies("/chat/completions")[-1]["messages"][0]["content"]


def test_an_unusable_second_opinion_is_repaired_once_then_reported(client, model):
    fake = model()
    verdict = client.post(f"/api/ideas/{_idea(client)}/judge", json={"criteria": ["fit"]}).json()
    fake.answers["/v1/chat/completions"] = [chat_answer('{"level": 9, "reason": "x"}')]
    response = client.post(f"/api/verdicts/{verdict['id']}/second-opinion",
                           json={"criterion": "fit"})  # fmt: skip
    assert response.status_code == 502
    assert '"level" is not a level from 1 to 5' in response.json()["error"]["message"]
    assert len(fake.bodies("/chat/completions")) == 2


def test_the_author_corrects_a_level(client, model):
    model()
    verdict = client.post(f"/api/ideas/{_idea(client)}/judge", json={"criteria": ["fit"]}).json()
    url = f"/api/verdicts/{verdict['id']}/correction"
    assert client.put(url, json={"criterion": "fit", "value": 2}).json()["results"][0][
        "correction"] == 2  # fmt: skip
    assert client.put(url, json={"criterion": "fit", "value": 7}).status_code == 422
    assert client.put(url, json={"criterion": "fit", "value": None}).json()["results"][0][
        "correction"] is None  # fmt: skip
