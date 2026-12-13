"""The Council, against stand-in Models: seats, the strong switch, the cost estimate, the
staged round, a failing member, the chair's summary, follow-ups, resuming after a restart,
and addressing one seat in the chat."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Callable

import httpx2 as httpx
import pytest

from rudcon import settings_store
from rudcon.council import flow
from rudcon.council import seats as seat_config
from rudcon.db import session_scope
from rudcon.llm import check, openrouter
from rudcon.tables import CouncilRound
from tests.fakes import FakeOpenRouter, chat_answer
from tests.test_pieces import CORE, _finished

SUMMARY = {
    "agreements": ["The rule of two is the strongest part."],
    "disagreements": ["The Skeptic wants numbers; the Reader does not."],
    "proposals": [{"label": "A sharper close", "text": "Take one away today."}],
}


class Members:
    """Answers as the Model asked, at the stage asked; one Model can be made to fail."""

    def __init__(self) -> None:
        self.calls: list[dict] = []
        self.failing: set[str] = set()

    def __call__(self, request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        self.calls.append(body)
        model, system = body["model"], body["messages"][0]["content"]
        if model in self.failing:
            return httpx.Response(400, json={"error": {"message": "This model is unavailable."}})
        if "You chair" in system:
            return chat_answer(json.dumps(SUMMARY))
        if "writing partner" in system:
            return chat_answer(json.dumps({"answer": f"{model} in the chat."}))
        if "Now read every member's answer" in system:
            return chat_answer(f"{model} agrees with some.")
        return chat_answer(f"{model} thinks the opening drags.")

    def stage(self, words: str) -> list[dict]:
        return [c for c in self.calls if words in c["messages"][0]["content"]]


@pytest.fixture
def members(with_key, monkeypatch) -> Members:
    fake = Members()
    monkeypatch.setattr(
        openrouter, "TRANSPORT", FakeOpenRouter({"/v1/chat/completions": [fake]}).transport
    )
    return fake


def _ask(client, idea, question="Is this worth reading?", seats=(1, 2, 3, 4), strong=False):
    return client.post(
        f"/api/ideas/{idea}/council",
        json={"question": question, "seats": list(seats), "strong": strong},
    )


# ── Seats ─────────────────────────────────────────────────────────────────────────────


def test_four_seats_come_filled_one_per_maker_and_two_empty(client):
    page = client.get("/api/council/seats").json()
    filled = [s for s in page["seats"] if s["model"]]
    assert [s["name"] for s in filled] == ["The Reader", "The Skeptic", "The Spark", "The Editor"]
    assert [s["maker"] for s in filled] == ["Anthropic", "OpenAI", "Google", "DeepSeek"]
    assert [s["chair"] for s in filled] == [True, False, False, False]
    assert len(page["seats"]) == 6 and not page["seats"][4]["model"]


def test_seats_can_be_changed_and_are_checked(client):
    seats = client.get("/api/council/seats").json()["seats"]
    seats[0]["chair"] = False
    seats[4] = {
        **seats[4],
        "name": "The Lawyer",
        "stance": "What could get the author sued?",
        "model": "mistralai/mistral-large-4-0",
        "chair": True,
    }
    saved = client.put("/api/council/seats", json={"seats": seats}).json()["seats"]
    assert saved[4]["model_name"] == "Mistral Large 4"
    assert [s["chair"] for s in saved] == [False, False, False, False, True, False]
    seats[5] = {**seats[5], "model": "typesafe/jev-1.14", "name": "X", "stance": "Y"}
    assert client.put("/api/council/seats", json={"seats": seats}).status_code == 422
    seats[5] = {**seats[5], "model": "openai/gpt-6-luna", "name": "", "stance": ""}
    assert client.put("/api/council/seats", json={"seats": seats}).status_code == 422


def _remove_from_catalogue(seat: int, model: str = "someone/retired-model") -> None:
    """As if models.toml no longer lists the seat's Model."""
    with session_scope() as db:
        stored = [
            {"seat": s.seat, "name": s.name, "stance": s.stance, "model": s.model,
             "chair": s.chair}
            for s in seat_config.read(db)
        ]  # fmt: skip
        stored[seat - 1]["model"] = model
        settings_store.put(db, seat_config.SEATS_KEY, stored)


def test_a_seat_whose_model_left_the_catalogue_is_empty_and_says_why(client, members):
    _remove_from_catalogue(1)  # the chair
    seats = client.get("/api/council/seats").json()["seats"]
    assert seats[0]["model"] == "" and seats[0]["gone"] == "someone/retired-model"
    assert seats[0]["name"] == "The Reader"  # its stance is kept for a new Model
    idea = _finished(client)
    council = client.get(f"/api/ideas/{idea}/council").json()
    assert [s["seat"] for s in council["seats"]] == [2, 3, 4]
    chat = client.get(f"/api/ideas/{idea}/chat").json()
    assert "seat:1" not in [s["id"] for s in chat["seats"]]
    [round_] = _ask(client, idea, seats=(1, 2)).json()["rounds"]
    assert [s["seat"] for s in round_["seats"]] == [2] and round_["seats"][0]["chair"]


def test_a_member_whose_model_left_the_catalogue_fails_alone(client, members):
    idea = _finished(client)
    [round_] = _ask(client, idea, seats=(1, 2)).json()["rounds"]
    with session_scope() as db:
        found = db.get(CouncilRound, round_["id"])
        seats = json.loads(found.seats)
        seats[1]["model"] = "someone/retired-model"
        found.seats = json.dumps(seats)
    [round_] = client.post(f"/api/council/{round_['id']}/seats/2/retry").json()["rounds"]
    skeptic = next(o for o in round_["opinions"] if o["seat"] == 2)
    assert skeptic["status"] == "failed" and "no longer in the Model catalogue" in skeptic["error"]


def test_the_strong_switch_skips_models_that_failed_the_check(client):
    with session_scope() as db:
        settings_store.put(
            db,
            check.RESULTS_KEY,
            {
                "anthropic/claude-opus-5.5": {"ok": False},
                "anthropic/claude-fable-5.2": {"ok": False},
                "openai/gpt-6.2-sol": {"ok": True},
            },
        )
    assert seat_config.strong_model("anthropic/claude-haiku-5.5") == "anthropic/claude-sonnet-5.5"
    assert seat_config.strong_model("openai/gpt-6-luna") == "openai/gpt-6.2-sol"
    assert seat_config.strong_model("deepseek/deepseek-v4.1-flash") == "deepseek/deepseek-v4-pro"


def test_the_estimate_is_shown_before_asking(client):
    idea = _finished(client)
    small = client.get(f"/api/ideas/{idea}/council").json()["estimate"]
    assert 0 < small["opinions_usd"] < small["discussion_usd"] + small["opinions_usd"]
    strong = client.post(f"/api/ideas/{idea}/council/estimate",
                         json={"seats": [1, 2, 3, 4], "strong": True}).json()  # fmt: skip
    assert strong["opinions_usd"] > small["opinions_usd"]
    two = client.post(f"/api/ideas/{idea}/council/estimate", json={"seats": [1, 2]}).json()
    assert two["opinions_usd"] < small["opinions_usd"]


# ── A round ───────────────────────────────────────────────────────────────────────────


def test_each_member_answers_alone_and_the_round_waits(client, members):
    idea = _finished(client)
    [round_] = _ask(client, idea).json()["rounds"]
    assert round_["status"] == "ready"
    assert [o["model"] for o in round_["opinions"]] == [
        "anthropic/claude-haiku-5.5",
        "openai/gpt-6-luna",
        "google/gemini-3.1-flash-lite",
        "deepseek/deepseek-v4.1-flash",
    ]
    assert all(o["status"] == "done" for o in round_["opinions"])
    asked = members.stage("Your seat:")
    assert len(asked) == 4
    skeptic = next(c for c in asked if c["model"] == "openai/gpt-6-luna")
    assert "Your seat: The Skeptic. What is weak or wrong?" in skeptic["messages"][0]["content"]
    assert CORE in skeptic["messages"][1]["content"]
    # Alone: nobody sees another member's answer at this stage.
    assert "thinks the opening drags" not in skeptic["messages"][1]["content"]
    assert members.stage("You chair") == []


def test_a_failing_member_leaves_the_others_and_can_be_asked_again(client, members):
    members.failing.add("google/gemini-3.1-flash-lite")
    idea = _finished(client)
    [round_] = _ask(client, idea).json()["rounds"]
    spark = next(o for o in round_["opinions"] if o["seat"] == 3)
    assert spark["status"] == "failed" and "unavailable" in spark["error"]
    assert sum(o["status"] == "done" for o in round_["opinions"]) == 3
    members.failing.clear()
    [round_] = client.post(f"/api/council/{round_['id']}/seats/3/retry").json()["rounds"]
    assert next(o for o in round_["opinions"] if o["seat"] == 3)["status"] == "done"


def test_letting_them_discuss_brings_replies_and_the_chairs_summary(client, members):
    idea = _finished(client)
    [round_] = _ask(client, idea).json()["rounds"]
    [round_] = client.post(f"/api/council/{round_['id']}/discuss").json()["rounds"]
    assert round_["status"] == "done"
    assert len(round_["replies"]) == 4 and all(r["status"] == "done" for r in round_["replies"])
    replies = members.stage("Now read every member's answer")
    assert all("thinks the opening drags" in r["messages"][1]["content"] for r in replies)
    summary = round_["summary"]
    assert summary["status"] == "done" and summary["name"] == "The Reader"
    assert summary["proposals"] == SUMMARY["proposals"]
    [chair] = members.stage("You chair")
    assert chair["model"] == "anthropic/claude-haiku-5.5"
    assert "agrees with some" in chair["messages"][1]["content"]


def test_a_point_written_as_one_line_of_text_is_one_point_not_its_letters(
    client, members, monkeypatch
):
    monkeypatch.setitem(SUMMARY, "agreements", "They agree the opening drags.")
    monkeypatch.setitem(SUMMARY, "disagreements", "  ")
    [round_] = _ask(client, _finished(client)).json()["rounds"]
    [round_] = client.post(f"/api/council/{round_['id']}/discuss").json()["rounds"]
    summary = round_["summary"]
    assert summary["status"] == "done"
    assert summary["agreements"] == ["They agree the opening drags."]  # before: T, h, e, y, …
    assert summary["disagreements"] == []


def test_a_follow_up_question_knows_the_earlier_round(client, members):
    idea = _finished(client)
    [first] = _ask(client, idea).json()["rounds"]
    client.post(f"/api/council/{first['id']}/discuss")
    rounds = _ask(client, idea, "And the title?", seats=(2,)).json()["rounds"]
    assert len(rounds) == 2
    follow_up = members.stage("Your seat:")[-1]
    assert "The rule of two is the strongest part." in follow_up["messages"][1]["content"]
    assert [s["name"] for s in rounds[1]["seats"]] == ["The Skeptic"]
    assert rounds[1]["seats"][0]["chair"] is True  # the chair did not take part


def test_the_strong_switch_asks_the_strong_models(client, members):
    _ask(client, _finished(client), seats=(4,), strong=True)
    assert members.stage("Your seat:")[0]["model"] == "deepseek/deepseek-v4-pro"


def _stop_after(monkeypatch, name: str, answered: int, stopping_seat: int) -> Callable[[], None]:
    """Rudcon stops while the members answer (`_opinion` or `_reply`): `answered` of them
    have, and the seat `stopping_seat` is cut off, as if the process ended there. Returns
    what starts Rudcon again with its own code."""
    real = getattr(flow, name)
    done: list[int] = []

    async def cut_off(round_id, seat):
        if seat["seat"] != stopping_seat:
            await real(round_id, seat)
            done.append(seat["seat"])
            return
        while len(done) < answered:
            await asyncio.sleep(0.01)
        raise RuntimeError("Rudcon stopped here")

    monkeypatch.setattr(flow, name, cut_off)
    return lambda: monkeypatch.setattr(flow, name, real)


def _restarted(round_id: int, status: str) -> None:
    """What a Rudcon that stopped mid-round leaves behind, found again at the next start."""
    with session_scope() as db:
        db.get(CouncilRound, round_id).status = status
    assert flow.recover_interrupted() == 1


def test_a_round_cut_off_by_a_restart_asks_only_the_members_still_owed(
    client, members, monkeypatch
):
    idea = _finished(client)
    start_again = _stop_after(monkeypatch, "_opinion", answered=3, stopping_seat=3)
    assert _ask(client, idea).status_code == 500
    [round_] = client.get(f"/api/ideas/{idea}/council").json()["rounds"]
    _restarted(round_["id"], "opinions")
    [round_] = client.get(f"/api/ideas/{idea}/council").json()["rounds"]
    assert round_["status"] == "interrupted"
    assert len(members.stage("Your seat:")) == 3

    start_again()
    [round_] = client.post(f"/api/council/{round_['id']}/resume").json()["rounds"]
    assert round_["status"] == "ready"
    assert [o["status"] for o in round_["opinions"]] == ["done"] * 4
    asked = members.stage("Your seat:")
    assert len(asked) == 4 and asked[-1]["model"] == "google/gemini-3.1-flash-lite"
    assert client.delete(f"/api/council/{round_['id']}").json()["rounds"] == []


def test_a_discussion_cut_off_by_a_restart_finishes_with_the_replies_still_owed(
    client, members, monkeypatch
):
    idea = _finished(client)
    [round_] = _ask(client, idea).json()["rounds"]
    start_again = _stop_after(monkeypatch, "_reply", answered=3, stopping_seat=3)
    assert client.post(f"/api/council/{round_['id']}/discuss").status_code == 500
    _restarted(round_["id"], "discussing")
    assert len(members.stage("Now read every member's answer")) == 3

    start_again()
    [round_] = client.post(f"/api/council/{round_['id']}/resume").json()["rounds"]
    assert round_["status"] == "done" and round_["summary"]["status"] == "done"
    assert [r["status"] for r in round_["replies"]] == ["done"] * 4
    replies = members.stage("Now read every member's answer")
    assert len(replies) == 4 and replies[-1]["model"] == "google/gemini-3.1-flash-lite"
    assert len(members.stage("You chair")) == 1


def test_a_round_that_breaks_waits_to_be_resumed_instead_of_answering_forever(
    client, members, monkeypatch
):
    idea = _finished(client)
    real = flow._opinion

    async def broken(round_id, seat):
        raise RuntimeError("the disk is full")

    monkeypatch.setattr(flow, "_opinion", broken)
    failed = _ask(client, idea)
    assert failed.status_code == 500 and "Resume the round" in failed.json()["error"]["message"]
    [round_] = client.get(f"/api/ideas/{idea}/council").json()["rounds"]
    assert round_["status"] == "interrupted"
    monkeypatch.setattr(flow, "_opinion", real)
    [round_] = client.post(f"/api/council/{round_['id']}/resume").json()["rounds"]
    assert round_["status"] == "ready" and len(round_["opinions"]) == 4


def test_a_discussion_that_breaks_can_be_resumed(client, members, monkeypatch):
    idea = _finished(client)
    [round_] = _ask(client, idea).json()["rounds"]
    real = flow._reply

    async def broken(round_id, seat):
        raise RuntimeError("the disk is full")

    monkeypatch.setattr(flow, "_reply", broken)
    assert client.post(f"/api/council/{round_['id']}/discuss").status_code == 500
    [round_] = client.get(f"/api/ideas/{idea}/council").json()["rounds"]
    assert round_["status"] == "interrupted"
    monkeypatch.setattr(flow, "_reply", real)
    [round_] = client.post(f"/api/council/{round_['id']}/resume").json()["rounds"]
    assert round_["status"] == "done" and len(round_["replies"]) == 4
    assert round_["summary"]["status"] == "done"


def test_a_failed_summary_can_be_asked_for_again(client, members):
    idea = _finished(client)
    [round_] = _ask(client, idea).json()["rounds"]
    members.failing.add("anthropic/claude-haiku-5.5")  # the chair's Model
    [round_] = client.post(f"/api/council/{round_['id']}/discuss").json()["rounds"]
    assert round_["status"] == "done" and round_["summary"]["status"] == "failed"
    members.failing.clear()
    [round_] = client.post(f"/api/council/{round_['id']}/summary/retry").json()["rounds"]
    assert round_["summary"]["status"] == "done"
    assert round_["summary"]["proposals"] == SUMMARY["proposals"]
    # Only a failed summary is asked for again.
    assert client.post(f"/api/council/{round_['id']}/summary/retry").status_code == 409


def test_one_seat_can_be_addressed_in_the_chat(client, members):
    idea = _finished(client)
    page = client.get(f"/api/ideas/{idea}/chat").json()
    assert {"id": "seat:2", "name": "The Skeptic (GPT-6 Luna)"} in page["seats"]
    answer = client.post(
        f"/api/ideas/{idea}/chat",
        json={"text": "Be hard on my opening.", "model": "seat:2", "tools": []},
    ).json()["messages"][1]
    assert answer["model_name"] == "The Skeptic (GPT-6 Luna)"
    [asked] = members.stage("writing partner")
    assert asked["model"] == "openai/gpt-6-luna"
    assert (
        "You speak as The Skeptic, a seat of the author's Council"
        in asked["messages"][0]["content"]
    )


def test_rounds_run_their_calls_at_the_same_time(client, members, monkeypatch):
    events = []
    real = flow._ask

    async def watched(seat, system, user, purpose, max_tokens):
        events.append(("asked", seat["seat"]))
        await asyncio.sleep(0.05)
        result = await real(seat, system, user, purpose, max_tokens)
        events.append(("answered", seat["seat"]))
        return result

    monkeypatch.setattr(flow, "_ask", watched)
    _ask(client, _finished(client))
    # All four are asked before the first answer arrives; one after another, each answer
    # would come before the next seat is asked.
    assert [kind for kind, _ in events] == ["asked"] * 4 + ["answered"] * 4
    assert sorted(seat for kind, seat in events if kind == "asked") == [1, 2, 3, 4]
