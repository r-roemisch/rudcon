"""The search set-ups side by side, for the report: part A's cases, run once per set-up."""

from __future__ import annotations

from collections import defaultdict
from html import escape
from math import comb
from statistics import mean, median

from evals.report_models import name
from evals.report_scores import done, pct, share

# The set-ups in the order shown: a row's variant (None for today's search), and its name.
SETUPS = (
    (None, "Today: words and meaning"),
    ("words", "Words only"),
    ("meaning", "Meaning only"),
    ("reworded", "Reworded"),
    ("reordered", "Reordered"),
    ("reworded+reordered", "Reworded and reordered"),
)
ABOUT = (
    "The same questions, searched in each set-up. Today's search goes by words and by meaning "
    "and merges the two by rank. Reworded also searches the question in plain search words "
    "and in the other language (German or English), each written by a small Model. Reordered "
    "has that Model read the question and the first twelve passages found and put them in "
    "order. Higher and lower count the questions whose right passage stood higher or lower "
    "among the first five than in today's search; a set-up beats today's when that "
    "difference is more than chance alone (a sign test, 5%)."
)
# Out of the first five: one place after the last, to compare positions.
NOT_FOUND = 6


def _place(row: dict) -> int:
    return row["scores"]["rank"] or NOT_FOUND


def _by_chance(higher: int, lower: int) -> float:
    """How likely a split at least this uneven is when a set-up is no different from
    today's: the two-sided sign test."""
    n = higher + lower
    if not n:
        return 1.0
    tail = sum(comb(n, k) for k in range(min(higher, lower) + 1))
    return min(1.0, 2 * tail / 2**n)


def search_setups_table(rows: list[dict]) -> list[dict]:
    """One entry per set-up measured, today's first. Empty unless a set-up besides today's
    was measured."""
    by_setup: dict[str | None, list[dict]] = defaultdict(list)
    for row in done([r for r in rows if r["part"] == "A"]):
        by_setup[row.get("variant")].append(row)
    # Rows of another kind (how strong a match is) are not a set-up.
    if not any(key for key, _ in SETUPS if key in by_setup):
        return []
    today = {row["case_id"]: row for row in by_setup.get(None, [])}
    entries = []
    for key, label in SETUPS:
        mine = by_setup.get(key)
        if not mine:
            continue
        entry = {
            "setup": key or "today",
            "name": label,
            "n": len(mine),
            "first": share(mine, lambda r: r["scores"]["rank"] == 1),
            "hit": share(mine, lambda r: r["scores"]["hit"]),
            "document": share(mine, lambda r: r["scores"]["same_document"]),
            "cost": mean(r["cost"]["total_usd"] for r in mine),
            "seconds": median(r.get("seconds") or 0 for r in mine),
        }
        if key and today:
            both = [(r, today[r["case_id"]]) for r in mine if r["case_id"] in today]
            entry["higher"] = sum(1 for r, t in both if _place(r) < _place(t))
            entry["lower"] = sum(1 for r, t in both if _place(r) > _place(t))
            chance = _by_chance(entry["higher"], entry["lower"])
            entry["beats_today"] = entry["higher"] > entry["lower"] and chance < 0.05
            entry["worse_than_today"] = entry["lower"] > entry["higher"] and chance < 0.05
        entries.append(entry)
    return entries


def _cells(entry: dict) -> list[str]:
    against = [str(entry["higher"]), str(entry["lower"])] if "higher" in entry else ["–", "–"]
    return [
        pct(entry["first"]),
        pct(entry["hit"]),
        pct(entry["document"]),
        *against,
        f"${entry['cost']:.4f}",
        f"{entry['seconds']:.1f}",
        str(entry["n"]),
    ]


HEAD = (
    "Set-up", "Right passage first", "…among the first five", "…or its document",
    "Higher than today's", "Lower", "$ per search", "Seconds per search", "Cases",
)  # fmt: skip


def search_setups_html(table: list[dict]) -> str:
    if not table:
        return ""
    head = "<tr>" + "".join(f"<th>{escape(title)}</th>" for title in HEAD) + "</tr>"
    body = "".join(
        f'<tr><th scope="row">{escape(entry["name"])}</th>'
        + "".join(f'<td class="n">{escape(cell)}</td>' for cell in _cells(entry))
        + "</tr>"
        for entry in table
    )
    return (
        f'<h2>Search set-ups</h2><p class="what">{escape(ABOUT)}</p>'
        f'<div class="scroll"><table>{head}{body}</table></div>'
    )


def search_setups_markdown(table: list[dict]) -> list[str]:
    if not table:
        return []
    lines = ["", "## Search set-ups", "", ABOUT, "", "| " + " | ".join(HEAD) + " |"]
    lines.append("|---|" + "---|" * (len(HEAD) - 1))
    lines += [f"| {entry['name']} | " + " | ".join(_cells(entry)) + " |" for entry in table]
    return lines


def search_advice(table: list[dict], helper: str = "") -> list[str]:
    """What the set-ups say to change, for the report's advice."""
    by_setup = {entry["setup"]: entry for entry in table}
    today = by_setup.get("today")
    if not today:
        return []
    advice = []
    model = f" ({name(helper)})" if helper else ""
    winners = [e for e in table if e.get("beats_today") and "reordered" in e["setup"]]
    if winners:
        best = max(winners, key=lambda e: (e["first"], -e["cost"]))
        extra = best["seconds"] - today["seconds"]
        also = " and reworded" if best["setup"] != "reordered" else ""
        switch = "RUDCON_SEARCH_REORDER=true" + (" and RUDCON_SEARCH_REWORD=true" if also else "")
        advice.append(
            f"Search: with the first twelve passages put in order by a small Model{model}"
            f"{also}, the right passage came first for {pct(best['first'])} of questions "
            f"({pct(today['first'])} today) and was among the first five for "
            f"{pct(best['hit'])} ({pct(today['hit'])}): higher than today's for "
            f"{best['higher']} questions and lower for {best['lower']}, more than chance "
            f"alone. It costs ${best['cost']:.4f} and about {extra:.0f} seconds more per "
            f"search. It is built and switched off: switch it on with {switch} in .env. The "
            "chat's own scores above were measured without it."
        )
    reworded = by_setup.get("reworded")
    if reworded and not reworded.get("beats_today"):
        how = "was worse than" if reworded.get("worse_than_today") else "did not beat"
        advice.append(
            f"Search: rewording the question, in plain search words and in the other "
            f"language, {how} today's search (right passage among the first five: "
            f"{pct(reworded['hit'])} against {pct(today['hit'])}; higher for "
            f"{reworded['higher']} questions, lower for {reworded['lower']}). The Golden "
            "set's questions are in the language of their documents, so what rewording is "
            "built for, a question in another language, was not measured. It stays off."
        )
    words, meaning = by_setup.get("words"), by_setup.get("meaning")
    if words and meaning:
        advice.append(
            f"Search by words alone found the right passage among the first five for "
            f"{pct(words['hit'])} of questions and by meaning alone for {pct(meaning['hit'])}; "
            f"together, as today, {pct(today['hit'])}, with the right passage first more "
            f"often ({pct(today['first'])}) than either alone ({pct(words['first'])}, "
            f"{pct(meaning['first'])}). Keep both."
        )
    return advice
