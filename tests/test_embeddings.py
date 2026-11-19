"""The embedding client: what it sends to OpenRouter, how it counts the cost, and how it
retries and explains failures. OpenRouter is faked; nothing leaves the machine."""

from __future__ import annotations

import json

import httpx2 as httpx
import pytest
from sqlalchemy import select

from rudcon import settings_store, spending
from rudcon.db import session_scope
from rudcon.llm import embeddings, openrouter
from rudcon.llm.openrouter import ModelError
from rudcon.tables import ModelCall
from tests.conftest import FAKE_KEY


class FakeOpenRouter:
    def __init__(self, *answers) -> None:
        self.answers = list(answers)
        self.requests: list[httpx.Request] = []
        self.transport = httpx.MockTransport(self._handle)

    def _handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        answer = self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]
        if isinstance(answer, Exception):
            raise answer
        return answer


def vectors_answer(count: int, *, cost: float | None = 0.0001, tokens: int = 42) -> httpx.Response:
    usage = {"prompt_tokens": tokens, "total_tokens": tokens}
    if cost is not None:
        usage["cost"] = cost
    data = [{"index": i, "embedding": [float(i + 1), 0.5, 0.25]} for i in reversed(range(count))]
    return httpx.Response(200, json={"data": data, "usage": usage})


@pytest.fixture
def fake(with_key, migrated, monkeypatch):
    def install(*answers) -> FakeOpenRouter:
        router = FakeOpenRouter(*answers)
        monkeypatch.setattr(openrouter, "TRANSPORT", router.transport)
        return router

    return install


def _calls() -> list[ModelCall]:
    with session_scope() as db:
        return list(db.scalars(select(ModelCall).order_by(ModelCall.id)))


async def test_it_sends_the_texts_and_returns_vectors_in_order(fake):
    router = fake(vectors_answer(2))
    vectors = await embeddings.get_embedder().embed(["first", "second"], purpose="search")
    assert vectors == [[1.0, 0.5, 0.25], [2.0, 0.5, 0.25]]
    [request] = router.requests
    assert str(request.url) == "https://openrouter.ai/api/v1/embeddings"
    assert request.headers["Authorization"] == f"Bearer {FAKE_KEY}"
    assert json.loads(request.content) == {
        "model": "openai/text-embedding-3-small",
        "input": ["first", "second"],
    }


async def test_every_call_is_written_to_the_ledger_with_its_cost(fake):
    fake(vectors_answer(1, cost=0.00042))
    await embeddings.get_embedder().embed(["text"], purpose="knowledge base")
    [call] = _calls()
    assert (call.task, call.purpose, call.model, call.ok) == (
        "embedding", "knowledge base", "openai/text-embedding-3-small", True,
    )  # fmt: skip
    assert call.input_tokens == 42
    assert call.cost_usd == pytest.approx(0.00042)


async def test_without_a_reported_cost_it_is_priced_from_the_settings(fake):
    fake(vectors_answer(1, cost=None, tokens=1_000_000))
    await embeddings.get_embedder().embed(["text"], purpose="search")
    assert _calls()[0].cost_usd == pytest.approx(0.02)


async def test_nothing_is_sent_once_the_monthly_cap_is_reached(fake):
    router = fake(vectors_answer(1))
    with session_scope() as db:
        settings_store.put(db, spending.CAP_KEY, 0.0)
    with pytest.raises(spending.SpendingCapReached):
        await embeddings.get_embedder().embed(["text"], purpose="search")
    assert router.requests == []


async def test_a_refused_key_is_reported_at_once_without_the_key(fake):
    router = fake(httpx.Response(401, json={"error": {"message": f"bad key {FAKE_KEY}"}}))
    with pytest.raises(ModelError) as caught:
        await embeddings.get_embedder().embed(["text"], purpose="search")
    assert caught.value.code == "bad_key"
    assert FAKE_KEY not in caught.value.message
    assert len(router.requests) == 1  # not retried
    [call] = _calls()
    assert call.ok is False
    assert call.cost_usd is None


@pytest.mark.parametrize(
    ("status", "code"),
    [(402, "no_credit"), (404, "unknown_model")],
)
async def test_other_lasting_failures_are_not_retried(fake, status, code):
    router = fake(httpx.Response(status, json={"error": {"message": "no"}}))
    with pytest.raises(ModelError) as caught:
        await embeddings.get_embedder().embed(["text"], purpose="search")
    assert caught.value.code == code
    assert len(router.requests) == 1


async def test_a_blocked_provider_says_where_to_change_it(fake):
    fake(
        httpx.Response(
            404, json={"error": {"message": "No endpoints found matching your data policy"}}
        )
    )
    with pytest.raises(ModelError) as caught:
        await embeddings.get_embedder().embed(["text"], purpose="search")
    assert caught.value.code == "provider_blocked"
    assert "openrouter.ai/settings/privacy" in caught.value.message


async def test_a_guardrail_that_blocks_the_model_is_named_with_its_settings_page(fake):
    fake(
        httpx.Response(
            404,
            json={
                "error": {
                    "message": "0 endpoints out of 5 requested are available matching your "
                    "guardrail restrictions and data policy. Model blocked by guardrail: 5 "
                    "endpoints excluded",
                    "code": 404,
                    "metadata": {
                        "ineligibility_reasons": [
                            {
                                "reason": "model-ignored-by-guardrail",
                                "configure_url": "https://openrouter.ai/workspaces/default/guardrails",
                            }
                        ]
                    },
                }
            },
        )
    )
    with pytest.raises(ModelError) as caught:
        await embeddings.get_embedder().embed(["text"], purpose="search")
    assert caught.value.code == "model_blocked"
    assert "guardrail in your OpenRouter workspace blocks" in caught.value.message
    assert "openrouter.ai/workspaces/default/guardrails" in caught.value.message


async def test_a_rate_limit_is_waited_out(fake):
    router = fake(httpx.Response(429, json={"error": {"message": "slow down"}}), vectors_answer(1))
    assert await embeddings.get_embedder().embed(["text"], purpose="search")
    assert len(router.requests) == 2


async def test_a_provider_that_stays_down_is_tried_three_times(fake):
    router = fake(httpx.Response(503))
    with pytest.raises(ModelError) as caught:
        await embeddings.get_embedder().embed(["text"], purpose="search")
    assert caught.value.code == "provider_down"
    assert caught.value.retry is True
    assert len(router.requests) == 3


async def test_a_timeout_is_explained_and_not_sent_again(fake):
    router = fake(httpx.ReadTimeout("slow"))
    with pytest.raises(ModelError) as caught:
        await embeddings.get_embedder().embed(["text"], purpose="search")
    assert caught.value.code == "timeout" and "did not send it again" in caught.value.message
    assert len(router.requests) == 1


async def test_an_error_inside_a_successful_answer_is_caught(fake):
    fake(httpx.Response(200, json={"error": {"code": 400, "message": "input too long"}}))
    with pytest.raises(ModelError) as caught:
        await embeddings.get_embedder().embed(["text"], purpose="search")
    assert "input too long" in caught.value.message


async def test_a_wrong_number_of_vectors_is_refused(fake):
    fake(vectors_answer(1))
    with pytest.raises(ModelError) as caught:
        await embeddings.get_embedder().embed(["one", "two"], purpose="search")
    assert caught.value.code == "bad_answer"


def test_adding_a_document_through_the_api_embeds_it_and_counts_the_cost(fake, client):
    fake(vectors_answer(1), vectors_answer(1))
    subject = client.get("/api/subjects").json()[1]["id"]
    added = client.post(
        f"/api/subjects/{subject}/documents/note",
        json={"text": "Indirect prompt injection hides instructions in content."},
    )
    assert added.json()["meaning"]["ready"] is True
    found = client.get(f"/api/subjects/{subject}/search", params={"q": "injection"}).json()
    assert found["words_only_because"] == ""
    assert [call.purpose for call in _calls()] == ["knowledge base", "search"]
