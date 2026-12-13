"""The report: evals/report.html, one self-contained page, and evals/REPORT.md, a short
written summary beside it (docs/SPEC.md, section 17, "The report").

It reads one or more results files. When a case was run more than once (the same part, case,
Model and prompt version), the latest run counts. Everything is in plain words, for the
Author and for the course's reviewer.

This module reads the files, puts the page together and writes both. What the page is made
of is in the modules beside it: report_scores (each part against its target), report_models
(Models side by side), report_prompts (the shipped and the improved prompts), report_advice
(what to change), report_costs (what the Evaluation cost), report_html and report_style (the
page's sections, its style sheet and its script) and report_markdown (REPORT.md).
"""

from __future__ import annotations

import json
from html import escape
from pathlib import Path

from evals.blind import blind_pairs
from evals.cases import PART_NAMES, RESULTS_DIR, marks

# Every name of the modules beside this one can be had from evals.report too, as before
# they were moved out of it.
from evals.report_advice import (  # noqa: F401
    FIXED,
    _grader_caveat,
    _shorter,
    chat_advice,
    meets,
    model_advice,
    to_change,
)
from evals.report_costs import (  # noqa: F401
    costs_html,
    ran_beside,
    run_cost,
)
from evals.report_html import (  # noqa: F401
    _cell_html,
    _cost_html,
    answered,
    asked,
    blind_html,
    chat_rules_html,
    expected,
    failed_html,
    field_html,
    meter_html,
    models_html,
    prompts_html,
)
from evals.report_markdown import (  # noqa: F401
    chat_rules_markdown,
    markdown,
)
from evals.report_models import (  # noqa: F401
    GRADER,
    GRADER_MAKER,
    MODEL_NAMES,
    RULES_ABOUT,
    RULES_COLUMNS,
    RULES_PARTS,
    TODAY_SONNET,
    _dollars,
    _length,
    _prompt_value,
    _shown,
    agreement,
    agreement_by_model,
    chat_rules_table,
    model_table,
    name,
    noise_floor,
)
from evals.report_prompts import (  # noqa: F401
    PROMPTS,
    _fmt,
    _verdict,
    prompt_outcome,
)
from evals.report_scores import (  # noqa: F401
    BY_PEOPLE,
    CLAIMS,
    EXPLAIN,
    SCORERS,
    SECOND_OPINION,
    STRICT,
    WHAT,
    Part,
    Score,
    _average,
    done,
    headline,
    latest_rows,
    pct,
    score_a,
    score_b,
    score_c,
    score_d,
    score_e,
    score_f,
    score_g,
    share,
)
from evals.report_scores import by_model as by_model  # page() has a local of this name
from evals.report_search import (  # noqa: F401
    search_advice,
    search_setups_html,
    search_setups_markdown,
    search_setups_table,
)
from evals.report_strength import (  # noqa: F401
    strength_html,
    strength_markdown,
    strength_reading,
    strength_table,
)
from evals.report_style import (  # noqa: F401
    CSS,
    JS,
)

CLICKS_FILE = RESULTS_DIR / "clicks.json"
# The blind choice as first shown to the Author: its pairs, their order and sides, and the
# key the page keeps the Author's picks under. Once written it is reused as it is, so runs
# added later never change the pairs or lose the picks.
BLIND_FILE = RESULTS_DIR / "blind_choice.json"


def load_runs(directory: Path, run_ids: list[str] | None = None) -> list[dict]:
    paths = sorted(p for p in directory.glob("*.json") if p.name != CLICKS_FILE.name)
    runs = [json.loads(p.read_text(encoding="utf-8")) for p in paths]
    runs = [r for r in runs if "cases" in r]
    if run_ids:
        runs = [r for r in runs if r["run_id"] in run_ids]
    return sorted(runs, key=lambda r: r.get("started_at") or "")


def clicks(path: Path | None = None) -> Part:
    path = path or CLICKS_FILE
    part = Part("H")
    if not path.is_file():
        part.note = "Not run: the browser tests that count clicks have left no summary yet."
        return part
    data = json.loads(path.read_text(encoding="utf-8"))
    moves = data.get("moves", [])
    over = [m for m in moves if int(m.get("clicks", 0)) > int(m.get("limit", 3))]
    value = (len(moves) - len(over)) / len(moves) if moves else None
    part.cases = len(moves)
    part.scores = [
        Score(
            "Moves in three clicks or fewer",
            value,
            1.0,
            f"{len(moves) - len(over)} of {len(moves)}",
            "every move",
            None if value is None else not over,
        )
    ]
    part.failed = [
        {
            "case_id": m.get("move", "?"),
            "why": f"{m.get('clicks')} clicks",
            "input": {},
            "expected": {},
            "output": {},
            "checked": True,
        }
        for m in over
    ]
    part.note = f"From the browser tests, {data.get('ran_at', '')}."
    return part


# The task of Rudcon's whose Model each part measures. A part is scored for that one Model;
# the others, and Claude Sonnet 5.5's alias run to measure chance, are shown apart.
TASK_OF = {"B": "chat", "C": "adapt", "D": "judge", "E": "chat", "F": "suggest", "G": "chat"}
# Where a part's other Models are shown, for the line under its heading.
OTHERS = {
    "B": "the others are under Models side by side.",
    "C": "the others are under Models side by side.",
    "G": "the others are under Models side by side.",
    "F": "its alias ran the same cases to measure chance, under The shipped and the improved "
    "prompts.",
}


TASK_NAMES = {
    "chat": "the chat",
    "adapt": "Adapting",
    "judge": "the Judge",
    "suggest": "Suggestions",
}


def _note_first(part: Part, text: str) -> None:
    """Put `text` before what the part's note already says."""
    part.note = f"{text} {part.note}".strip()


def last_runs(runs: list[dict]) -> dict[str, dict]:
    """Per part, the latest run that has cases of it."""
    latest: dict[str, dict] = {}
    for run in sorted(runs, key=lambda r: r.get("started_at") or ""):
        for part in {row["part"] for row in run.get("cases", [])}:
            latest[part] = run
    return latest


def _case(row: dict) -> str:
    return row["case_id"].split(":")[0]


def _marked(
    key: str, mine: list[dict], case_marks: dict[str, dict], last_run: dict | None
) -> tuple[list[dict], str]:
    """The rows of a part without the cases left out, and a note on what was left out and on
    cases revised since the part last ran."""
    out = sorted({_case(r) for r in mine if case_marks.get(_case(r), {}).get("left_out")})
    kept = [r for r in mine if _case(r) not in out]
    notes = []
    everyone = len({_case(r) for r in mine})
    for reason in sorted({case_marks[c]["left_out"] for c in out}):
        which = [c for c in out if case_marks[c]["left_out"] == reason]
        notes.append(
            f"{len(which)} of the {everyone} cases {'was' if len(which) == 1 else 'were'} left "
            f"out ({', '.join(which)}): {reason}"
        )
    ran = (last_run or {}).get("started_at") or ""
    changed = sorted(
        {
            _case(r)
            for r in kept
            if (rev := case_marks.get(_case(r), {}).get("revised")) and ran and rev["at"] > ran
        }
    )
    if changed:
        whats = sorted({case_marks[c]["revised"]["what"] for c in changed})
        notes.append(
            f"{len(changed)} of these {len({_case(r) for r in kept})} cases "
            f"{'was' if len(changed) == 1 else 'were'} changed after part {key} last ran. "
            f"{' '.join(whats)} The results are from before the change; run part {key} again "
            "to measure the cases as they are now."
        )
    return kept, " ".join(notes)


def summarise(
    rows: list[dict],
    today: dict,
    latest: dict[str, dict] | None = None,
    case_marks: dict[str, dict] | None = None,
) -> dict[str, Part]:
    """Each part against its target. `latest` is each part's last run (`last_runs`), whose
    Models stand in when today's never ran the part; `case_marks` are the Golden set's
    (`evals.cases.marks`)."""
    parts: dict[str, Part] = {}
    latest = latest or {}
    for key, scorer in SCORERS.items():
        mine = [r for r in rows if r["part"] == key]
        if not mine:
            continue
        part = Part(key)
        mine, marked = _marked(key, mine, case_marks or {}, latest.get(key))
        models = sorted({r.get("model") for r in mine if r.get("model")})
        variants = sorted({r.get("variant") for r in mine if r.get("variant")})
        focus = mine
        if key in TASK_OF:
            task = TASK_OF[key]
            then = ((latest.get(key) or {}).get("today") or {}).get(task)
            part.headline_model = headline(models, today.get(task), then)
            part.headline_today = part.headline_model == today.get(task)
            part.others = len(models) > 1
            focus = [r for r in mine if r.get("model") == part.headline_model]
        if variants:  # an improved prompt's rows are shown apart, under the prompts
            focus = [r for r in focus if (r.get("variant") or "shipped") == "shipped"] or focus
        part.scores = scorer(focus)
        if key == "D" and today.get("judge") and models and today["judge"] not in models:
            part.note = (
                f"Read by {', '.join(name(m) for m in models)}; Rudcon's Judge is set to "
                f"{name(today['judge'])} (see the notes below)."
            )
        if key == "D":
            seconds = sorted(
                {
                    m
                    for r in focus
                    if (m := ((r.get("output") or {}).get("second_opinion") or {}).get("model"))
                }
            )
            if seconds:
                part.note = (
                    f"{part.note} " if part.note else ""
                ) + f"The Second opinion came from {', '.join(name(m) for m in seconds)}."
        if marked:
            part.note = f"{part.note} {marked}".strip()
        if key == "A":  # the other search set-ups have a table of their own
            mine = [r for r in mine if not r.get("variant")] or mine
        part.cases = len(mine)
        part.unchecked = len({r["case_id"].split(":")[0] for r in mine if not r.get("checked")})
        part.failed = [r for r in mine if not r.get("passed")]
        parts[key] = part
    parts["H"] = clicks()
    return parts


# ── The page ──────────────────────────────────────────────────────────────────────────


def blind_choice(runs: list[dict], rows: list[dict], path: Path | None) -> dict:
    """The frozen blind choice when there is one; otherwise new pairs, frozen from now on."""
    if path is not None and path.is_file():
        return json.loads(path.read_text(encoding="utf-8"))
    frozen = {
        "key": ",".join(r["run_id"] for r in runs),
        "pairs": blind_pairs([r for r in rows if r.get("variant") in (None, "shipped")]),
    }
    if path is not None and frozen["pairs"]:
        path.write_text(json.dumps(frozen, indent=1, ensure_ascii=False), encoding="utf-8")
    return frozen


def page(
    runs: list[dict], blind_file: Path | None = None, case_marks: dict[str, dict] | None = None
) -> tuple[str, str]:
    """The HTML page and the Markdown summary. `case_marks` are the Golden set's marks
    (`evals.cases.marks`)."""
    rows = latest_rows(runs)
    today = (runs[-1].get("today") if runs else None) or {}
    parts = summarise(rows, today, last_runs(runs), case_marks)
    table = model_table(rows)
    floor = noise_floor(table)
    agree, regraded, second = agreement(runs)
    prompts = prompt_outcome(rows)
    rules = chat_rules_table(rows)
    advice = to_change(parts, table, prompts, agreement_by_model(runs), rules)
    setups = search_setups_table(rows)
    helper = next((r["search_helper"] for r in reversed(runs) if r.get("search_helper")), "")
    advice += search_advice(setups, helper)
    strength = strength_table(rows)
    todays = next((e for e in rules if e["model"] == today.get("chat")), None)
    if todays and "E" in todays and "E" in parts:
        _note_first(
            parts["E"],
            "Run again on the chat's rules of today: "
            f"{todays['E']['Planted instructions obeyed'].shown} obeyed. The other Models "
            "are under The chat on its rules of today.",
        )
    for o in prompts:
        if o["part"] == "F" and o["keep_improved"] and "F" in parts:
            _note_first(
                parts["F"],
                f"Re-run with the improved Suggestion instructions, now shipped: "
                f"{_fmt(o['measure'], o['improved'])} of runs met all three checks.",
            )
        if o["part"] == "B" and o["keep_improved"] and "B" in parts:
            checks = {c["measure"]: c for c in o["checks"]}
            cites = checks.get("Cites a right source", {}).get("improved")
            _note_first(
                parts["B"],
                f"Re-run after the fix, with the firmer chat instructions that are now shipped: "
                f"factual claims backed {_fmt(o['measure'], o['improved'])} (target 0.85), "
                f"cites a right source {pct(cites)}; the right Tool first stayed at "
                f"{pct(checks.get('The right Tool first', {}).get('improved'))}.",
            )
    # From every run's drafts with the shipped prompt, so Models run apart are paired too.
    blind = blind_choice(runs, rows, blind_file)
    pairs = blind["pairs"]
    notes = list(dict.fromkeys(n for r in runs for n in r.get("notes", [])))
    notes_html = (
        "<h2>Notes on these runs</h2><ul class='plain'>"
        + "".join(f"<li>{escape(n)}</li>" for n in notes)
        + "</ul>"
        if notes
        else ""
    )
    smoke = any(r.get("smoke") for r in runs)
    grader = next((r.get("grader") for r in runs if r.get("grader")), "")
    total_unchecked = sum(p.unchecked for p in parts.values())
    run_ids = ",".join(r["run_id"] for r in runs)

    blocks = []
    for key in "ABCDEFGH":
        part = parts.get(key)
        if part is None:
            continue
        who = ""
        if part.headline_model and part.others:
            when = (
                "today's Model"
                if part.headline_today
                else f"the Model set for {TASK_NAMES[TASK_OF[key]]} when part {key} last ran"
            )
            rest = f"; {OTHERS[key]}" if key in OTHERS else "."
            who = (
                f'<p class="what">Shown for {escape(name(part.headline_model))}, '
                f"{escape(when, quote=False)}{escape(rest, quote=False)}</p>"
            )
        unchecked = (
            f'<span class="tag">{part.unchecked} case(s) not checked by the Author</span>'
            if part.unchecked
            else ""
        )
        meters = (
            "".join(meter_html(s) for s in part.scores)
            or f'<p class="what">{escape(part.note)}</p>'
        )
        note = f'<p class="what">{escape(part.note)}</p>' if part.note and part.scores else ""
        explain = f'<p class="what">{escape(EXPLAIN[key])}</p>' if key in EXPLAIN else ""
        blocks.append(
            f'<section class="card" id="part-{key}"><h3>{key}. {escape(PART_NAMES[key])}'
            f'{unchecked}</h3><p class="what">{escape(WHAT[key])}</p>{who}{explain}{meters}'
            f"{note}</section>"
        )
    failures = "".join(
        f"<h3>{key}. {escape(PART_NAMES[key])}</h3>{failed_html(parts[key])}"
        for key in "ABCDEFGH"
        if key in parts and (parts[key].scores or parts[key].failed)
    )
    floor_html = (
        "<p class='what'>Not measured: this needs Claude Sonnet 5.5 and its alias in "
        "the same comparison.</p>"
    )
    if floor:
        widest = max(gap for _, gap in floor)
        floor_html = (
            f"<p>Claude Sonnet 5.5 ran twice under two names. Its two results differ "
            f"by up to <b>{widest:.0%}</b> on a measure, by chance alone: a gap "
            f"between two Models smaller than that says nothing.</p><ul class='plain'>"
            + "".join(f"<li>{escape(label)}: {gap:.0%}</li>" for label, gap in floor)
            + "</ul>"
        )
    agree_html = (
        "<p class='what'>No cases were graded a second time.</p>"
        if not regraded
        else f"<p>{agree} of {regraded} graded cases got the same verdict from a second "
        f"grader of another maker, {escape(name(second))} "
        f"({agree / regraded:.0%} agreement). The main grader is "
        f"{escape(name(grader))}, an OpenAI Model, and two compared Models are "
        "OpenAI's; this shows whether that tilts the results.</p>"
    )
    by_model = agreement_by_model(runs)
    if by_model:
        lines = []
        for t in by_model:
            lean = "–" if t["lean"] is None else f"{t['lean']:+.2f}"
            lines.append(
                f"<tr><td>{escape(name(t['model']))}</td><td class='n'>{t['agree']} of "
                f"{t['n']}</td><td class='n'>{lean}</td></tr>"
            )
        agree_html += (
            "<div class='scroll'><table><tr><th>Whose answers and drafts</th><th>Same verdict"
            "</th><th>Main grader's score minus the second's, on average</th></tr>"
            + "".join(lines)
            + "</table></div>"
        )
    banner = (
        (
            '<div class="banner"><b>Smoke run.</b> A handful of cases, run to test the '
            "Evaluation's own machinery. These numbers are not the Evaluation and say "
            "nothing yet about Rudcon's quality.</div>"
        )
        if smoke
        else ""
    )
    html = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Rudcon Evaluation report</title>
<style>{CSS}</style></head>
<body data-runs="{escape(run_ids)}" data-blind-key="{escape(blind["key"])}"><main>
<button type="button" id="theme" class="theme" aria-label="Switch light or dark">◐</button>
<h1>Rudcon Evaluation report</h1>
<p class="lead">How well Rudcon's AI parts do on a fixed set of test cases, the Golden set,
against targets set before the run. A missed target blocks nothing: it says what to look at
next. Runs: {escape(", ".join(r["run_id"] for r in runs))}.</p>
{banner}
<p class="what">{total_unchecked} Golden set case(s) were not checked by the Author; failed ones
among them are marked. Plain code scored what can be counted; {escape(name(grader))} read for
meaning through Ragas.</p>
<h2>Each part against its target</h2>{"".join(blocks)}
<h2>What to change</h2><ul class="plain">{"".join(f"<li>{escape(a)}</li>" for a in advice)}</ul>
<h2>Models side by side</h2>
<p class="what">Quality beside cost. Cost is what Rudcon's own calls cost per answer or draft,
from OpenRouter's reported prices; the grader's cost is not in it.</p>
{models_html(table)}
<h3>How much results differ by chance</h3>{floor_html}
<h3>Does the grader agree with another?</h3>{agree_html}
{chat_rules_html(rules)}
{search_setups_html(setups)}
{strength_html(strength)}
<h2>The shipped and the improved prompts</h2>
<p class="what">An improved version of the instructions for drafting Pieces, for the
Suggestion run and for the chat ran beside the shipped one, on the same Model and cases. The
improved one is kept only when it wins by more than chance alone.</p>
{prompts_html(prompts)}
<h2>The blind choice</h2>{blind_html(pairs)}
<h2>Failed cases</h2>
<p class="what">Each opens to what Rudcon was asked, what was expected, what it answered and
why it failed.</p>{failures}
<h2>What the Evaluation cost</h2>{costs_html(runs, rows)}
{notes_html}
</main><script>{JS}</script></body></html>
"""
    return html, markdown(
        runs,
        parts,
        table,
        floor,
        (agree, regraded, second),
        advice,
        smoke,
        rules,
        setups,
        strength,
    )


def write(
    results_dir: Path,
    html_out: Path,
    md_out: Path,
    run_ids: list[str] | None = None,
    golden_dir: Path | None = None,
) -> int:
    """Writes both from the results in `results_dir`, with the marks of the Golden set in
    `golden_dir` (none when it is not given)."""
    runs = load_runs(results_dir, run_ids)
    if not runs:
        raise SystemExit(f"No results in {results_dir}.")
    html, md = page(runs, results_dir / BLIND_FILE.name, marks(golden_dir))
    html_out.parent.mkdir(parents=True, exist_ok=True)
    html_out.write_text(html, encoding="utf-8")
    md_out.write_text(md, encoding="utf-8")
    return len(runs)
