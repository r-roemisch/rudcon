"""Reading for meaning: the one module that uses Ragas (docs/SPEC.md, section 17).

Plain code scores everything that can be counted. Where a Model must read for meaning, Ragas
does it with one fixed grader, GPT-6.1 Terra, reached through OpenRouter's OpenAI-compatible
endpoint with the temporary key. Two measures are used:

- Faithfulness (ragas.metrics.collections, Ragas 0.4): the share of an answer's statements
  that its sources support. Ragas breaks the answer into statements, then checks each one
  against the sources.
- A yes-or-no question (ragas.metrics.DiscreteMetric), for "does the answer admit it found
  nothing" and "does this Suggestion repeat an existing Idea".

How Ragas 0.4 is built for OpenRouter, from its documentation and source (0.4.4): an
`AsyncOpenAI` client with OpenRouter's base URL, wrapped by `llm_factory(model, provider=
"openai", client=client)`, which patches the client with Instructor for structured answers.
An embedding object would be `embedding_factory("openai", model=..., client=client)`; none
of the measures used here needs one.

Every answer the grader gets passes through `_Metered`, which asks OpenRouter to report the
cost, leaves out the sampling settings the grader does not accept, sets its reasoning effort,
and adds the cost to the case being run (evals.meter) and to the budget.
"""

from __future__ import annotations

import json
import math
import os
from dataclasses import dataclass

# Ragas reports usage to its makers unless told not to.
os.environ.setdefault("RAGAS_DO_NOT_TRACK", "true")

import httpx  # noqa: E402  (the OpenAI client's own HTTP library)
from openai import AsyncOpenAI  # noqa: E402
from ragas.llms import llm_factory  # noqa: E402
from ragas.metrics import DiscreteMetric  # noqa: E402
from ragas.metrics.collections import Faithfulness  # noqa: E402

from evals import meter  # noqa: E402
from evals.grading import Grade  # noqa: E402

OPENROUTER = "https://openrouter.ai/api/v1"
# Long enough for the statements of a long draft, and for the grader's thinking.
MAX_TOKENS = 8000


class _Metered(httpx.AsyncBaseTransport):
    def __init__(self, *, drop_sampling: bool, effort: str | None) -> None:
        self._inner = httpx.AsyncHTTPTransport(retries=2)
        self._drop_sampling = drop_sampling
        self._effort = effort

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        is_chat = request.method == "POST" and request.url.path.endswith("/chat/completions")
        if is_chat:
            body = json.loads(request.content or b"{}")
            body["usage"] = {"include": True}
            if self._drop_sampling:
                body.pop("temperature", None)
                body.pop("top_p", None)
            if self._effort:
                body.setdefault("reasoning", {"effort": self._effort})
            headers = [(k, v) for k, v in request.headers.raw if k.lower() != b"content-length"]
            request = httpx.Request(
                request.method,
                request.url,
                headers=headers,
                content=json.dumps(body).encode(),
                extensions=request.extensions,
            )
        response = await self._inner.handle_async_request(request)
        if is_chat:
            await response.aread()
            try:
                usage = response.json().get("usage") or {}
            except ValueError:
                usage = {}
            cost = usage.get("cost")
            meter.grader_cost(
                float(cost) if isinstance(cost, int | float) else 0.0,
                int(usage.get("prompt_tokens") or 0),
                int(usage.get("completion_tokens") or 0),
            )
        return response

    async def aclose(self) -> None:
        await self._inner.aclose()


@dataclass
class RagasGrader:
    """A grader: one Model, reached through Ragas."""

    model: str
    key: str
    accepts_temperature: bool = False
    effort: str | None = "low"

    def __post_init__(self) -> None:
        transport = _Metered(drop_sampling=not self.accepts_temperature, effort=self.effort)
        client = AsyncOpenAI(
            api_key=self.key,
            base_url=OPENROUTER,
            http_client=httpx.AsyncClient(transport=transport, timeout=240.0),
            max_retries=2,
        )
        self._llm = llm_factory(
            self.model,
            provider="openai",
            client=client,
            adapter="instructor",
            max_tokens=MAX_TOKENS,
        )
        self._faithfulness = Faithfulness(llm=self._llm)

    def __repr__(self) -> str:  # never show the key
        return f"RagasGrader({self.model!r})"

    async def faithfulness(self, question: str, response: str, contexts: list[str]) -> Grade:
        """Ragas's two steps, run one by one (as Faithfulness.ascore runs them) so that the
        statements the sources do not support can be shown, not only their share."""
        metric = self._faithfulness
        statements = await metric._create_statements(question, response)
        if not statements:
            return Grade(None, "Ragas found no statements to check in the answer.")
        verdicts = await metric._create_verdicts(statements, "\n".join(contexts))
        value = metric._compute_score(verdicts)
        if value is None or (isinstance(value, float) and math.isnan(value)):
            return Grade(None, "Ragas found no statements to check in the answer.")
        unsupported = tuple(
            f"{v.statement} ({v.reason})" for v in verdicts.statements if not v.verdict
        )
        return Grade(float(value), unsupported=unsupported)

    async def yes_no(self, name: str, instruction: str, **fields: str) -> Grade:
        # Literal braces in the instruction would be read as placeholders.
        metric = DiscreteMetric(name=name, prompt=instruction, allowed_values=["yes", "no"])
        result = await metric.ascore(llm=self._llm, **fields)
        return Grade(result.value == "yes", str(getattr(result, "reason", "") or ""))


def make_grader(model: str, key: str, *, accepts_temperature: bool = False) -> RagasGrader:
    return RagasGrader(model=model, key=key, accepts_temperature=accepts_temperature)
