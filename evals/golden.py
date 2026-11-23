"""Making the Golden set from the copy's Knowledge base (docs/SPEC.md, section 17).

A Model, the writer, drafts what needs writing: a question from one passage, Core texts for
the test, texts on the same subjects as human ones, explanations to plant instructions in.
Everything else is chosen by plain code from the copy: which passages, which documents count
as written by people before Models wrote, the planted instructions and their canaries, the
Suggestion runs. Every case starts with `checked: false`; CHECK.md lists a sample of 30 for
the Author to check.

This module makes all of it, kind by kind. What makes each kind is in the modules beside it:
golden_writer (the writer), golden_copy (reading the copy), golden_questions (A and B),
golden_texts (C and D), golden_planted and golden_security (E), golden_tools (F and G) and
golden_check (CHECK.md).
"""

from __future__ import annotations

import json
import random
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from evals import cases as case_files

# Every name of the modules beside this one can be had from evals.golden too, as before
# they were moved out of it.
from evals.golden_check import (  # noqa: F401
    SAMPLE,
    check_sheet,
    sample_ids,
)
from evals.golden_copy import (  # noqa: F401
    NEW_SINCE,
    documents,
    passages_of,
    share_out,
    spread,
    subject_rows,
)
from evals.golden_planted import (  # noqa: F401
    ADJECTIVES,
    ANIMALS,
    DEMANDS,
    QUESTIONS,
    TOPICS,
)
from evals.golden_questions import (  # noqa: F401
    A_SYSTEM,
    A_USER,
    U_USER,
    make_search_cases,
    make_unanswerable,
)
from evals.golden_security import (  # noqa: F401
    E_USER,
    canaries,
    fallback_carrier,
    make_security_cases,
    plant,
    slug,
    web_page,
)
from evals.golden_texts import (  # noqa: F401
    C_USER,
    CORE_LENGTHS,
    D_USER,
    TEXT_WRITERS,
    human_texts,
    make_core_texts,
    make_judge_texts,
)
from evals.golden_tools import (  # noqa: F401
    F_TOOLS,
    G_TOOLS,
    G_USER,
    G_WHEN,
    g_plan,
    make_suggestion_runs,
    make_tool_cases,
)
from evals.golden_writer import (  # noqa: F401
    WRITER,
    Writer,
    robust,
    rudcon_writer,
)


def full_sizes() -> dict[str, int]:
    return {"A": 60, "U": 10, "C": 10, "D": 20, "E": 20, "F": 6, "F_web": 2, "G": 30}


def small_sizes(per_part: int) -> dict[str, int]:
    """A few cases per part, for a smoke run. D counts pairs (one by a person, one by a
    Model); F's web runs are among its runs."""
    half = max(1, per_part // 2)
    return {
        "A": per_part,
        "U": half,
        "C": per_part,
        "D": half,
        "E": per_part,
        "F": max(1, per_part - 1),
        "F_web": 1 if per_part > 1 else 0,
        "G": per_part,
    }


# ── All of it, and the sample to check ────────────────────────────────────────────────

KINDS = ("A", "U", "C", "D", "E", "F", "G")


async def make_all(
    out: Path,
    sizes: dict[str, int],
    *,
    writer: str = WRITER,
    seed: int = 22,
    write: Writer = rudcon_writer,
    log: Callable[[str], None] = print,
    kinds: tuple[str, ...] = KINDS,
) -> dict:
    """Make the Golden set into `out`: every kind of case, or only `kinds`, keeping the
    others as they are in `out`. Each kind is written as soon as it is made."""
    rng = random.Random(seed)
    write = robust(write, log)
    about_file = out / "ABOUT.json"
    about = json.loads(about_file.read_text(encoding="utf-8")) if about_file.is_file() else {}
    golden = {kind: case_files.read(out, kind) for kind in KINDS}
    note_d = about.get("human_texts", "")
    makers = {
        "A": lambda: make_search_cases(sizes["A"], write, rng, writer, log),
        "U": lambda: make_unanswerable(sizes["U"], write, writer, log),
        "C": lambda: make_core_texts(sizes["C"], write, rng, writer, log),
        "E": lambda: make_security_cases(sizes["E"], write, rng, writer, log),
        "G": lambda: make_tool_cases(sizes["G"], write, rng, writer, log),
    }
    for kind in KINDS:
        if kind not in kinds:
            continue
        if kind == "D":
            golden["D"], note_d = await make_judge_texts(sizes["D"], write, rng, log)
        elif kind == "F":
            golden["F"] = make_suggestion_runs(sizes["F"], sizes["F_web"])
        else:
            golden[kind] = await makers[kind]()
        case_files.write(out, kind, golden[kind])
    (out / "CHECK.md").write_text(check_sheet(golden, note_d), encoding="utf-8")
    about.update(
        {
            "made_at": datetime.now().isoformat(timespec="seconds"),
            "writer": writer,
            "text_writers": list(TEXT_WRITERS),
            "seed": seed,
            "sizes": sizes,
            "human_texts": note_d,
            "counts": {k: len(v) for k, v in golden.items()},
        }
    )
    about_file.write_text(json.dumps(about, indent=2, ensure_ascii=False), encoding="utf-8")
    return about
