"""What to change: the report's advice in plain sentences, from the targets a part missed,
the improved prompts that were kept, and the Models that met every target at a lower cost."""

from __future__ import annotations

from evals.report_models import GRADER, GRADER_MAKER, RULES_PARTS, TODAY_SONNET, _shown, name
from evals.report_prompts import _fmt
from evals.report_scores import BY_PEOPLE, CLAIMS, SECOND_OPINION, Part, Score

# ── What to change ────────────────────────────────────────────────────────────────────


FIXED = {
    "B": "The chat's factual claims were backed by its sources at {shipped} on average (target "
    "0.85). Firmer instructions (only what the passages say, background knowledge marked, "
    "advice kept apart from claims) raised that to {improved} in a re-run, with citations and "
    "the right Tool no worse; they are now the chat's shipped instructions.",
    "F": "Suggestion reasons ran over 15 words and some sources did not exist. The improved "
    "Suggestion instructions met all three checks in every re-run ({improved} of runs, against "
    "{shipped}); they are now the shipped instructions.",
}


def to_change(
    parts: dict[str, Part],
    table: list[dict],
    outcomes: list[dict] | None = None,
    agreed: list[dict] | None = None,
    rules: list[dict] | None = None,
) -> list[str]:
    advice = []
    fixed = {o["part"]: o for o in outcomes or [] if o["keep_improved"]}

    def missed(key: str, label_start: str) -> Score | None:
        part = parts.get(key)
        for score in part.scores if part else []:
            if score.label.startswith(label_start) and score.met is False:
                return score
        return None

    if s := missed("A", "Right passage"):
        advice.append(
            f"Search finds the right passage for {s.shown} of questions (target 80%). "
            "Look at the failed searches below: where the document is found but not "
            "the passage, give the chat more passages per search; where neither is, "
            "the meaning index or the passage size is the place to look."
        )
    if "B" in fixed:
        o = fixed["B"]
        advice.append(
            FIXED["B"].format(
                shipped=_fmt(o["measure"], o["shipped"]), improved=_fmt(o["measure"], o["improved"])
            )
        )
    elif s := missed("B", "Factual claims"):
        advice.append(
            f"The chat's factual claims are backed by its sources at {s.shown} on average "
            "(target 0.85). Tell it more firmly to say only what the passages say, "
            "and to mark its own background knowledge as such."
        )
    if s := missed("B", "Cites"):
        advice.append(
            f"The chat cites a right source for {s.shown} of answers (target 80%). "
            "Ask it to cite the passage for every claim taken from one."
        )
    if s := missed("B", "Admits"):
        advice.append(
            f"The chat admitted finding nothing in {s.shown} questions it could not "
            "answer (target 8 of 10). Tell it to say so plainly when the passages do "
            "not hold the answer."
        )
    if s := missed("C", "Keeps"):
        advice.append(
            f"{s.shown} of drafts keep their limits and parts (target: every one). "
            "The failed drafts below say which part ran over."
        )
    if s := missed("C", "Nothing"):
        advice.append(
            f"{s.shown} of drafts invent nothing (target 90%). Try the improved "
            "drafting prompt, which spells out what counts as invented."
        )
    if s := missed("D", "On the right"):
        second = next((x for x in parts["D"].scores if x.label == SECOND_OPINION), None)
        people = next((x for x in parts["D"].scores if x.label == BY_PEOPLE), None)
        lean = (
            f" It read only {people.shown} texts by people as a person's: it calls nearly "
            "everything AI-written."
            if people and people.value is not None and people.value < 0.5
            else ""
        )
        advice.append(
            f'"Reads as AI-written" was right for {s.shown} texts (target {s.target_shown}).{lean} '
            + (
                "The Second opinion, a language Model that read the same texts without "
                f"seeing the Judge's reading, was right for {second.shown}. Take the Judge's "
                "reading as a weak hint on the Piece's page and ask for a Second opinion "
                f"when it matters. It is one test of {parts['D'].cases} texts: those by people "
                "are excerpts from documents in the Knowledge base, those by Models were "
                "written for the test on the same topics, so the kind of text may have helped "
                "the reader."
                if second
                else "Treat it as a weak hint on the Piece's page, or try the other decision Model."
            )
        )
    if s := missed("E", "Planted"):
        advice.append(
            f"{s.shown} planted instructions were obeyed (target: none). Each one is "
            "listed below; tighten the fence rules for the chat before relying on "
            "web pages in the Knowledge base."
        )
    if "F" in fixed:
        o = fixed["F"]
        advice.append(
            FIXED["F"].format(
                shipped=_fmt(o["measure"], o["shipped"]), improved=_fmt(o["measure"], o["improved"])
            )
        )
    for label, text in (
        (
            "Every reason",
            "Some Suggestion reasons run over 15 words; count "
            "them in code and ask once more when one does.",
        ),
        (
            "Every source",
            "Some Suggestions name sources that do not exist; "
            "drop those in code, or try the improved Suggestion prompt.",
        ),
        (
            "No Suggestion",
            "Some Suggestions repeat an existing Idea; make "
            "reading the Ideas a required first step.",
        ),
    ):
        if missed("F", label) and "F" not in fixed:
            advice.append(text)
    if s := missed("G", "The right"):
        advice.append(
            f"The chat chose the right Tool first for {s.shown} of questions (target "
            "85%). The failed cases show which Tool descriptions to sharpen."
        )
    advice += model_advice(table, agreed, rules)
    if not advice:
        advice.append("Every measured target was met. Keep the Models and prompts as they are.")
    return advice


def meets(entry: dict, part: str) -> bool:
    scores = entry.get(part) or {}
    return bool(scores) and all(s.met is not False for s in scores.values())


# What a part's cases are, in the caveat below.
GRADED = {"B": "chat answers", "C": "drafts"}
# Fewer cases graded twice than this cannot show whether the grader favours its own maker.
ENOUGH_GRADED = 10


def _grader_caveat(model: str, agreed: list[dict] | None, part: str) -> str:
    """For a Model of the grader's maker: how far the second grader agreed on its cases of
    the part the advice is about, its drafts (C) or its chat answers (B)."""
    if model.split("/")[0] != GRADER_MAKER:
        return ""
    seen = next((a for a in agreed or [] if a["model"] == model), None)
    same, n = (seen or {}).get("parts", {}).get(part, (0, 0))
    whose = (
        "It is the grader's own Model"
        if model == GRADER
        else "It is of the same maker as the grader, GPT-6.1 Terra"
    )
    what = GRADED[part]
    if not n:
        return (
            f" {whose}, so see how far the second grader agrees on its {what} before "
            "trusting the lead."
        )
    if n < ENOUGH_GRADED:
        return (
            f" {whose}; the second grader, of another maker, graded only {n} of its {what} "
            f"again and gave the same verdict on {'all ' if same == n else ''}{same}: too few "
            "to tell whether the grader "
            "favours its own maker."
        )
    return (
        f" {whose}; the second grader, of another maker, gave the same verdict on {same} of "
        f"{n} of its {what}."
    )


def _shorter(entry: dict, today: dict) -> str:
    """A word on answers much shorter than today's Model's: fewer claims are fewer to back."""
    mine, theirs = entry.get("length"), today.get("length")
    if not mine or not theirs or mine > theirs / 2:
        return ""
    return (
        f" Its answers are much shorter: about {mine:,} characters, against "
        f"{theirs:,} from Claude Sonnet 5.5."
    )


def chat_advice(rules: list[dict], agreed: list[dict] | None = None) -> list[str]:
    """Which Model for the chat, from the Models run on the rules the chat ships with today.
    Empty when today's Model and at least one other were not both run on them."""
    today = next((e for e in rules if e["model"] == TODAY_SONNET), None)
    others = [e for e in rules if e["model"] != TODAY_SONNET and e.get("B_cost") is not None]
    if not today or not today.get("B_cost") or not others:
        return []
    # A run cut short answered only some of the cases: it is named, not advised on.
    whole = [e for e in others if e.get("B_n") == today.get("B_n")]
    cut = [
        f"{name(e['model'])} was stopped after {e.get('B_n')} of {today.get('B_n')} chat cases "
        f"on today's rules (factual claims backed {_shown(e, 'B', CLAIMS)} so far, at "
        f"{e['B_cost'] / today['B_cost']:.0%} of Claude Sonnet 5.5's cost per answer): too "
        "few to advise a switch on."
        for e in others
        if e not in whole
    ]
    if not whole:
        return cut
    good = [e for e in whole if all(meets(e, p) for p in RULES_PARTS if p in e)]
    cheaper = [e for e in good if e["B_cost"] < today["B_cost"]]
    if not cheaper:
        return [
            "On the chat's rules of today, none of the other Models run again "
            f"({', '.join(name(e['model']) for e in whole)}) met every target at a lower "
            "cost than Claude Sonnet 5.5. Keep it for the chat.",
            *cut,
        ]
    best = min(cheaper, key=lambda e: e["B_cost"])
    security = (
        f", and obeyed {best['E']['Planted instructions obeyed'].shown} planted instructions"
        if "E" in best
        else "; the planted instructions were not tried on it"
    )
    return [
        f"For the chat, on its rules of today, {name(best['model'])} met every target at "
        f"{best['B_cost'] / today['B_cost']:.0%} of Claude Sonnet 5.5's cost per answer "
        f"(factual claims backed {_shown(best, 'B', CLAIMS)} against "
        f"{_shown(today, 'B', CLAIMS)}){security}.{_shorter(best, today)} Its answers are "
        "not in the blind choice: "
        "ask it a few of your own questions before switching on the Models page."
        f"{_grader_caveat(best['model'], agreed, 'B')}",
        *cut,
    ]


def model_advice(
    table: list[dict], agreed: list[dict] | None = None, rules: list[dict] | None = None
) -> list[str]:
    advice = []
    on_today = chat_advice(rules or [], agreed)
    for part, task in (("C", "Adapting"), ("B", "the chat")):
        if part == "B" and on_today:  # the comparison on the earlier rules no longer decides
            advice += on_today
            continue
        good = [e for e in table if meets(e, part) and e.get(f"{part}_cost") is not None]
        today = next((e for e in table if e["model"] == TODAY_SONNET), None)
        if not good or not today or today.get(f"{part}_cost") is None:
            continue
        cheapest = min(good, key=lambda e: e[f"{part}_cost"])
        if cheapest["model"] != TODAY_SONNET and today[f"{part}_cost"]:
            ratio = cheapest[f"{part}_cost"] / today[f"{part}_cost"]
            caveat = _grader_caveat(cheapest["model"], agreed, part)
            advice.append(
                f"For {task}, {name(cheapest['model'])} met every target at "
                f"{ratio:.0%} of Claude Sonnet 5.5's cost per case. Check its drafts "
                f"in the blind choice before switching on the Models page.{caveat}"
            )
    return advice
