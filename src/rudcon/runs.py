"""Saved runs: data/runs.db keeps the steps of the chat's, the Council's and Suggestion
runs' graphs (LangGraph checkpoints), so that a run cut off by a restart can go on from its
last step (docs/SPEC.md, section 9).

A finished run needs none of it, so its steps are forgotten when it finishes, and at each
start for any left behind: a run whose Idea was deleted, or one discarded. Runs in Demo
mode share the file; the steps of an unfinished run are kept whichever database it is in.
"""

from __future__ import annotations

import logging
import sqlite3
from pathlib import Path

from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

from rudcon.config import get_settings

log = logging.getLogger("rudcon.runs")

# The runs whose steps may still be needed: being written, waiting for the Author, or cut
# off and offered to be resumed.
UNFINISHED = {
    "chat_message": ("working", "waiting", "interrupted", "failed"),
    "suggestion_run": ("working", "waiting", "interrupted", "failed"),
    "council_round": ("opinions", "ready", "discussing", "interrupted"),
}


def checkpoints_file() -> str:
    path = get_settings().data_dir / "runs.db"
    path.parent.mkdir(parents=True, exist_ok=True)
    return str(path)


async def forget(thread: str) -> None:
    """A run has finished: its saved steps go."""
    if thread:
        async with AsyncSqliteSaver.from_conn_string(checkpoints_file()) as saver:
            await saver.adelete_thread(thread)


def _still_needed() -> set[str]:
    settings = get_settings()
    needed: set[str] = set()
    for database in (settings.real_db_path, settings.demo_dir / "rudcon.db"):
        if not database.is_file():
            continue
        with sqlite3.connect(f"file:{database}?mode=ro", uri=True) as conn:
            for table, statuses in UNFINISHED.items():
                marks = ", ".join("?" * len(statuses))
                rows = conn.execute(
                    f"SELECT thread FROM {table} WHERE status IN ({marks})", statuses
                )
                needed.update(thread for (thread,) in rows if thread)
    return needed


def forget_finished() -> int:
    """At start, before anything runs: forget the steps of every run that no longer needs
    them, and give the space back. Returns how many runs were forgotten."""
    path = Path(checkpoints_file())
    if not path.is_file():
        return 0
    needed = _still_needed()
    with sqlite3.connect(path) as conn:
        try:
            saved = {t for (t,) in conn.execute("SELECT DISTINCT thread_id FROM checkpoints")}
            saved |= {t for (t,) in conn.execute("SELECT DISTINCT thread_id FROM writes")}
        except sqlite3.OperationalError:
            return 0  # no run was ever saved
        gone = sorted(saved - needed)
        for thread in gone:
            conn.execute("DELETE FROM checkpoints WHERE thread_id = ?", (thread,))
            conn.execute("DELETE FROM writes WHERE thread_id = ?", (thread,))
    if gone:
        with sqlite3.connect(path) as conn:
            conn.execute("VACUUM")
        log.info("forgot the saved steps of %d finished runs", len(gone))
    return len(gone)
