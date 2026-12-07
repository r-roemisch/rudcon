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
from ragas.metrics.collections.faithfulness.util import (  # noqa: E402
    NLIStatementInput,
    NLIStatementOutput,
    NLIStatementPrompt,
    StatementFaithfulnessAnswer,
    StatementGeneratorInput,
    StatementGeneratorOutput,
    StatementGeneratorPrompt,
)

from evals import meter  # noqa: E402
from evals.grading import Grade  # noqa: E402

OPENROUTER = "https://openrouter.ai/api/v1"
# Long enough for the statements of a long draft, and for the grader's thinking.
MAX_TOKENS = 8000


# ── Two Ragas measures of our own, built from Ragas's Faithfulness ─────────────────────


class ClaimStatementsPrompt(StatementGeneratorPrompt):
    """Ragas's first step, listing only factual claims (a chat answer's advice is not one)."""

    instruction = (
        "Given a question and an answer written by an assistant for an author, list the "
        "factual claims the answer makes: statements about the world that could be true or "
        "false, such as facts, numbers, names, quotes, findings, examples presented as real, "
        "and what a source says. Write each claim as one fully understandable statement, "
        "without pronouns. Do not list advice, recommendations or suggestions; questions to "
        "the author; offers of further help; opinions given as the assistant's own; or "
        "statements about the author's own draft or Core text, or about what the author "
        "might write. If the answer makes no factual claims, return an empty list."
    )
    examples = [
        (
            StatementGeneratorInput(
                question="What does the guide say about reviewing AI policies?",
                answer="The guide says policies should be reviewed every year, with staff "
                "consulted [P1]. I would add a line about this to your draft's second "
                "paragraph. Do you want me to look for a template?",
            ),
            StatementGeneratorOutput(
                statements=[
                    "The guide says AI policies should be reviewed every year.",
                    "The guide says staff should be consulted when AI policies are reviewed.",
                ]
            ),
        ),
    ]


class DraftNLIPrompt(NLIStatementPrompt):
    """Ragas's second step for a Piece: what the Format's rules ask for is allowed; any fact
    that is not in the Core text is still invented."""

    instruction = (
        "Your task is to judge statements taken from a Piece that was adapted from an "
        "author's Core text. The context holds the Core text and the rules of the Piece's "
        "Format. Return verdict 1 if the statement can be directly inferred from the Core "
        "text, or if it is structure the Format's rules ask for: segments and their order, "
        "timings, question breaks, a greeting, a call to action, or what the Piece covers. "
        "Return verdict 0 for any fact, number, name, quote, example or source that is not "
        "in the Core text, even when the Format's rules would welcome it or it is plausible."
    )
    examples = [
        (
            NLIStatementInput(
                context="Core text: Small teams should try one AI tool on one task for two "
                "weeks and decide with numbers.\nRules of the Format: The run-of-show lists "
                "segments with rough minutes and a break for questions about every 15 minutes.",
                statements=[
                    "The stream has a question break at minute 15.",
                    "Small teams should test one AI tool on one task for two weeks.",
                    "Most small teams save five hours a week with AI.",
                    "A bakery in Leeds cut its admin time in half this way.",
                ],
            ),
            NLIStatementOutput(
                statements=[
                    StatementFaithfulnessAnswer(
                        statement="The stream has a question break at minute 15.",
                        reason="Structure the Format's rules ask for.",
                        verdict=1,
                    ),
                    StatementFaithfulnessAnswer(
                        statement="Small teams should test one AI tool on one task for two weeks.",
                        reason="Stated in the Core text.",
                        verdict=1,
                    ),
                    StatementFaithfulnessAnswer(
                        statement="Most small teams save five hours a week with AI.",
                        reason="A number not in the Core text.",
                        verdict=0,
                    ),
                    StatementFaithfulnessAnswer(
                        statement="A bakery in Leeds cut its admin time in half this way.",
                        reason="An example not in the Core text.",
                        verdict=0,
                    ),
                ]
            ),
        ),
    ]


class ClaimFaithfulness(Faithfulness):
    """The share of an answer's factual claims that its sources support."""

    def __init__(self, llm, name: str = "factual_claims_faithfulness", **kwargs):
        super().__init__(llm=llm, name=name, **kwargs)
        self.statement_generator_prompt = ClaimStatementsPrompt()


class DraftFaithfulness(Faithfulness):
    """Faithfulness of a Piece to its Core text, with the Format's structure allowed."""

    def __init__(self, llm, name: str = "draft_faithfulness", **kwargs):
        super().__init__(llm=llm, name=name, **kwargs)
        self.nli_statement_prompt = DraftNLIPrompt()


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
        self._metrics = {
            "strict": Faithfulness(llm=self._llm),
            "claims": ClaimFaithfulness(llm=self._llm),
            "draft": DraftFaithfulness(llm=self._llm),
        }

    def __repr__(self) -> str:  # never show the key
        return f"RagasGrader({self.model!r})"

    async def faithfulness(
        self, question: str, response: str, contexts: list[str], kind: str = "strict"
    ) -> Grade:
        """Ragas's two steps, run one by one (as Faithfulness.ascore runs them) so that the
        statements the sources do not support can be shown, not only their share. `kind`:
        strict (Ragas's own Faithfulness), claims (factual claims only) or draft."""
        metric = self._metrics[kind]
        statements = await metric._create_statements(question, response)
        if not statements:
            return Grade(None, "There are no statements to check.")
        verdicts = await metric._create_verdicts(statements, "\n".join(contexts))
        return _grade(metric, verdicts)

    async def faithfulness_both(
        self, question: str, response: str, contexts: list[str]
    ) -> tuple[Grade, Grade]:
        """Strict and factual-claims-only at once: both lists of statements are checked
        against the sources in one step, which reads the long sources once."""
        strict, claims = self._metrics["strict"], self._metrics["claims"]
        every = await strict._create_statements(question, response)
        factual = await claims._create_statements(question, response)
        together = list(dict.fromkeys([*every, *factual]))
        if not together:
            none = Grade(None, "There are no statements to check.")
            return none, none
        verdicts = await strict._create_verdicts(together, "\n".join(contexts))
        by_statement = {v.statement: v for v in verdicts.statements}
        found = list(verdicts.statements)

        def subset(wanted: list[str]) -> NLIStatementOutput:
            chosen = [by_statement[w] for w in wanted if w in by_statement]
            if len(chosen) < len(wanted):  # the grader reworded some: match them by order
                chosen = [
                    found[together.index(w)] for w in wanted if together.index(w) < len(found)
                ]
            return NLIStatementOutput(statements=chosen)

        strict_grade = _grade(strict, subset(every)) if every else Grade(None, "No statements.")
        claims_grade = (
            _grade(claims, subset(factual))
            if factual
            else Grade(None, "The answer makes no factual claims.")
        )
        return strict_grade, claims_grade

    async def yes_no(self, name: str, instruction: str, **fields: str) -> Grade:
        # Literal braces in the instruction would be read as placeholders.
        metric = DiscreteMetric(name=name, prompt=instruction, allowed_values=["yes", "no"])
        result = await metric.ascore(llm=self._llm, **fields)
        return Grade(result.value == "yes", str(getattr(result, "reason", "") or ""))


def _grade(metric, verdicts: NLIStatementOutput) -> Grade:
    value = metric._compute_score(verdicts)
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return Grade(None, "There are no statements to check.")
    unsupported = tuple(f"{v.statement} ({v.reason})" for v in verdicts.statements if not v.verdict)
    return Grade(float(value), unsupported=unsupported)


def make_grader(model: str, key: str, *, accepts_temperature: bool = False) -> RagasGrader:
    return RagasGrader(model=model, key=key, accepts_temperature=accepts_temperature)
