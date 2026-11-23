"""The log: one file in the data directory, with keys and tokens left out.

Everything Rudcon logs goes through `RedactingFormatter`, which replaces this
installation's own secrets and anything shaped like a key or token with "[redacted]".
That holds for messages and for the tracebacks of errors (docs/SPEC.md, section 9).
"""

from __future__ import annotations

import logging
import re
from collections.abc import Callable
from logging.handlers import RotatingFileHandler
from pathlib import Path

from rudcon import request_id
from rudcon.config import Settings

LOGGER = "rudcon"
REDACTED = "[redacted]"
_MARK = "_rudcon_handler"

# Shapes of secrets that are not this installation's own but must stay out of the log too.
# A pattern with a group keeps the group and replaces the rest of the match.
_PATTERNS = [
    re.compile(r"(?i)(\bbearer\s+)[A-Za-z0-9._~+/=-]{6,}"),
    re.compile(r"\bsk-or-v1-[A-Za-z0-9]{16,}"),
    re.compile(r"\bsk-(?:ant-|proj-)?[A-Za-z0-9_-]{20,}"),
    re.compile(
        r"(?i)(\b(?:api[_-]?key|access[_-]?token|token|secret|password)[\"']?\s*[:=]\s*[\"']?)"
        r"[^\s\"',;&]{4,}"
    ),
]


def redact(text: str, secrets: list[str]) -> str:
    for secret in sorted(secrets, key=len, reverse=True):
        if len(secret) >= 8:  # a short value would blank out ordinary words
            text = text.replace(secret, REDACTED)
    for pattern in _PATTERNS:
        text = pattern.sub(
            lambda m: (m.group(1) if m.re.groups else "") + REDACTED,
            text,
        )
    return text


class RedactingFormatter(logging.Formatter):
    def __init__(self, fmt: str, secrets: Callable[[], list[str]]) -> None:
        super().__init__(fmt)
        self._secrets = secrets

    def format(self, record: logging.LogRecord) -> str:
        # The formatted text includes the traceback, so that is redacted too.
        return redact(super().format(record), self._secrets())


def setup(settings: Settings) -> Path:
    """Send Rudcon's log to its file and its warnings to the terminal. Safe to call twice."""
    logger = logging.getLogger(LOGGER)
    if any(getattr(handler, _MARK, False) for handler in logger.handlers):
        return settings.log_path
    settings.log_path.parent.mkdir(parents=True, exist_ok=True)
    secrets = settings.secret_values

    to_file = RotatingFileHandler(
        settings.log_path, maxBytes=1_000_000, backupCount=3, encoding="utf-8"
    )
    to_file.setFormatter(
        RedactingFormatter(
            "%(asctime)s %(levelname)s %(name)s [%(request_id)s]: %(message)s", secrets
        )
    )
    to_terminal = logging.StreamHandler()
    to_terminal.setLevel(logging.WARNING)
    to_terminal.setFormatter(RedactingFormatter("%(levelname)s: %(message)s", secrets))
    for handler in (to_file, to_terminal):
        setattr(handler, _MARK, True)
        handler.addFilter(request_id.InLog())
        logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    return settings.log_path


def reset() -> None:
    """Remove Rudcon's handlers, so the next setup starts afresh. For tests."""
    logger = logging.getLogger(LOGGER)
    for handler in list(logger.handlers):
        if getattr(handler, _MARK, False):
            logger.removeHandler(handler)
            handler.close()
