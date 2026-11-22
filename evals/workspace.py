"""The copy an Evaluation works on (docs/SPEC.md, section 16, item 150).

Each command copies the Author's database with SQLite's own backup, which gives a whole copy
even while Rudcon writes to it, into data/eval/<run-id>/, and points this process's Rudcon at
that folder. In the copy the monthly cap is raised out of the way (the Evaluation's budget is
the stop), and the Models under test are set. Test Ideas, Core texts, Pieces, chats and the
planted security documents exist only there.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path

from sqlalchemy import select

from evals.env import EVAL_ROOT, REAL_DATA, EvalError, point_rudcon_at
from rudcon import db, settings_store, spending
from rudcon.config import PROJECT_ROOT
from rudcon.db import session_scope
from rudcon.llm import tasks
from rudcon.tables import FINISHED, CoreText, Idea, Piece, Subject, utcnow

# Registered in this process only, never in models.toml: OpenRouter serves Claude Sonnet 5.5
# under this name too, so two runs of the same Model under two names show how much results
# differ by chance alone.
SONNET_ALIAS = "~anthropic/claude-sonnet-latest"
ALIAS_ENTRY = f'''

# Added by the Evaluation for this copy only (evals/workspace.py).
[[models]]
id = "{SONNET_ALIAS}"
name = "Claude Sonnet (latest alias)"
maker = "Anthropic"
kind = "language"
tier = "mid"
price_in = 2.00
price_out = 10.00
temperature = false
'''
# The cap in the copy: far above anything an Evaluation can spend.
CAP_IN_COPY = 1_000_000.0


def stamp() -> str:
    return datetime.now().strftime("%Y%m%d-%H%M%S")


def copy_database(run_dir: Path, source: Path | None = None) -> Path:
    """Copy the Author's database into `run_dir` with SQLite's backup. Read-only on the source."""
    source = source or REAL_DATA / "rudcon.db"
    if not source.is_file():
        raise EvalError(f"There is no database to copy at {source}.")
    run_dir.mkdir(parents=True, exist_ok=False)
    target = run_dir / "rudcon.db"
    reader = sqlite3.connect(f"file:{source.resolve()}?mode=ro", uri=True)
    writer = sqlite3.connect(target)
    try:
        reader.backup(writer)
    finally:
        writer.close()
        reader.close()
    return target


def models_file(run_dir: Path) -> Path:
    """models.toml with the Sonnet alias added, for this copy."""
    path = run_dir / "models.toml"
    text = (PROJECT_ROOT / "models.toml").read_text(encoding="utf-8")
    path.write_text(text + ALIAS_ENTRY, encoding="utf-8")
    return path


def open_copy(run_id: str, key: str, *, source: Path | None = None, root: Path = EVAL_ROOT) -> Path:
    """Make the copy for `run_id`, point Rudcon at it, and get it ready. Returns its folder."""
    run_dir = root / run_id
    copy_database(run_dir, source)
    point_rudcon_at(run_dir, key, models_file(run_dir))
    db.migrate()  # a no-op when the copy is already at the newest shape
    with session_scope() as session:
        settings_store.put(session, spending.CAP_KEY, CAP_IN_COPY)
    return run_dir


def set_model(task: str, model: str) -> None:
    with session_scope() as session:
        tasks.change(session, task, model=model)


def task_model(task: str) -> str:
    with session_scope() as session:
        return tasks.setting(session, task).model.id


def subjects() -> list[dict]:
    with session_scope() as session:
        rows = session.scalars(select(Subject).order_by(Subject.id)).all()
        return [{"id": s.id, "name": s.name, "covers": s.description} for s in rows]


def add_idea(title: str, subject_id: int | None, core_text: str = "", *, note: str = "") -> int:
    """A test Idea in the copy, with a finished Core text when one is given."""
    with session_scope() as session:
        idea = Idea(title=title[:300], note=note, subject_id=subject_id, status="open")
        session.add(idea)
        session.flush()
        if core_text:
            now = utcnow()
            session.add(
                CoreText(
                    idea_id=idea.id, text=core_text, status=FINISHED, revision=1, finished_at=now
                )
            )
        return idea.id


def add_piece(idea_id: int, channel: str, fmt: str, fields: dict | None = None) -> int:
    """A Piece waiting to be drafted, or, with `fields`, one that holds that text already."""
    with session_scope() as session:
        piece = Piece(idea_id=idea_id, channel=channel, format=fmt)
        if fields is not None:
            piece.fields = json.dumps(fields, ensure_ascii=False)
            piece.text = "\n\n".join(str(v) for v in fields.values())
            piece.drafted_at = utcnow()
        session.add(piece)
        session.flush()
        return piece.id
