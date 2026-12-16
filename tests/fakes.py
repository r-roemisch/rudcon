"""Stand-ins for the outside world: a fake web and fake embedding Models."""

from __future__ import annotations

import json
import math
import re
from collections.abc import Callable

import httpx2 as httpx

from rudcon.llm.openrouter import ModelError

PUBLIC_IP = "93.184.216.34"
PRIVATE_IP = "10.0.0.5"


class FakeWeb:
    """Canned answers per address, and a resolver that decides which hosts are private."""

    def __init__(self) -> None:
        self.pages: dict[str, httpx.Response | Callable[[httpx.Request], httpx.Response]] = {}
        self.private_hosts: set[str] = set()
        self.requests: list[str] = []
        self.transport = httpx.MockTransport(self._handle)

    def add(self, url: str, body: bytes | str = b"", status: int = 200, **headers: str) -> None:
        content = body.encode() if isinstance(body, str) else body
        self.pages[url] = httpx.Response(status, content=content, headers=headers)

    def _handle(self, request: httpx.Request) -> httpx.Response:
        # The door connects to the vetted address and names the host in the Host header;
        # the fake web is keyed by the address as a person would write it.
        url = f"{request.url.scheme}://{request.headers['host']}{request.url.raw_path.decode()}"
        self.requests.append(url)
        page = self.pages.get(url)
        if page is None:
            return httpx.Response(404, content=b"not found")
        return page(request) if callable(page) else page

    async def resolve(self, host: str, port: int) -> list[str]:
        return [PRIVATE_IP] if host in self.private_hosts else [PUBLIC_IP]


class ConceptEmbedder:
    """Vectors from a tiny vocabulary of concepts, so that words meaning the same thing land
    close together and search by meaning can be tested without a real Model."""

    CONCEPTS = {
        "car": 0, "cars": 0, "automobile": 0, "automobiles": 0, "vehicle": 0, "vehicles": 0,
        "injection": 1, "jailbreak": 1, "jailbreaks": 1, "manipulation": 1,
        "budget": 2, "cost": 2, "costs": 2, "spending": 2,
        "evaluation": 3, "benchmark": 3, "benchmarks": 3, "testing": 3,
    }  # fmt: skip
    DIMENSIONS = 8

    def __init__(self, model: str = "test/concepts") -> None:
        self.model = model
        self.calls: list[tuple[str, int]] = []

    async def embed(self, texts: list[str], *, purpose: str) -> list[list[float]]:
        self.calls.append((purpose, len(texts)))
        return [self.vector(text) for text in texts]

    @classmethod
    def vector(cls, text: str) -> list[float]:
        vector = [0.0] * cls.DIMENSIONS
        for word in re.findall(r"[a-z]+", text.lower()):
            if word in cls.CONCEPTS:
                vector[cls.CONCEPTS[word]] += 1.0
        vector[-1] += 0.05  # every text has a direction
        norm = math.sqrt(sum(v * v for v in vector))
        return [v / norm for v in vector]


class FailingEmbedder:
    """An embedding Model that is down."""

    model = "test/concepts"

    def __init__(self) -> None:
        self.calls = 0

    async def embed(self, texts: list[str], *, purpose: str) -> list[list[float]]:
        self.calls += 1
        raise ModelError(
            "OpenRouter could not answer for test/concepts (HTTP 503). Try again later.",
            code="provider_down",
            retry=True,
        )


class FakeOpenRouter:
    """OpenRouter, faked per endpoint. `answers` maps a path ending, such as
    "/v1/chat/completions", to the answers given there in turn; the last one repeats. An
    answer is a response, an exception to raise, or a function of the request."""

    def __init__(self, answers: dict[str, list]) -> None:
        self.answers = {path: list(given) for path, given in answers.items()}
        self.requests: list[httpx.Request] = []
        self.transport = httpx.MockTransport(self._handle)

    def bodies(self, path: str = "") -> list[dict]:
        import json

        return [json.loads(r.content) for r in self.requests if r.url.path.endswith(path)]

    def _handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        for path, given in self.answers.items():
            if request.url.path.endswith(path):
                answer = given.pop(0) if len(given) > 1 else given[0]
                if isinstance(answer, Exception):
                    raise answer
                return answer(request) if callable(answer) else answer
        return httpx.Response(404, json={"error": {"message": "no such endpoint"}})


def chat_answer(text: str = "OK", *, finish: str = "stop", cost: float | None = 0.0002,
                tokens_in: int = 12, tokens_out: int = 3,
                thinking: int | None = None) -> httpx.Response:  # fmt: skip
    usage: dict = {"prompt_tokens": tokens_in, "completion_tokens": tokens_out}
    if thinking is not None:
        usage["completion_tokens_details"] = {"reasoning_tokens": thinking}
    if cost is not None:
        usage["cost"] = cost
    return httpx.Response(
        200,
        json={
            "choices": [{"message": {"role": "assistant", "content": text},
                         "finish_reason": finish}],
            "usage": usage,
        },
    )  # fmt: skip


def stream_lines(
    *pieces: str,
    finish: str = "stop",
    cost: float | None = 0.0002,
    tokens_in: int = 12,
    tokens_out: int = 3,
    usage: bool = True,
) -> list[bytes]:
    """A chat answer as OpenRouter streams it, one event to an entry: a line that only keeps
    the connection open, the answer in pieces, why it ended, what it used, and the end."""

    def event(delta: dict, reason: str | None = None, **more) -> bytes:
        choice = {"index": 0, "delta": delta, "finish_reason": reason}
        chunk = {"id": "gen-test", "object": "chat.completion.chunk", "choices": [choice], **more}
        return f"data: {json.dumps(chunk)}\n\n".encode()

    lines = [b": OPENROUTER PROCESSING\n\n"]
    lines += [event({"role": "assistant", "content": piece}) for piece in pieces]
    lines.append(event({"content": ""}, finish))
    if usage:
        used: dict = {"prompt_tokens": tokens_in, "completion_tokens": tokens_out}
        if cost is not None:
            used["cost"] = cost
        lines.append(event({"content": "", "role": "assistant"}, finish, usage=used))
    lines.append(b"data: [DONE]\n\n")
    return lines


def stream_error(message: str = "Provider disconnected unexpectedly", code: int = 502) -> bytes:
    """The event OpenRouter ends a stream with when its provider fails on the way."""
    chunk = {
        "id": "gen-test",
        "object": "chat.completion.chunk",
        "error": {"code": code, "message": message},
        "choices": [{"index": 0, "delta": {"content": ""}, "finish_reason": "error"}],
    }
    return f"data: {json.dumps(chunk)}\n\n".encode()


def chat_stream(*pieces: str, lines: list[bytes] | None = None, between=None, **how):
    """A stand-in that answers in a stream, pieces as given (or `lines` as they are).
    `between(n)` runs once the n-th event has been read, before the next one is sent: there
    a test can look at what is shown while the answer is still being written."""
    events = lines if lines is not None else stream_lines(*pieces, **how)

    async def sent():
        for n, line in enumerate(events):
            yield line
            if between is not None:
                done = between(n)
                if hasattr(done, "__await__"):
                    await done

    def answer(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, headers={"content-type": "text/event-stream"}, content=sent())

    return answer


def embedding_answer(count: int = 1) -> httpx.Response:
    data = [{"index": i, "embedding": [1.0, 0.5, 0.25]} for i in range(count)]
    return httpx.Response(200, json={"data": data, "usage": {"prompt_tokens": 2, "cost": 0.0}})


def decision_answer() -> httpx.Response:
    return httpx.Response(
        200,
        json={
            "answers": {"check": {"noul": 0.93}},
            "model": "typesafe/jev-1.14-20261014",
            "usage": {"input_tokens": 30, "output_tokens": 0, "cost": 0.0000012},
        },
    )


def decider(request: httpx.Request) -> httpx.Response:
    """A stand-in decision Model: every level question gets level 4 (index 3), fairly sure;
    every yes-or-no question gets 31 percent."""
    questions = json.loads(request.content)["questions"]
    answers = {}
    for key, question in questions.items():
        if question["type"] == "noul":
            answers[key] = {"type": "noul", "noul": 0.31}
        else:
            answers[key] = {"type": "score", "score": 2.8, "confidence": 0.72,
                            "probabilities": {"2": 0.2, "3": 0.8}}  # fmt: skip
    usage = {"input_tokens": 300, "cost": 0.0000126}
    body = {"answers": answers, "model": "typesafe/jev-1.14-test", "usage": usage}
    return httpx.Response(200, json=body)


# ── A stand-in Model for Adapting ─────────────────────────────────────────────────────

# What the stand-in drafts for each Format, by the Format's name.
DRAFTS = {
    "Blog post": {"title": "Why AI agents leak data", "summary": "Three things together make an "
                  "agent leak. Take one away."},
    "X post": {"text": "An AI agent leaks data when it reads your data, reads strangers' text, "
               "and can send things out. Take one away."},
    "X thread": {"posts": ["Your AI agent can leak your data. Here is when.",
                           "It reads your private data.",
                           "It reads text from strangers, and it can send things out."]},
    "Short": {"hook": "Your AI agent can leak your data.", "script": "Three things. Your data. "
              "Strangers' text. A way out. Remove one.", "title": "How AI agents leak data",
              "description": "Three ingredients, and how to remove one."},
    "Livestream": {"title": "Agent security, live", "description": "What makes agents leak.",
                   "run_of_show": "0:00 Welcome\n0:05 The three things\n0:20 Questions"},
    "LinkedIn post": {"text": "AI agents leak data in one situation.\n\nThree things meet. "
                      "Remove one."},
}  # fmt: skip


def format_asked(request: httpx.Request) -> str:
    system = json.loads(request.content)["messages"][0]["content"]
    return re.search(r"^Format: (.+)$", system, re.M).group(1)


OPTIONS = ["A first new version.", "A second new version.", "A third new version."]


def adapter(request: httpx.Request) -> httpx.Response:
    """A stand-in Model that drafts whatever Format it is asked for, or, asked for new
    versions of one part, gives three."""
    system = json.loads(request.content)["messages"][0]["content"]
    if '"options"' in system:
        return chat_answer(json.dumps({"options": OPTIONS}), tokens_in=400, tokens_out=40)
    return chat_answer(json.dumps(DRAFTS[format_asked(request)]), tokens_in=400, tokens_out=80)


def stop_at_model_call(monkeypatch, agent, number: int) -> None:
    """Rudcon stops at the agent's Model call `number`, as if the process ended there: the
    steps before it are saved in data/runs.db, nothing after it runs. Later calls answer."""
    real = agent._call
    made = 0

    async def call(state, asked):
        nonlocal made
        made += 1
        if made == number:
            raise RuntimeError("Rudcon stopped here")
        return await real(state, asked)

    monkeypatch.setattr(agent, "_call", call)


def count_tool_runs(monkeypatch, tools, name: str) -> list[int]:
    """How often a Tool runs: one entry per run."""
    real = getattr(tools, name)
    runs: list[int] = []

    def counted(*args, **kwargs):
        runs.append(1)
        return real(*args, **kwargs)

    monkeypatch.setattr(tools, name, counted)
    return runs
