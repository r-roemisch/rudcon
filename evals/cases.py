"""The Golden set on disk: one JSON Lines file per kind of case, in evals/golden/ (or a folder
given on the command line, such as a smoke run's under data/eval/).

Every case has an `id` the Author can name in chat (such as A-007), its `part` (A to G of
docs/SPEC.md, section 17), and `checked`: false until the Author has checked it.

A case found faulty after it was made keeps its place in the file, with a mark saying why:
- `left_out`: why it cannot be used, as a clause the report can end a sentence with ("the
  Model writing the text was cut off …"). It is not run, and the report leaves its results
  out.
- `revised`: `{"at": ISO time, "what": what was changed, as a sentence}`. The report says
  when a part's results were measured before the change."""

from __future__ import annotations

import json
from pathlib import Path

from rudcon.config import PROJECT_ROOT

GOLDEN_DIR = PROJECT_ROOT / "evals" / "golden"
RESULTS_DIR = PROJECT_ROOT / "evals" / "results"

FILES = {
    "A": "search.jsonl",  # questions for A, also asked in B
    "U": "unanswerable.jsonl",  # B: questions the Knowledge base cannot answer
    "C": "core_texts.jsonl",
    "D": "judge_texts.jsonl",
    "E": "security.jsonl",
    "F": "suggestion_runs.jsonl",
    "G": "tools.jsonl",
}

PART_NAMES = {
    "A": "Search in the Knowledge base",
    "B": "Chat answers",
    "C": "Adapting",
    "D": "The Judge: reads as AI-written",
    "E": "Security",
    "F": "Suggestions",
    "G": "The right Tool",
    "H": "The three-click rule",
}


def write(directory: Path, kind: str, cases: list[dict]) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / FILES[kind]
    lines = [json.dumps(case, ensure_ascii=False) for case in cases]
    path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
    return path


def read(directory: Path, kind: str) -> list[dict]:
    path = directory / FILES[kind]
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def read_all(directory: Path) -> dict[str, list[dict]]:
    return {kind: read(directory, kind) for kind in FILES}


def usable(found: dict[str, list[dict]]) -> dict[str, list[dict]]:
    """The cases to run: all but those left out."""
    return {kind: [c for c in items if not c.get("left_out")] for kind, items in found.items()}


def marks(directory: Path | None) -> dict[str, dict]:
    """Per case id, its `left_out` and `revised` marks; only cases that have one."""
    if directory is None:
        return {}
    return {
        case["id"]: {k: case[k] for k in ("left_out", "revised") if case.get(k)}
        for items in read_all(directory).values()
        for case in items
        if case.get("left_out") or case.get("revised")
    }
