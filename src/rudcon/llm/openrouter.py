"""The gateway to every Model: OpenRouter, with one key.

`OpenRouter.post` sends one request and applies the retry rules of docs/SPEC.md, section 9.
A request that never reached a Model, or was turned away before any work (no connection,
a rate limit, a server error), is sent twice more with a growing wait. One that timed out
or broke off is not: the Model may still be working on it, and OpenRouter may charge for
it. A wrong key, missing credit or a refused provider is reported at once.

Every failed attempt is written to the spending ledger, so the ledger shows each request
sent; one that got no answer is counted at its likely cost, so the monthly cap holds. Every
failure becomes a ModelError whose message tells the Author what happened and what to do.
The key never appears in a message or in the log.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass

import httpx2 as httpx

from rudcon import spending
from rudcon.config import get_settings
from rudcon.db import ledger_scope
from rudcon.errors import RudconError
from rudcon.logs import redact

log = logging.getLogger("rudcon.openrouter")

# Seconds to wait before the second and the third try. Tests set them to zero.
RETRY_WAITS: tuple[float, ...] = (1.0, 3.0)
# Tests put a fake OpenRouter here.
TRANSPORT: httpx.AsyncBaseTransport | None = None
# How long a Model may take to answer. A long draft from a large Model needs a minute or two.
BASE_URL = "https://openrouter.ai/api"  # fixed: the key goes nowhere else
TIMEOUT_SECONDS = 180.0

# Failures where no Model started work: safe to send again.
RESEND = frozenset({"unreachable", "rate_limited", "provider_down"})
# Failures after which OpenRouter may still charge: counted at their likely cost.
UNANSWERED = frozenset({"timeout", "cut_off"})


@dataclass(frozen=True, slots=True)
class Charge:
    """Where each attempt of a request is written in the spending ledger, and what one that
    got no answer may still cost."""

    task: str
    purpose: str
    provider: str
    unanswered_usd: float = 0.0


class ModelError(RudconError):
    """A Model call failed. The message is for the Author."""

    status = 502
    code = "model_error"


class NoKey(RudconError):
    status = 409
    code = "no_key"

    def __init__(self, what: str) -> None:
        super().__init__(
            f"{what} needs your OpenRouter key. Put it in .env as RUDCON_OPENROUTER_API_KEY "
            "(see .env.example) and start Rudcon again."
        )


class OpenRouter:
    def __init__(self, api_key: str, base_url: str, *, timeout: float = TIMEOUT_SECONDS) -> None:
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout

    async def post(self, path: str, payload: dict, *, model: str, charge: Charge) -> dict:
        """POST one request to a path under OpenRouter's /api, such as /v1/embeddings;
        returns the parsed answer or raises ModelError. Each failed attempt is written to
        the ledger as `charge` says; the caller writes the one that succeeds."""
        waits = RETRY_WAITS
        last: ModelError | None = None
        for attempt in range(len(waits) + 1):
            if attempt:
                await asyncio.sleep(waits[attempt - 1])
            try:
                return await self._once(path, payload, model)
            except ModelError as error:
                _count_failed(charge, model, error)
                if error.code not in RESEND:
                    raise
                last = error
                log.warning("OpenRouter, try %d for %s: %s", attempt + 1, model, error.message)
        assert last is not None
        raise last

    async def _once(self, path: str, payload: dict, model: str) -> dict:
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            # A generic client identity: nothing about the Author or the project.
            "HTTP-Referer": "https://localhost/rudcon",
            "X-Title": "Rudcon",
        }
        try:
            async with httpx.AsyncClient(timeout=self._timeout, transport=TRANSPORT) as client:
                resp = await client.post(f"{self._base_url}{path}", json=payload, headers=headers)
        except (httpx.ConnectError, httpx.ConnectTimeout, httpx.PoolTimeout) as exc:
            # Never sent.
            raise ModelError(
                f"OpenRouter could not be reached ({type(exc).__name__}). Check the internet "
                "connection.",
                code="unreachable",
                retry=True,
            ) from exc
        except httpx.TimeoutException as exc:
            raise ModelError(
                f"{model} did not answer within {_duration(self._timeout)}. Rudcon did not send "
                "it again, since OpenRouter may still charge for it. Try again when you are ready.",
                code="timeout",
                retry=True,
            ) from exc
        except httpx.HTTPError as exc:
            raise ModelError(
                f"The connection to OpenRouter broke off before {model} answered "
                f"({type(exc).__name__}). Try again.",
                code="cut_off",
                retry=True,
            ) from exc
        if resp.status_code >= 400:
            raise explain(resp.status_code, *_detail(resp), model=model)
        try:
            data = resp.json()
        except ValueError as exc:
            raise ModelError(
                "OpenRouter answered with something that is not JSON.", code="bad_answer"
            ) from exc
        # OpenRouter reports some failures inside a successful answer.
        if isinstance(data, dict) and isinstance(data.get("error"), dict):
            error = data["error"]
            status = error.get("code") if isinstance(error.get("code"), int) else 502
            raise explain(status, *_error_detail(error), model=model)
        if not isinstance(data, dict):
            raise ModelError("OpenRouter answered with something unexpected.", code="bad_answer")
        return data


def _duration(seconds: float) -> str:
    return f"{seconds / 60:g} minutes" if seconds >= 120 else f"{seconds:.0f} seconds"


def _count_failed(charge: Charge, model: str, error: ModelError) -> None:
    unanswered = error.code in UNANSWERED
    with ledger_scope() as db:
        spending.record_call(
            db, task=charge.task, purpose=charge.purpose, model=model, provider=charge.provider,
            cost_usd=charge.unanswered_usd if unanswered else None, ok=False,
            error=error.message if not unanswered else f"{error.message} Counted at its likely "
                                                         "cost, as it may still be charged.",
        )  # fmt: skip


def _error_detail(error: dict) -> tuple[str, list[str], str]:
    """(message, reasons, settings address) from OpenRouter's error object. The reasons say
    why OpenRouter found no provider for a Model, such as a guardrail blocking it."""
    message = str(error.get("message", ""))[:600]
    metadata = error.get("metadata") if isinstance(error.get("metadata"), dict) else {}
    reasons, where = [], ""
    for item in metadata.get("ineligibility_reasons") or []:
        if isinstance(item, dict):
            reasons.append(str(item.get("reason", "")))
            url = str(item.get("configure_url", ""))
            if url.startswith("https://openrouter.ai/") and not where:
                where = url
    return message, reasons, where


def _detail(resp: httpx.Response) -> tuple[str, list[str], str]:
    try:
        body = resp.json()
    except ValueError:
        return "", [], ""
    if isinstance(body, dict) and isinstance(body.get("error"), dict):
        return _error_detail(body["error"])
    return "", [], ""


def explain(
    status: int, detail: str, reasons: list[str] | None = None, where: str = "", *, model: str
) -> ModelError:
    """A ModelError in plain words for an error answer from OpenRouter."""
    detail = redact(detail, get_settings().secret_values())
    lowered = detail.lower()
    reasons = reasons or []
    if status == 401:
        return ModelError(
            "OpenRouter refused the key in RUDCON_OPENROUTER_API_KEY. Check it at "
            "openrouter.ai/keys.",
            code="bad_key",
        )
    if status == 402:
        return ModelError(
            "Your OpenRouter account has no credit left. Add credit at openrouter.ai/credits.",
            code="no_credit",
        )
    if any("guardrail" in reason for reason in reasons) or "blocked by guardrail" in lowered:
        place = where.removeprefix("https://") or "openrouter.ai/settings/guardrails"
        return ModelError(
            f"A guardrail in your OpenRouter workspace blocks {model}. Choose another Model, "
            f"or allow it at {place}.",
            code="model_blocked",
        )
    if "data policy" in lowered or any("data" in r or "privacy" in r for r in reasons):
        return ModelError(
            f"Your OpenRouter privacy settings allow no provider of {model}. Choose another "
            "Model, or change them at openrouter.ai/settings/privacy.",
            code="provider_blocked",
        )
    if status == 404:
        return ModelError(f"OpenRouter does not offer {model}.", code="unknown_model")
    if status == 408:
        return ModelError(f"{model} took too long to answer.", code="timeout", retry=True)
    if status == 429:
        return ModelError(
            f"OpenRouter is limiting how often {model} can be called. Try again in a minute.",
            code="rate_limited",
            retry=True,
        )
    if status >= 500:
        return ModelError(
            f"OpenRouter could not answer for {model} (HTTP {status}). Try again later.",
            code="provider_down",
            retry=True,
        )
    suffix = f": {detail[:300]}" if detail else "."
    return ModelError(
        f"OpenRouter refused the request for {model} (HTTP {status}){suffix}", code="refused"
    )


def get_openrouter(what: str) -> OpenRouter:
    """The gateway, or NoKey naming `what` needs the key."""
    settings = get_settings()
    if not settings.openrouter_key:
        raise NoKey(what)
    return OpenRouter(settings.openrouter_key, BASE_URL)
