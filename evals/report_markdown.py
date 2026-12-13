"""REPORT.md: the short written summary beside the report's page, as Markdown."""

from __future__ import annotations

from evals.cases import PART_NAMES
from evals.report_costs import run_cost
from evals.report_models import (
    RULES_ABOUT,
    RULES_COLUMNS,
    _dollars,
    _length,
    _shown,
    agreement_by_model,
    name,
)
from evals.report_prompts import PROMPTS, _fmt, _verdict, prompt_outcome
from evals.report_scores import CLAIMS, latest_rows
from evals.report_search import search_setups_markdown
from evals.report_strength import strength_markdown


def chat_rules_markdown(rules: list[dict]) -> list[str]:
    if not rules:
        return []
    lines = [
        "",
        "## The chat on its rules of today",
        "",
        RULES_ABOUT,
        "",
        "| Model | Claims backed, old rules | "
        + " | ".join(title for _, _, title in RULES_COLUMNS)
        + " | Length | $ per answer | Chat cases |",
        "|---|---|" + "---|" * (len(RULES_COLUMNS) + 3),
    ]
    for e in rules:
        lines.append(
            f"| {name(e['model'])} | {_fmt(CLAIMS, e['before'])} | "
            + " | ".join(_shown(e, part, label) for part, label, _ in RULES_COLUMNS)
            + f" | {_length(e)} | {_dollars(e, 'B_cost')} | {e.get('B_n', '–')} |"
        )
    return lines


def markdown(
    runs, parts, table, floor, agree, advice, smoke, rules=(), setups=(), strength=None
) -> str:
    lines = ["# Rudcon Evaluation: summary", ""]
    if smoke:
        lines += [
            "> **Smoke run.** A handful of cases to test the Evaluation's machinery; these "
            "numbers are not the Evaluation.",
            "",
        ]
    lines += [
        f"Runs: {', '.join(r['run_id'] for r in runs)}. The full page is "
        "[report.html](report.html).",
        "",
        "## Each part against its target",
        "",
        "| Part | Measure | Result | Target | |",
        "|---|---|---|---|---|",
    ]
    for key in "ABCDEFGH":
        part = parts.get(key)
        if not part:
            continue
        if not part.scores:
            lines.append(f"| {key}. {PART_NAMES[key]} | {part.note} | | | |")
        for s in part.scores:
            mark = {True: "met", False: "missed", None: ""}[s.met]
            lines.append(
                f"| {key}. {PART_NAMES[key]} | {s.label} | {s.shown} | {s.target_shown} | {mark} |"
            )
    part_notes = [
        f"- {k}. {parts[k].note}"
        for k in "ABCDEFG"
        if k in parts and parts[k].note and parts[k].scores
    ]
    if part_notes:
        lines += [""] + part_notes
    lines += ["", "## What to change", ""] + [f"- {a}" for a in advice]
    if table:
        lines += [
            "",
            "## Models side by side",
            "",
            "| Model | Chat: factual claims backed | "
            "Drafts: nothing invented | Right Tool | $ per answer | $ per draft |",
            "|---|---|---|---|---|---|",
        ]
        for e in table:
            lines.append(
                f"| {name(e['model'])} | "
                f"{_shown(e, 'B', CLAIMS)} | "
                f"{_shown(e, 'C', 'Nothing invented')} | "
                f"{_shown(e, 'G', 'The right Tool first')} | "
                f"{_dollars(e, 'B_cost')} | {_dollars(e, 'C_cost')} |"
            )
    if floor:
        lines += [
            "",
            f"Two runs of Claude Sonnet 5.5 under two names differ by up to "
            f"{max(g for _, g in floor):.0%} on a measure: the noise floor.",
        ]
    if agree[1]:
        lines += [
            "",
            f"A second grader ({name(agree[2])}) agreed on {agree[0]} of {agree[1]} "
            "regraded cases.",
        ]
        for t in agreement_by_model(runs):
            lean = (
                ""
                if t["lean"] is None
                else f"; main grader's score minus the second's {t['lean']:+.2f}"
            )
            lines.append(f"- {name(t['model'])}: same verdict {t['agree']} of {t['n']}{lean}.")
    lines += chat_rules_markdown(list(rules))
    lines += search_setups_markdown(list(setups))
    lines += strength_markdown(strength or {})
    outcomes = prompt_outcome(latest_rows(runs))
    if outcomes:
        lines += ["", "## The shipped and the improved prompts", ""]
        for o in outcomes:
            checks = "".join(
                f"; {c['measure'].lower()} ({c['part']}) {_fmt(c['measure'], c['shipped'])} "
                f"→ {_fmt(c['measure'], c['improved'])}"
                for c in o["checks"]
            )
            lines.append(
                f"- Prompt for {PROMPTS[o['part']][0]} ({name(o['model'])}, "
                f"{o['measure'].lower()}): shipped {_fmt(o['measure'], o['shipped'])}, "
                f"improved {_fmt(o['measure'], o['improved'])}{checks}. {_verdict(o)}"
            )
    notes = list(dict.fromkeys(n for r in runs for n in r.get("notes", [])))
    if notes:
        lines += ["", "## Notes", ""] + [f"- {n}" for n in notes]
    # The round on the Author's own key is counted apart from the temporary key's money.
    own = [r for r in runs if (r.get("budget") or {}).get("own_key")]
    runs = [r for r in runs if r not in own]
    spent = sum(run_cost(r, runs) for r in runs)
    total = max(((r.get("budget") or {}).get("evaluation_total_usd", 0) for r in runs), default=0)
    ceiling = max(((r.get("budget") or {}).get("ceiling_usd", 0) for r in runs), default=0)
    of = (
        f"${ceiling:.2f}: its first $35, and $20 more that the Author gave on 23 November "
        "2026 at 12:20 for the runs until 13:00"
        if ceiling > 35
        else "its $35"
    )
    lines += [
        "",
        f"These runs cost ${spent:.2f} in all. With the Golden set, the smoke run and "
        f"the checks, the Evaluation had spent ${total:.2f} by the last run, of {of}.",
    ]
    if own:
        round_spent = max(r["budget"]["evaluation_total_usd"] for r in own)
        round_ceiling = max(r["budget"]["ceiling_usd"] for r in own)
        measured, allowed = "The search set-ups were", "that one measurement"
        if strength:  # measured later, in the same round
            measured = "The search set-ups and, on 13 December 2026, how strong a match is were"
            allowed = "part A"
        lines += [
            "",
            f"{measured} measured after the temporary key had ended, with the "
            f"Author's own key: ${round_spent:.2f} of the ${round_ceiling:.2f} the Author "
            f"allowed for {allowed} on 23 November 2026.",
        ]
    return "\n".join(lines) + "\n"
