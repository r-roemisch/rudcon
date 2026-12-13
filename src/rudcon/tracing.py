"""Tracing to Langfuse (docs/SPEC.md, section 12): optional and off by default.

When both Langfuse keys are in .env and the "tracing" extra is installed, the three
LangGraph parts (the chat, the Council and the Suggestion run) send traces: each run of a
graph through Langfuse's LangChain callback, and each Model call made for them as a
generation. Lifted from the first Rudcon, which recorded the generations; attaching to the
graphs is new (checked against Langfuse 5.2 in step 18).

Traces contain the Author's texts, so the Author decides whether to turn it on. A failure
of tracing is logged once and never reaches the Author's work.
"""

from __future__ import annotations

import logging
from typing import Any

from rudcon import prompt_versions
from rudcon.config import get_settings

log = logging.getLogger("rudcon.tracing")

# The tasks whose Model calls belong to the three traced parts.
TRACED_TASKS = frozenset({"chat", "council", "suggest", "web_search"})

_client: Any = None
_state = "unset"  # unset, on, off
_reason = ""
# Tests hand in an exporter that keeps the spans in memory.
SPAN_EXPORTER: Any = None


def _keys() -> tuple[str, str]:
    settings = get_settings()
    return (
        settings.langfuse_public_key.get_secret_value().strip(),
        settings.langfuse_secret_key.get_secret_value().strip(),
    )


def _get_client() -> Any:
    global _client, _state, _reason
    if _state != "unset":
        return _client
    public, secret = _keys()
    if not (public and secret):
        _state, _reason = "off", "No Langfuse keys in .env."
        return None
    try:
        from langfuse import Langfuse

        extra = {"span_exporter": SPAN_EXPORTER} if SPAN_EXPORTER is not None else {}
        _client = Langfuse(
            public_key=public, secret_key=secret, base_url=get_settings().langfuse_host, **extra
        )
        _state, _reason = "on", ""
    except ImportError:
        _state, _reason = "off", "Langfuse is not installed: run `uv sync --extra tracing`."
        log.warning("tracing is off: %s", _reason)
    except Exception as exc:
        _state, _reason = "off", f"Langfuse could not start ({type(exc).__name__})."
        log.warning("tracing is off: %s", exc)
    return _client


def reset() -> None:
    """Forget the client, so the settings are read again. For tests."""
    global _client, _state, _reason
    _client, _state, _reason = None, "unset", ""


def state() -> dict:
    client = _get_client()
    return {
        "on": client is not None,
        "host": get_settings().langfuse_host if client else "",
        "reason": _reason,
    }


def graph_config(name: str, session: str) -> dict:
    """What to add to a graph's config so its run is traced: nothing when tracing is off."""
    client = _get_client()
    if client is None:
        return {}
    try:
        from langfuse.langchain import CallbackHandler

        handler = CallbackHandler(public_key=_keys()[0])
    except Exception as exc:
        log.warning("tracing the %s graph failed: %s", name, exc)
        return {}
    return {
        "callbacks": [handler],
        "run_name": f"rudcon {name}",
        "metadata": {"langfuse_session_id": session, "langfuse_tags": ["rudcon", name]},
    }


def record_call(
    task: str,
    purpose: str,
    model: str,
    messages: list[dict],
    text: str,
    tokens_in: int,
    tokens_out: int,
    cost: float | None,
    error: str = "",
) -> None:
    """One Model call of a traced part, as a Langfuse generation."""
    global _client, _state, _reason
    if task not in TRACED_TASKS:
        return
    client = _get_client()
    if client is None:
        return
    # The version of the task's instructions, so a change in the answers can be set against
    # a change in what the Model was told. Langfuse filters by it as the observation's
    # version; it is in the metadata too, under the name the ledger uses.
    version = prompt_versions.of(task)
    try:
        with client.start_as_current_observation(
            as_type="generation",
            name=f"{task}: {purpose}",
            model=model,
            input=messages,
            version=version or None,
            metadata={"prompts": version} if version else None,
        ) as generation:
            if error:
                generation.update(level="ERROR", status_message=error[:500])
            else:
                generation.update(
                    output=text,
                    usage_details={"input": tokens_in, "output": tokens_out},
                    cost_details={"total": cost} if cost is not None else None,
                )
    except Exception as exc:
        log.warning("tracing stopped after an error: %s", exc)
        _client, _state, _reason = None, "off", "Tracing stopped after an error; see the log."


def flush() -> None:
    client = _get_client()
    if client is not None:
        try:
            client.flush()
        except Exception as exc:
            log.warning("flushing traces failed: %s", exc)
