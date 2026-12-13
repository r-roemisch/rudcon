"""How strong a match is, for the report: part A's cases run as "strength".

Search always gives passages, the nearest it has, whether or not any of them answers the
question. This sets the passages the knowledge_base Tool gave beside how close in meaning
each was (1 is the same meaning, 0 none in common), apart for the passage that answers the
question, the others, and the passages given for a question the Knowledge base cannot
answer. Below it, what a floor would do: a score under which a passage found by meaning
alone would no longer be given.
"""

from __future__ import annotations

from html import escape
from statistics import median

from evals.report_scores import done

# The variant of the rows read here, as evals.runner_search names it (STRENGTH).
STRENGTH = "strength"
ABOUT = (
    "For each question, the passages the knowledge_base Tool gives a Model, and how close in "
    "meaning each is to the question: 1 is the same meaning, 0 none in common. Search always "
    "gives the nearest passages it has, also when none answers the question, so the passages "
    "given for the questions the Knowledge base cannot answer stand here beside the right "
    "ones. Found by meaning counts the passages the search by meaning found, which are the "
    "ones that have a score; only by meaning, those no word of the question found."
)
ABOUT_FLOORS = (
    "What a floor would do: a passage found by meaning alone and less close than the floor "
    "would no longer be given. A passage the words of the question found stays."
)
# The kinds of passage given, as the runner names them, and how the table names them.
KINDS = (
    ("right", "The right passage"),
    ("same document", "Another passage of its document"),
    ("other", "A passage of another document"),
    ("no answer", "A passage given for a question with no answer"),
)
CLOSEST = "The closest passage given for a question with no answer"
HEAD = (
    "Passages given", "How many", "Found by meaning", "Only by meaning",
    "Least close", "A tenth are below", "Median", "Closest",
)  # fmt: skip
FLOOR_HEAD = (
    "Floor", "Right passages lost", "Others of its document", "Of other documents",
    "For questions with no answer", "Such questions left with no passage",
)  # fmt: skip
# No floor is tried above the median of the right passages: it would lose half of them.
MOST_FLOORS = 12


def _scores(passages: list[dict]) -> list[float]:
    return sorted(p["meaning_score"] for p in passages if p["meaning_score"] is not None)


def _only_by_meaning(passage: dict) -> bool:
    return passage["found_by"] == ["meaning"]


def _line(name: str, passages: list[dict]) -> dict:
    scores = _scores(passages)
    return {
        "name": name,
        "n": len(passages),
        "by_meaning": len(scores),
        "only_by_meaning": sum(1 for p in passages if _only_by_meaning(p)),
        "lowest": scores[0] if scores else None,
        "tenth": scores[(len(scores) - 1) // 10] if scores else None,
        "median": median(scores) if scores else None,
        "highest": scores[-1] if scores else None,
    }


def _floors(lowest: float, highest: float) -> list[float]:
    """The floors to try, in even steps from just above the least close passage given."""
    # In thousandths, so that a step lands where it is written.
    low, high = round(lowest * 1000), round(highest * 1000)
    step = 50 if high - low > 300 else 25
    first = (low // step + 1) * step
    return [floor / 1000 for floor in range(first, high + 1, step)][:MOST_FLOORS]


def strength_table(rows: list[dict]) -> dict:
    """The lines of the table, the floors tried, and how many questions it rests on. Empty
    unless part A was run as "strength"."""
    mine = done([r for r in rows if r["part"] == "A" and r.get("variant") == STRENGTH])
    if not mine:
        return {}
    answerable = [r for r in mine if r["scores"]["answerable"]]
    unanswerable = [r for r in mine if not r["scores"]["answerable"]]
    given = [p for r in mine for p in r["output"]["given"]]
    by_kind = {kind: [p for p in given if p["is"] == kind] for kind, _ in KINDS}
    lines = [_line(name, by_kind[kind]) for kind, name in KINDS if by_kind[kind]]
    closest = [
        max(scored, key=lambda p: p["meaning_score"])
        for r in unanswerable
        if (scored := [p for p in r["output"]["given"] if p["meaning_score"] is not None])
    ]
    if closest:
        lines.append(_line(CLOSEST, closest))

    def dropped(passages: list[dict], floor: float) -> int:
        return sum(1 for p in passages if _only_by_meaning(p) and p["meaning_score"] < floor)

    floors = []
    every, right = _scores(given), _scores(by_kind["right"])
    for floor in _floors(every[0], median(right)) if every and right else []:
        floors.append(
            {
                "floor": floor,
                "right": dropped(by_kind["right"], floor),
                "same_document": dropped(by_kind["same document"], floor),
                "other": dropped(by_kind["other"], floor),
                "no_answer": dropped(by_kind["no answer"], floor),
                "emptied": sum(
                    1
                    for r in unanswerable
                    if r["output"]["given"]
                    and dropped(r["output"]["given"], floor) == len(r["output"]["given"])
                ),
            }
        )
    return {
        "lines": lines,
        "floors": floors,
        "answerable": len(answerable),
        "unanswerable": len(unanswerable),
        "right_given": len(by_kind["right"]),
        "totals": {kind: len(passages) for kind, passages in by_kind.items()},
    }


def _number(value: float | None) -> str:
    return "–" if value is None else f"{value:.2f}"


def _cells(line: dict) -> list[str]:
    return [
        str(line["n"]),
        str(line["by_meaning"]),
        str(line["only_by_meaning"]),
        _number(line["lowest"]),
        _number(line["tenth"]),
        _number(line["median"]),
        _number(line["highest"]),
    ]


def _floor_cells(floor: dict, table: dict) -> list[str]:
    totals = table["totals"]
    return [
        f"{floor['right']} of {totals['right']}",
        f"{floor['same_document']} of {totals['same document']}",
        f"{floor['other']} of {totals['other']}",
        f"{floor['no_answer']} of {totals['no answer']}",
        f"{floor['emptied']} of {table['unanswerable']}",
    ]


def _rests_on(table: dict) -> str:
    return (
        f"{table['answerable']} questions with an answer, whose right passage was among the "
        f"passages given for {table['right_given']}, and {table['unanswerable']} questions "
        "the Knowledge base cannot answer."
    )


def strength_reading(table: dict) -> str:
    """One sentence on whether a floor tells the right passages from the rest."""
    if not table or not table["floors"]:
        return ""
    harmless = [f for f in table["floors"] if f["right"] == 0]
    totals = table["totals"]
    if not harmless:
        first = table["floors"][0]
        return (
            f"Even the lowest floor tried, {first['floor']:.2f}, loses {first['right']} of "
            f"the {totals['right']} right passages."
        )
    best = harmless[-1]
    rest = best["same_document"] + best["other"]
    return (
        f"The highest floor tried that loses no right passage is {best['floor']:.2f}. It "
        f"takes away {best['no_answer']} of the {totals['no answer']} passages given for "
        f"questions with no answer, leaves {best['emptied']} of {table['unanswerable']} such "
        f"questions with no passage, and takes away {rest} of the "
        f"{totals['same document'] + totals['other']} other passages given for questions "
        "that have one."
    )


def strength_html(table: dict) -> str:
    if not table:
        return ""

    def rows(head: tuple[str, ...], body: list[tuple[str, list[str]]]) -> str:
        top = "<tr>" + "".join(f"<th>{escape(title)}</th>" for title in head) + "</tr>"
        rest = "".join(
            f'<tr><th scope="row">{escape(first)}</th>'
            + "".join(f'<td class="n">{escape(cell)}</td>' for cell in cells)
            + "</tr>"
            for first, cells in body
        )
        return f'<div class="scroll"><table>{top}{rest}</table></div>'

    lines = rows(HEAD, [(line["name"], _cells(line)) for line in table["lines"]])
    floors = rows(
        FLOOR_HEAD,
        [(f"{floor['floor']:.2f}", _floor_cells(floor, table)) for floor in table["floors"]],
    )
    reading = strength_reading(table)
    return (
        f'<h2>How strong a match is</h2><p class="what">{escape(ABOUT)} '
        f"{escape(_rests_on(table))}</p>{lines}"
        + (
            f'<p class="what">{escape(ABOUT_FLOORS)} {escape(reading)}</p>{floors}'
            if table["floors"]
            else ""
        )
    )


def strength_markdown(table: dict) -> list[str]:
    if not table:
        return []
    out = ["", "## How strong a match is", "", f"{ABOUT} {_rests_on(table)}", ""]
    out.append("| " + " | ".join(HEAD) + " |")
    out.append("|---|" + "---|" * (len(HEAD) - 1))
    out += [f"| {line['name']} | " + " | ".join(_cells(line)) + " |" for line in table["lines"]]
    if table["floors"]:
        out += ["", f"{ABOUT_FLOORS} {strength_reading(table)}", ""]
        out.append("| " + " | ".join(FLOOR_HEAD) + " |")
        out.append("|---|" + "---|" * (len(FLOOR_HEAD) - 1))
        out += [
            f"| {floor['floor']:.2f} | " + " | ".join(_floor_cells(floor, table)) + " |"
            for floor in table["floors"]
        ]
    return out
