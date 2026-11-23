"""The shipped and the improved version of a prompt in the report: which measure decides,
what each version scored on the same Model and cases, and whether the improved one is kept."""

from __future__ import annotations

from evals.report_models import TODAY_SONNET, _prompt_value
from evals.report_scores import CLAIMS
from evals.workspace import SONNET_ALIAS

# ── The two prompt versions ───────────────────────────────────────────────────────────

# For each prompt with two versions: the part it is measured on, the measure that decides,
# and measures that must not get worse (the chat's instructions also choose the Tool).
PROMPTS = {
    "C": ("drafting Pieces", "Nothing invented", ()),
    "F": ("the Suggestion run", "Runs that meet all three", ()),
    "B": (
        "the chat",
        CLAIMS,
        (
            ("B", "Cites a right source"),
            ("B", "Admits it found nothing"),
            ("G", "The right Tool first"),
        ),
    ),
}


def _fmt(measure: str, value: float | None, sign: bool = False) -> str:
    if value is None:
        return "–"
    if measure == CLAIMS:
        return f"{value:+.2f}" if sign else f"{value:.2f}"
    return f"{value:+.0%}" if sign else f"{value:.0%}"


def prompt_outcome(rows: list[dict]) -> list[dict]:
    """For each prompt with two versions: the shipped and the improved one on the same Model
    and cases, and the gap between Claude Sonnet 5.5 and its alias on the shipped one, which
    is chance alone. The improved prompt is kept only when it wins by more than that gap and
    no measure that must not get worse does."""
    outcomes = []
    for part, (_title, measure, guards) in PROMPTS.items():
        improved_models = sorted(
            {r.get("model") for r in rows if r["part"] == part and r.get("variant") == "improved"}
        )
        if TODAY_SONNET in improved_models:
            # The decision is taken on today's Model; other Models run on the improved
            # version are compared in chat_rules_table.
            improved_models = [TODAY_SONNET]
        for model in improved_models:
            shipped = _prompt_value(rows, part, model, "shipped", measure)
            improved = _prompt_value(rows, part, model, "improved", measure)
            sonnet = _prompt_value(rows, part, TODAY_SONNET, "shipped", measure)
            alias = _prompt_value(rows, part, SONNET_ALIAS, "shipped", measure)
            noise = abs(sonnet - alias) if sonnet is not None and alias is not None else None
            gain = improved - shipped if improved is not None and shipped is not None else None
            checks = []
            for g_part, g_measure in guards:
                before = _prompt_value(rows, g_part, model, "shipped", g_measure)
                after = _prompt_value(rows, g_part, model, "improved", g_measure)
                if before is None and after is None:
                    continue  # not measured for this prompt at all
                ok = None if before is None or after is None else after >= before
                checks.append(
                    {
                        "part": g_part,
                        "measure": g_measure,
                        "shipped": before,
                        "improved": after,
                        "ok": ok,
                    }
                )
            keep = None if gain is None or noise is None else gain > noise
            if keep and any(c["ok"] is None for c in checks):
                keep = None
            elif keep and not all(c["ok"] for c in checks):
                keep = False
            outcomes.append(
                {
                    "part": part,
                    "model": model,
                    "measure": measure,
                    "shipped": shipped,
                    "improved": improved,
                    "noise": noise,
                    "gain": gain,
                    "checks": checks,
                    "keep_improved": keep,
                }
            )
    return outcomes


def _verdict(o: dict) -> str:
    gain, noise = _fmt(o["measure"], o["gain"], True), _fmt(o["measure"], o["noise"])
    worse = [c for c in o["checks"] if c["ok"] is False]
    if o["keep_improved"] is None:
        return (
            "Not decided: the gap between Claude Sonnet 5.5 and its alias, which says how "
            "much is chance, or a measure that must not get worse, was not measured."
        )
    if o["keep_improved"]:
        return (
            f"Keep the improved prompt: it gains {gain}, more than the {noise} the same "
            "Model differs by chance"
            + (", and nothing that must not get worse did." if o["checks"] else ".")
        )
    if o["gain"] is not None and o["noise"] is not None and o["gain"] > o["noise"] and worse:
        names = ", ".join(c["measure"].lower() for c in worse)
        return f"Keep the shipped prompt: the improved one gains {gain}, but {names} got worse."
    return (
        f"Keep the shipped prompt: the improved one gains {gain}, not more than the {noise} "
        "the same Model differs by chance."
    )
