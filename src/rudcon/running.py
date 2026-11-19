"""Work running in this Rudcon right now, such as a Model drafting a Piece.

Drafting keeps no status in the database, so this is where a second request to draft the
same Piece learns that it must wait. Rudcon runs as one process, so a record in memory is
enough; a restart ends all work anyway.
"""

from __future__ import annotations

import threading
from collections import Counter
from collections.abc import Hashable, Iterator
from contextlib import contextmanager

from rudcon.errors import RudconError

_lock = threading.Lock()
_running: Counter[tuple[str, Hashable]] = Counter()


@contextmanager
def job(kind: str, key: Hashable = None, *, refuse: str = "") -> Iterator[None]:
    """Count the work as running while the block runs. With `refuse`, the same kind of work
    on the same key, already running, is refused with that message."""
    entry = (kind, key)
    with _lock:
        if refuse and _running[entry]:
            raise RudconError(refuse, code="busy", status=409)
        _running[entry] += 1
    try:
        yield
    finally:
        with _lock:
            _running[entry] -= 1
            if _running[entry] <= 0:
                del _running[entry]


def is_running(kind: str, key: Hashable = None) -> bool:
    with _lock:
        return _running[(kind, key)] > 0
