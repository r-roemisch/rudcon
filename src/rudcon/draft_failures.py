"""Why a Piece's last draft failed, kept for the screens (docs/SPEC.md, section 4.9).

rudcon.drafting records the reason when a draft it makes on the server fails. The Piece
shows it (rudcon.piece_view) until it is drafted again or the Author writes it by hand.
"""

from __future__ import annotations

import threading

from rudcon.config import get_settings

# Why a Piece's last draft, made on the server while the Author went on (rudcon.drafting),
# failed. Kept in memory, as running work is: a restart ends the work, and the Piece then
# waits for its first draft. By database and Piece, since Demo mode's Pieces have numbers
# of their own.
_failures_lock = threading.Lock()
_failures: dict[tuple[str, int], str] = {}


def _failure_key(piece_id: int) -> tuple[str, int]:
    return (str(get_settings().db_path), piece_id)


def draft_failure(piece_id: int) -> str | None:
    with _failures_lock:
        return _failures.get(_failure_key(piece_id))


def draft_failed(piece_id: int, message: str) -> None:
    with _failures_lock:
        _failures[_failure_key(piece_id)] = message


def forget_failure(piece_id: int) -> None:
    with _failures_lock:
        _failures.pop(_failure_key(piece_id), None)
