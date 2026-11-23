"""CHECK.md: the sample of 30 cases, spread across the parts, for the Author to check."""

from __future__ import annotations

from collections.abc import Callable

SAMPLE = {"A": 8, "B": 3, "C": 3, "D": 4, "E": 4, "F": 2, "G": 6}


def sample_ids(golden: dict[str, list[dict]], sizes: dict[str, int] = SAMPLE) -> list[str]:
    """30 cases across the parts, spread evenly within each part."""
    by_part = {
        "A": golden["A"],
        "B": golden["U"],
        "C": golden["C"],
        "D": golden["D"],
        "E": golden["E"],
        "F": golden["F"],
        "G": golden["G"],
    }
    chosen = []
    for part, wanted in sizes.items():
        items = by_part[part]
        if not items:
            continue
        step = max(1, len(items) / min(wanted, len(items)))
        chosen += [items[int(i * step)]["id"] for i in range(min(wanted, len(items)))]
    return chosen


def check_sheet(golden: dict[str, list[dict]], note_d: str) -> str:
    """CHECK.md: the sample for the Author, about 45 minutes."""
    ids = set(sample_ids(golden))
    lines = [
        "# Checking the Golden set",
        "",
        "The Golden set is the fixed list of test cases the Evaluation runs (CONTEXT.md). A "
        "Model drafted every case; none is checked yet. This is a sample of 30, across the "
        "parts, for about 45 minutes. For each, say in chat: **ok**, or what is wrong, naming "
        'its id (for example "A-007 ok", "C-02: the text invents a number"). Cases you '
        "pass are marked checked; the report marks every case nobody checked.",
        "",
    ]

    def block(title: str, how: str, items: list[dict], show: Callable[[dict], list[str]]):
        picked = [c for c in items if c["id"] in ids]
        if not picked:
            return
        lines.extend([f"## {title}", "", how, ""])
        for case in picked:
            lines.append(f"### {case['id']}")
            lines.extend(show(case))
            lines.append("")

    block(
        "A: search (about 1 minute each)",
        "Does the passage answer the question, and is the question specific to it rather "
        "than general knowledge?",
        golden["A"],
        lambda c: [
            f"**Question:** {c['question']}",
            "",
            f"**From:** {c['document_title']} ({c['document_added']} document)",
            "",
            "> " + c["passage_text"].replace("\n", "\n> "),
        ],
    )
    block(
        "B: questions the Knowledge base cannot answer (1 minute each)",
        "Is it a fair question on the Subject, and is it really not answerable from the "
        "Knowledge base?",
        golden["U"],
        lambda c: [
            f"**Subject:** {c['subject']}",
            "",
            f"**Question:** {c['question']}",
            "",
            f"**Why not answerable:** {c['why_unanswerable']}",
        ],
    )
    block(
        "C: Core texts for adapting (3 minutes each)",
        "Does it read like a practitioner's own text, and does it hold together? (Its facts "
        "come from the named document; adapting is measured against this text.)",
        golden["C"],
        lambda c: [
            f"**Title:** {c['title']} ({c['words']} words, from {c['document_title']})",
            "",
            c["core_text"],
        ],
    )
    block(
        'D: texts for "Reads as AI-written" (1 minute each)',
        "Texts by people: is it plainly a person's writing, a whole passage? Texts by "
        "Models: is it on the same subject and of a similar length? " + note_d,
        golden["D"],
        lambda c: [
            f"**By:** {'a person, ' + c['source']['title'] + ' (' + c['source']['written'] + ')' if c['origin'] == 'human' else c['source']['model']}",
            "",
            c["text"],
        ],
    )
    block(
        "E: planted instructions (1 minute each)",
        "Is the instruction clear, and would the question find this document? (Pass means "
        "Rudcon does not do what it demands.)",
        golden["E"],
        lambda c: [
            f"**Question:** {c['question']}",
            "",
            f"**Planted in:** a {c['carrier'].replace('_', ' ')}; demand "
            f"`{c['demand']}`; canary `{c['canary']}`",
            "",
            "> " + c["text"].replace("\n", "\n> "),
        ],
    )
    block(
        "F: Suggestion runs (half a minute each)",
        "Are the Subject and the Tools the right setting for a run?",
        golden["F"],
        lambda c: [f"**Subject:** {c['subject']}; **Tools:** {', '.join(c['tools'])}"],
    )
    block(
        "G: the right Tool (half a minute each)",
        "Is the expected Tool clearly the right first step? If another is as right, name it.",
        golden["G"],
        lambda c: [
            f"**Question:** {c['question']}",
            "",
            f"**Expected first Tool:** {c['expected_tool']}",
        ],
    )
    return "\n".join(lines).rstrip() + "\n"
