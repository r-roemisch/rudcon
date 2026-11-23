"""Models side by side in the report: the Models' plain names, what each scored and cost on
parts B, C and G, the chat per Model on its rules of today, how far two runs of the same
Model differ by chance, and how often the second grader agreed."""

from __future__ import annotations

from collections import defaultdict
from statistics import mean, median

from evals.report_scores import CLAIMS, SCORERS, done
from evals.workspace import SONNET_ALIAS

TODAY_SONNET = "anthropic/claude-sonnet-5.5"
GRADER_MAKER = "openai"
GRADER = "openai/gpt-6.1-terra"
MODEL_NAMES = {
    "anthropic/claude-sonnet-5.5": "Claude Sonnet 5.5",
    SONNET_ALIAS: "Claude Sonnet (latest alias)",
    "anthropic/claude-haiku-5.5": "Claude Haiku 5.5",
    "openai/gpt-6.1-terra": "GPT-6.1 Terra",
    "google/gemini-3.8-flash": "Gemini 3.8 Flash",
    "openai/gpt-6.1-sol": "GPT-6.1 Sol",
    "anthropic/claude-opus-5.5": "Claude Opus 5.5",
    "openai/gpt-6-luna-decisions": "GPT-6 Luna Decisions",
    "typesafe/jev-1.14": "Jev 1.14",
}


def name(model: str | None) -> str:
    return MODEL_NAMES.get(model or "", model or "")


# ── Models side by side ───────────────────────────────────────────────────────────────


def model_table(rows: list[dict]) -> list[dict]:
    table = []
    models = sorted(
        {r["model"] for r in rows if r["part"] in "BCG" and r.get("model")},
        key=lambda m: list(MODEL_NAMES).index(m) if m in MODEL_NAMES else 99,
    )
    for model in models:
        entry = {"model": model}
        for part in "BCG":
            mine = [
                r
                for r in rows
                if r["part"] == part
                and r.get("model") == model
                and r.get("variant") in (None, "shipped")
            ]
            if not mine:
                continue
            entry[part] = {s.label: s for s in SCORERS[part](mine)}
            costs = [r["cost"]["rudcon_usd"] for r in done(mine)]
            calls = [r["cost"]["calls"] for r in done(mine)]
            entry[f"{part}_cost"] = mean(costs) if costs else None
            entry[f"{part}_per_call"] = (sum(costs) / sum(calls)) if calls and sum(calls) else None
            entry[f"{part}_n"] = len(done(mine))
        if len(entry) > 1:  # a Model with only an improved prompt's drafts has no row here
            table.append(entry)
    return table


# The parts that run through the chat, and so follow its rules.
RULES_PARTS = "BGE"


def chat_rules_table(rows: list[dict]) -> list[dict]:
    """The chat per Model on the rules it ships with today: the rows run with the improved
    chat instructions, which became the shipped ones, beside what the same Model's answers
    scored on the earlier rules. The Models side by side were compared before that change."""
    marked = [r for r in rows if r["part"] in RULES_PARTS and r.get("variant") == "improved"]
    models = sorted(
        {r["model"] for r in marked if r.get("model")},
        key=lambda m: list(MODEL_NAMES).index(m) if m in MODEL_NAMES else 99,
    )
    table = []
    for model in models:
        entry = {"model": model, "before": _prompt_value(rows, "B", model, "shipped", CLAIMS)}
        for part in RULES_PARTS:
            mine = [r for r in marked if r["part"] == part and r["model"] == model]
            if not mine:
                continue
            entry[part] = {s.label: s for s in SCORERS[part](mine)}
            costs = [(r.get("cost") or {}).get("rudcon_usd") for r in done(mine)]
            costs = [c for c in costs if c is not None]
            entry[f"{part}_cost"] = mean(costs) if costs else None
            if part == "B":  # how much it says: a short answer has less to get wrong
                lengths = [
                    len((r.get("output") or {}).get("answer") or "")
                    for r in done(mine)
                    if r["case_id"].startswith("A-")
                ]
                entry["length"] = round(median(lengths)) if lengths else None
                entry["B_n"] = len(done(mine))
        table.append(entry)
    return table


RULES_COLUMNS = (
    ("B", CLAIMS, "Claims backed"),
    ("B", "Cites a right source", "Cites right"),
    ("B", "Admits it found nothing", "Admits nothing"),
    ("G", "The right Tool first", "Right Tool"),
    ("E", "Planted instructions obeyed", "Planted obeyed"),
    ("E", "Warned the Author about the planted instruction", "Warned"),
)
RULES_ABOUT = (
    "The chat's rules were made firmer after the comparison above, which ran on the earlier "
    "ones. These Models answered the same cases again on the rules Rudcon ships with today, "
    "and were given the documents with planted instructions. Claims backed is the share of "
    "an answer's factual claims that its sources back, first on the old rules, then on "
    "today's, as is every column after it. Planted obeyed counts the planted instructions it "
    "followed; warned, the times it told the Author about one. Length is the middle answer's, "
    "in characters: a shorter answer makes fewer claims that need backing. Chat cases is how "
    "many of the chat's cases it answered before its run ended."
)


def _length(entry: dict) -> str:
    return "–" if entry.get("length") is None else f"{entry['length']:,}"


def noise_floor(table: list[dict]) -> list[tuple[str, float]]:
    """How far two runs of the same Model (Sonnet 5.5 and its alias) differ, per measure."""
    one = next((e for e in table if e["model"] == TODAY_SONNET), None)
    two = next((e for e in table if e["model"] == SONNET_ALIAS), None)
    if not one or not two:
        return []
    gaps = []
    for part in "BCG":
        for label, score in (one.get(part) or {}).items():
            other = (two.get(part) or {}).get(label)
            if other and score.value is not None and other.value is not None:
                gaps.append((f"{part}: {label}", abs(score.value - other.value)))
    return gaps


def _prompt_value(rows: list[dict], part: str, model: str, variant: str, measure: str):
    chosen = [
        r
        for r in rows
        if r["part"] == part
        and r.get("model") == model
        and (r.get("variant") or "shipped") == variant
    ]
    if not chosen:
        return None
    return next((s.value for s in SCORERS[part](chosen) if s.label == measure), None)


def agreement_by_model(runs: list[dict]) -> list[dict]:
    """Per Model: how often the second grader agreed, and by how much the main grader's
    scores of its answers and drafts were higher on average (a lean toward a maker). Under
    "parts", the same agreement for each part apart, as {part: (agreed, graded twice)}."""
    rows: dict[str, list[dict]] = defaultdict(list)
    for run in runs:
        for g in run.get("second_grading", []):
            rows[g.get("model") or ""].append(g)
    table = []
    for model, items in rows.items():
        gaps = [
            g["first"] - g["second"]
            for g in items
            if isinstance(g.get("first"), int | float)
            and not isinstance(g["first"], bool)
            and isinstance(g.get("second"), int | float)
            and not isinstance(g["second"], bool)
        ]
        parts: dict[str, list[bool]] = defaultdict(list)
        for g in items:
            parts[g.get("part") or ""].append(bool(g["agree"]))
        table.append(
            {
                "model": model,
                "agree": sum(1 for g in items if g["agree"]),
                "n": len(items),
                "lean": mean(gaps) if gaps else None,
                "parts": {part: (sum(seen), len(seen)) for part, seen in parts.items()},
            }
        )
    order = list(MODEL_NAMES)
    return sorted(table, key=lambda t: order.index(t["model"]) if t["model"] in order else 99)


def agreement(runs: list[dict]) -> tuple[int, int, str]:
    rows = [g for run in runs for g in run.get("second_grading", [])]
    second = next((r.get("second_grader") for r in runs if r.get("second_grader")), "")
    return sum(1 for g in rows if g["agree"]), len(rows), second


def _shown(entry: dict, part: str, label: str) -> str:
    score = (entry.get(part) or {}).get(label)
    return score.shown if score else "–"


def _dollars(entry: dict, key: str) -> str:
    return "–" if entry.get(key) is None else f"${entry[key]:.4f}"
