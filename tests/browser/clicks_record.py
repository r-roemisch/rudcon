"""The click counts of the three-click moves, for the Evaluation's report (part H).

When EVAL_CLICKS_FILE is set (for example to evals/results/clicks.json), every move a test
counts is written there in the form evals/README.md gives: the move, its clicks and its
limit. Tests running side by side share the file under a lock; a move counted more than once
keeps its highest count. Without the variable nothing is written. (Not RUDCON_: the tests
drop every RUDCON_ variable.)"""

from __future__ import annotations

import fcntl
import json
import os
import tempfile
from datetime import datetime
from pathlib import Path

from rudcon.config import PROJECT_ROOT


def record(move: str, clicks: int, limit: int) -> None:
    where = os.environ.get("EVAL_CLICKS_FILE", "").strip()
    if not where:
        return
    path = Path(where) if Path(where).is_absolute() else PROJECT_ROOT / where
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(Path(tempfile.gettempdir()) / "rudcon-eval-clicks.lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        data = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
        moves = {m["move"]: m for m in data.get("moves", [])}
        before = moves.get(move, {}).get("clicks", 0)
        moves[move] = {"move": move, "clicks": max(before, clicks), "limit": limit}
        data = {
            "ran_at": datetime.now().isoformat(timespec="seconds"),
            "moves": sorted(moves.values(), key=lambda m: m["move"]),
        }
        path.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
