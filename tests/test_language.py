"""Language Models: what a call sends, what it counts, and how it fails."""

from __future__ import annotations

import httpx2 as httpx
import pytest
from sqlalchemy import select

from rudcon import settings_store, spending
from rudcon.db import session_scope
from rudcon.llm import catalogue, language, openrouter, tasks
from rudcon.llm.openrouter import ModelError, NoKey
from rudcon.tables import ModelCall
from tests.fakes import FakeOpenRouter, chat_answer

MESSAGES = [{"role": "user", "content": "Say hello."}]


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


async def test_a_task_runs_on_its_model_and_the_call_is_counted(router):
    fake = router(chat_answer("Hello.", cost=0.00031, tokens_in=40, tokens_out=5))
    answer = await language.complete("chat", MESSAGES, purpose="test")
    assert answer.text == "Hello."
    assert answer.truncated is False
    [body] = fake.bodies()
    assert body["model"] == "anthropic/claude-sonnet-5.5"
    assert body["messages"] == MESSAGES
    assert body["usage"] == {"include": True}
    assert body["max_tokens"] == 3000
    assert "temperature" not in body  # Claude Sonnet 5.5 takes none
    assert "reasoning" not in body  # no effort set: the Model's own default
    [call] = _calls()
    assert (call.task, call.purpose, call.model, call.ok) == (
        "chat", "test", "anthropic/claude-sonnet-5.5", True,
    )  # fmt: skip
    assert call.cost_usd == pytest.approx(0.00031)
    assert (call.effort, call.reasoning_tokens) == ("", 0)


async def test_the_tasks_effort_is_sent_and_the_thinking_tokens_are_counted(router):
    fake = router(chat_answer("Hello.", tokens_out=500, thinking=420))
    with session_scope() as db:
        tasks.change(db, "chat", effort="low")
    await language.complete("chat", MESSAGES, purpose="test")
    [body] = fake.bodies()
    assert body["reasoning"] == {"effort": "low"}
    [call] = _calls()
    assert (call.effort, call.output_tokens, call.reasoning_tokens) == ("low", 500, 420)


async def test_an_effort_the_chosen_model_does_not_take_is_not_sent(router):
    fake = router(chat_answer(), chat_answer())
    with session_scope() as db:
        tasks.change(db, "chat", effort="xhigh")
    models = catalogue.load().models
    await language.call_as("chat", models["google/gemini-3.8-flash"], MESSAGES, purpose="test")
    await language.call_as("chat", models["openai/gpt-6.2-sol"], MESSAGES, purpose="test")
    first, second = fake.bodies()
    assert "reasoning" not in first  # Gemini 3.8 Flash goes up to high
    assert second["reasoning"] == {"effort": "xhigh"}
    assert [call.effort for call in _calls()] == ["", "xhigh"]


async def test_the_tasks_temperature_and_json_are_sent_where_they_apply(router):
    fake = router(chat_answer('{"ok": true}'))
    with session_scope() as db:
        tasks.change(db, "suggest", model="google/gemini-3.8-flash", temperature=0.4)
    await language.complete("suggest", MESSAGES, purpose="test", json_mode=True)
    [body] = fake.bodies()
    assert body["temperature"] == 0.4
    assert body["response_format"] == {"type": "json_object"}


async def test_without_a_reported_cost_the_catalogue_price_counts(router):
    router(chat_answer("Hi", cost=None, tokens_in=1_000_000, tokens_out=100_000))
    await language.complete("chat", MESSAGES, purpose="test")
    assert _calls()[0].cost_usd == pytest.approx(2.0 + 1.0)  # Sonnet 5.5: $2 in, $10 out


async def test_an_answer_cut_off_at_the_limit_is_marked(router):
    router(chat_answer("Hello, and then", finish="length"))
    answer = await language.complete("chat", MESSAGES, purpose="test")
    assert answer.truncated is True


async def test_no_answer_within_the_limit_says_to_raise_it(router):
    router(chat_answer("", finish="length"))
    with pytest.raises(ModelError) as caught:
        await language.complete("chat", MESSAGES, purpose="test")
    assert caught.value.code == "too_short"
    assert "length limit on the Models page" in caught.value.message
    assert "thinking" not in caught.value.message
    assert _calls()[0].ok is False


async def test_a_limit_used_up_by_thinking_says_so(router):
    router(chat_answer("", finish="length", tokens_out=3000, thinking=2950))
    with pytest.raises(ModelError) as caught:
        await language.complete("chat", MESSAGES, purpose="test")
    assert "It spent 2,950 tokens of it thinking" in caught.value.message
    assert _calls()[0].reasoning_tokens == 2950


async def test_a_failed_call_is_counted_without_a_cost(router):
    router(httpx.Response(402, json={"error": {"message": "insufficient credits"}}))
    with pytest.raises(ModelError) as caught:
        await language.complete("chat", MESSAGES, purpose="test")
    assert caught.value.code == "no_credit"
    [call] = _calls()
    assert call.ok is False
    assert call.cost_usd is None


async def test_each_attempt_of_a_call_is_counted(router):
    fake = router(httpx.Response(503), httpx.ConnectError("no route"), chat_answer(cost=0.0004))
    assert (await language.complete("chat", MESSAGES, purpose="test")).text == "OK"
    assert len(fake.requests) == 3
    assert [(c.ok, c.cost_usd) for c in _calls()] == [(False, None), (False, None), (True, 0.0004)]


@pytest.mark.parametrize("cut", [httpx.ReadTimeout("slow"), httpx.RemoteProtocolError("gone")])
async def test_a_call_that_may_still_be_running_is_not_sent_again(router, cut):
    fake = router(cut, chat_answer())
    with pytest.raises(ModelError) as caught:
        await language.complete("chat", MESSAGES, purpose="test")
    assert caught.value.retry is True  # the Author may try again
    assert len(fake.requests) == 1
    [call] = _calls()
    # Counted as if it wrote its whole length limit, so the monthly cap holds.
    assert call.ok is False and "may still be charged" in call.error
    spec = catalogue.load().models["anthropic/claude-sonnet-5.5"]
    assert call.cost_usd >= 3000 * spec.price_out / 1_000_000 > 0


async def test_a_long_answer_has_three_minutes(router):
    router(httpx.ReadTimeout("slow"))
    with pytest.raises(ModelError) as caught:
        await language.complete("chat", MESSAGES, purpose="test")
    assert "did not answer within 3 minutes" in caught.value.message


async def test_nothing_is_sent_once_the_cap_is_reached(router):
    fake = router(chat_answer())
    with session_scope() as db:
        settings_store.put(db, spending.CAP_KEY, 0.0)
    with pytest.raises(spending.SpendingCapReached):
        await language.complete("chat", MESSAGES, purpose="test")
    assert fake.requests == []


async def test_without_the_key_the_message_names_the_model(migrated):
    with pytest.raises(NoKey) as caught:
        await language.complete("chat", MESSAGES, purpose="test")
    assert "Calling Claude Sonnet 5.5 needs your OpenRouter key" in caught.value.message


async def test_a_task_done_by_another_kind_of_model_is_refused(router):
    with pytest.raises(ModelError, match="not done by a language Model"):
        await language.complete("judge", MESSAGES, purpose="test")
