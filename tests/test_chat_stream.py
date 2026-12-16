"""An answer read while it is written (docs/SPEC.md, section 6.4): the stream OpenRouter
sends, what the chat shows of a turn while it runs, and that a streamed call is sent, counted
and failed as one answered whole."""

from __future__ import annotations

import asyncio
import json

import httpx2 as httpx
import pytest
from sqlalchemy import select

from rudcon.chat import live, service
from rudcon.config import get_settings
from rudcon.db import session_scope
from rudcon.llm import catalogue, language, openrouter
from rudcon.llm.openrouter import ModelError
from rudcon.tables import ModelCall
from tests.fakes import FakeOpenRouter, chat_answer, chat_stream, stream_error, stream_lines
from tests.test_pieces import _finished

MESSAGES = [{"role": "user", "content": "Say hello."}]
SONNET = "anthropic/claude-sonnet-5.5"


@pytest.fixture
def router(with_key, migrated, monkeypatch):
    def install(*answers) -> FakeOpenRouter:
        fake = FakeOpenRouter({"/v1/chat/completions": list(answers)})
        monkeypatch.setattr(openrouter, "TRANSPORT", fake.transport)
        return fake

    return install


def _calls() -> list[ModelCall]:
    with session_scope() as db:
        return list(db.scalars(select(ModelCall).order_by(ModelCall.id)))


async def _ask(on_text=None):
    spec = catalogue.load().models[SONNET]
    return await language.call_as("chat", spec, MESSAGES, purpose="test", on_text=on_text)


# ── The stream ────────────────────────────────────────────────────────────────────────


async def test_an_answer_is_read_while_it_is_written_and_counted_as_any_other(router):
    router(chat_stream("Hel", "lo", ".", cost=0.00031, tokens_in=40, tokens_out=5))
    seen: list[str] = []
    answer = await _ask(seen.append)
    assert answer.text == "Hello."
    assert seen == ["Hel", "Hello", "Hello."]  # the text so far, each time more arrived
    assert answer.truncated is False
    [call] = _calls()
    assert (call.task, call.model, call.ok) == ("chat", SONNET, True)
    assert (call.input_tokens, call.output_tokens) == (40, 5)
    assert call.cost_usd == pytest.approx(0.00031)


async def test_asking_for_a_stream_sends_the_model_the_same(router):
    fake = router(chat_answer("Hello."), chat_stream("Hello."))
    await _ask()
    await _ask(lambda text: None)
    whole, streamed = fake.bodies()
    assert "stream" not in whole
    assert streamed.pop("stream") is True
    assert streamed == whole  # the same messages, Model, length limit and form of answer


async def test_an_answer_cut_short_by_its_length_limit_says_so(router):
    router(chat_stream("Half an ans", finish="length"))
    assert (await _ask(lambda text: None)).truncated is True


async def test_a_stream_that_does_not_say_what_it_used_is_counted_by_its_length(router):
    router(chat_stream("A" * 400, usage=False))
    await _ask(lambda text: None)
    [call] = _calls()
    assert call.output_tokens == 100  # about four characters a token
    assert call.input_tokens > 0
    assert call.cost_usd == pytest.approx(  # at the catalogue's price: $2 in, $10 out
        (call.input_tokens * 2 + 100 * 10) / 1_000_000
    )


async def test_an_answer_given_whole_is_taken_though_a_stream_was_asked_for(router):
    router(chat_answer("Hello.", cost=0.00031))
    seen: list[str] = []
    assert (await _ask(seen.append)).text == "Hello."
    assert seen == []
    assert _calls()[0].cost_usd == pytest.approx(0.00031)


async def test_a_refusal_before_the_stream_reads_as_for_an_answer_given_whole(router):
    fake = router(httpx.Response(402, json={"error": {"code": 402, "message": "No credits"}}))
    with pytest.raises(ModelError) as refused:
        await _ask(lambda text: None)
    assert refused.value.code == "no_credit"
    assert len(fake.requests) == 1


async def test_a_stream_that_fails_before_its_first_word_is_sent_again(router):
    fake = router(chat_stream(lines=[stream_error()]), chat_stream("Hello."))
    assert (await _ask(lambda text: None)).text == "Hello."
    assert len(fake.requests) == 2
    failed, answered = _calls()
    assert (failed.ok, answered.ok) == (False, True)
    assert failed.cost_usd is None  # no Model had started: nothing to be charged


async def test_a_stream_that_breaks_after_its_first_words_is_not_sent_again(router):
    begun = stream_lines("The opening", " drags")[:3]
    fake = router(chat_stream(lines=[*begun, stream_error()]))
    seen: list[str] = []
    with pytest.raises(ModelError) as broke:
        await _ask(seen.append)
    assert broke.value.code == "cut_off"
    assert "broke off in the middle of its answer" in broke.value.message
    assert "Provider disconnected unexpectedly" in broke.value.message
    assert seen == ["The opening", "The opening drags"]
    assert len(fake.requests) == 1  # the Model had started, and may be charged for
    [call] = _calls()
    assert call.ok is False and call.cost_usd > 0  # counted at its likely cost
    assert "may still be charged" in call.error


async def test_a_connection_lost_in_the_middle_of_a_stream_is_not_sent_again(router):
    def lost(n: int) -> None:
        if n == 1:
            raise httpx.ReadError("connection reset")

    fake = router(chat_stream("The opening", " drags", between=lost))
    with pytest.raises(ModelError) as broke:
        await _ask(lambda text: None)
    assert broke.value.code == "cut_off"
    assert len(fake.requests) == 1
    assert _calls()[0].cost_usd > 0


async def test_a_stream_that_does_not_end_is_given_up_and_not_sent_again(router, monkeypatch):
    monkeypatch.setattr(openrouter, "STREAM_SECONDS", 0.2)

    async def never(n: int) -> None:
        if n == 1:
            await asyncio.sleep(30)

    fake = router(chat_stream("The opening", " drags", between=never))
    with pytest.raises(ModelError) as gave_up:
        await _ask(lambda text: None)
    assert gave_up.value.code == "timeout"
    assert "still writing its answer" in gave_up.value.message
    assert len(fake.requests) == 1
    assert _calls()[0].cost_usd > 0  # counted at its likely cost


async def test_a_line_that_is_no_event_is_passed_over(router):
    lines = stream_lines("Hello", ".")
    router(chat_stream(lines=[b"event: ping\n\n", b"data: not json\n\n", b"data: 7\n\n", *lines]))
    assert (await _ask(lambda text: None)).text == "Hello."


# ── The answer inside the JSON a Model writes ─────────────────────────────────────────


@pytest.mark.parametrize(
    ("raw", "so_far"),
    [
        ("", ""),
        ("{", ""),
        ('{"ans', ""),
        ('{"answer"', ""),
        ('{"answer": ', ""),
        ('{"answer": "', ""),
        ('{"answer": "Open wi', "Open wi"),
        ('{"answer":"Open with the invoice."', "Open with the invoice."),
        ('{"answer": "Done.", "used": ["P1"], "insert": []}', "Done."),
        ('{"answer": "One line\\nand \\"another', 'One line\nand "another'),
        ('{"answer": "Half an escape\\', "Half an escape"),
        ('{"answer": "Caf\\u00e', "Caf"),
        ('{"answer": "Caf\\u00e9 on', "Café on"),
        ('{"answer": "Yes \\ud83d', "Yes "),  # half of a character written as two escapes
        ('{"answer": "Yes \\ud83d\\udc4d', "Yes 👍"),
        ('{"answer": "A line\nbroken as it is', "A line\nbroken as it is"),
        ('{"used": ["P1"], "answer": "Named later', "Named later"),
        ('{"insert": [{"label": "answer", "text": "Not this"}], "answer": "This', "This"),
        ('{"insert": [{"answer": "Nor this', ""),
        ('```json\n{"answer": "Fenced', "Fenced"),
        # A Tool use has no answer, whatever its input says.
        ('{"use": "knowledge_base", "input": {"query": "the \\"answer\\": \\"x"}}', ""),
        ('{"use": "archive", "input": {}}', ""),
        ("Plain words, not the JSON asked for.", ""),
    ],
)
def test_the_answer_is_read_out_of_the_json_as_far_as_it_is_written(raw, so_far):
    assert live.answer_so_far(raw) == so_far


def test_every_beginning_of_an_answer_reads_as_a_beginning_of_its_text():
    text = 'Open with the invoice: "42,000 €" — not the café\n\\ and a 👍.'
    raw = json.dumps({"answer": text, "used": ["P1"]}, ensure_ascii=True)
    for cut in range(len(raw) + 1):
        assert text.startswith(live.answer_so_far(raw[:cut]))
    assert live.answer_so_far(raw) == text


# ── What the chat shows while a turn runs ─────────────────────────────────────────────


def test_a_turn_is_followed_only_while_it_runs():
    assert live.followed() is False
    with live.following(7):
        assert live.followed() is True
        live.using("archive")
        assert live.of(7).tool == "archive"
        live.step("Listed the Archive")
        live.writing('{"answer": "So f')
        now = live.of(7)
        assert (now.tool, now.steps, now.text) == ("", ["Listed the Archive"], "So f")
    assert live.of(7) is None and live.followed() is False
    live.step("Nobody is following")  # outside a turn there is nothing to keep
    assert live.of(7) is None


def test_the_chat_shows_a_turns_steps_and_its_answer_as_far_as_it_is_written(
    client, with_key, monkeypatch
):
    idea = _finished(client)
    shown: list[dict] = []

    def look(n: int) -> None:
        with session_scope() as db:
            shown.append(service.conversation(db, idea)["messages"][-1])

    use = json.dumps({"use": "archive", "input": {}})
    answer = json.dumps({"answer": "You have published nothing on this yet."})
    fake = FakeOpenRouter({"/v1/chat/completions": [
        chat_stream(use[:9], use[9:]),
        chat_stream(answer[:20], answer[20:34], answer[34:], between=look),
    ]})  # fmt: skip
    monkeypatch.setattr(openrouter, "TRANSPORT", fake.transport)

    body = {"text": "What have I published on this?", "tools": ["archive"]}
    done = client.post(f"/api/ideas/{idea}/chat", json=body).json()["messages"][-1]

    assert [body["stream"] for body in fake.bodies()] == [True, True]
    # Looked at after each piece of the answer: the Tool's line is there from the start,
    # and the answer grows.
    first, second, third = shown[1], shown[2], shown[3]
    assert {seen["status"] for seen in (first, second, third)} == {"working"}
    assert first["trail"] == second["trail"] == done["trail"] and len(done["trail"]) == 1
    assert first["partial"] == "You have"
    assert second["partial"] == "You have published not"
    assert third["partial"] == "You have published nothing on this yet."
    assert first["text"] == ""  # nothing is stored before the answer is whole
    # Done, the stored answer is all there is.
    assert done["status"] == "done" and done["text"] == "You have published nothing on this yet."
    assert done["partial"] == "" and done["doing"] == ""


def test_the_tool_in_use_is_named_as_the_author_knows_it():
    assert service._doing("knowledge_base") == "Knowledge base"
    assert service._doing("no_such_tool") == ""


def test_with_streaming_switched_off_the_answer_is_asked_for_whole(client, with_key, monkeypatch):
    monkeypatch.setenv("RUDCON_CHAT_STREAM", "false")
    get_settings.cache_clear()
    idea = _finished(client)
    fake = FakeOpenRouter({"/v1/chat/completions": [chat_answer(json.dumps({"answer": "Whole."}))]})
    monkeypatch.setattr(openrouter, "TRANSPORT", fake.transport)
    done = client.post(f"/api/ideas/{idea}/chat", json={"text": "Anything?", "tools": []})
    assert done.json()["messages"][-1]["text"] == "Whole."
    assert ["stream" in body for body in fake.bodies()] == [False]
