"""The Criteria the Judge asks about (docs/SPEC.md, section 6.3; CONTEXT.md).

Each Criterion is one question with a ladder of five written levels, shown as 1 to 5, from
worst to best. Written levels give a decision model something to compare against, which is
where these models are strongest. "Reads as AI-written" is a yes-or-no Criterion, answered
as a percentage. The Author can add Criteria of their own: a name and one sentence, paired
with the standard ladder from "not at all" to "fully".
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from sqlalchemy.orm import Session

from rudcon import settings_store
from rudcon.errors import RudconError

IDEA = "idea"
TEXT = "text"
LEVEL = "level"
PERCENT = "percent"

OWN_KEY = "criteria:own"


def ticked_key(which: str) -> str:
    return f"criteria:ticked:{which}"


@dataclass(frozen=True, slots=True)
class Criterion:
    key: str
    name: str
    applies_to: str  # IDEA or TEXT, or "piece" for Reads as AI-written
    question: str
    levels: tuple[str, ...] = ()  # five, from 1 to 5; empty for a percentage
    kind: str = LEVEL
    # True when it can only be judged from web sources attached to the Idea.
    needs_sources: bool = False
    own: bool = False


STANDARD_LADDER = ("Not at all", "Slightly", "Partly", "Mostly", "Fully")

FOR_IDEAS = (
    Criterion("fit", "Fit", IDEA,
              "How well does the Idea fit the author's Subjects and their audience?",
              ("Outside the Subjects, for a different audience",
               "Touches a Subject, but the audience would not care",
               "Fits a Subject; the audience might care",
               "Fits a Subject squarely, for the audience it is written for",
               "Exactly what this author's audience comes to them for")),
    Criterion("timeliness", "Timeliness", IDEA,
              "Judging from the attached web sources, how timely is the Idea now?",
              ("Old news: the sources are stale and the moment has passed",
               "Mostly covered already; little reason to publish now",
               "Neither urgent nor stale",
               "Topical: the sources show current interest",
               "Urgent: the sources show it matters right now"),
              needs_sources=True),
    Criterion("originality", "Originality", IDEA,
              "How original is the Idea, compared with the author's own past Core texts and "
              "with what is commonly said about the topic?",
              ("Repeats one of the author's past texts",
               "A common take, said many times elsewhere",
               "A familiar topic with a small new angle",
               "A clear new angle, not in the author's past texts",
               "A genuinely new insight or framing")),
    Criterion("depth", "Depth", IDEA,
              "Is there enough substance in the Idea for a full Core text?",
              ("A single remark, nothing to build on",
               "Enough for a short post at most",
               "Enough for a short text, with some padding",
               "Enough for a solid text",
               "Rich: enough for a long text or a series")),
    Criterion("reach", "Reach potential", IDEA,
              "Compared with the author's best-performing Pieces, how many people could this "
              "Idea reach?",
              ("Far fewer than usual", "Fewer than usual", "About as many as usual",
               "More than usual", "Far more than the author's best so far")),
    Criterion("effort", "Effort", IDEA,
              "How much work would it take the author to turn the Idea into a finished Core "
              "text? Level 5 means the least work.",
              ("A large project: weeks of research or production",
               "Several days of research and writing",
               "A day or two of focused work",
               "A few hours, mostly from what the author knows",
               "Quick: an hour or two from what the author knows already")),
)  # fmt: skip

FOR_TEXTS = (
    Criterion("delivers", "Delivers on the Idea", TEXT,
              "Does the Core text deliver what its Idea promised?",
              ("Misses the Idea", "Touches the Idea but wanders off",
               "Delivers part of the Idea", "Delivers the Idea",
               "Delivers the Idea fully, and more")),
    Criterion("structure", "Clear structure", TEXT,
              "How clear is the structure of the Core text?",
              ("No visible order", "Hard to follow in places", "Followable, with some jumps",
               "Clear: each part leads to the next",
               "Crystal clear: a reader always knows where they are")),
    Criterion("opening", "Strong opening", TEXT,
              "How strong is the opening of the Core text?",
              ("A warm-up that delays the point", "A weak, generic start",
               "A plain start that states the topic",
               "A good start that makes the reader want to go on",
               "Compelling: a promise or a surprise in the first lines")),
    Criterion("voice", "Matches the Voice guide", TEXT,
              "How well does the Core text follow the author's Voice guide?",
              ("Ignores the Voice guide", "Follows little of it", "Follows about half of it",
               "Follows most of it", "Follows it throughout")),
    Criterion("complete", "Complete enough to adapt", TEXT,
              "Is the Core text complete enough to be adapted into posts, videos and articles?",
              ("A fragment", "A draft with large gaps", "Mostly complete, with gaps",
               "Complete", "Complete and rich in material to adapt")),
    Criterion("valuable", "Valuable for the reader", TEXT,
              "How valuable is the Core text for its reader?",
              ("Nothing the reader can use", "A little the reader can use",
               "Some useful points", "Clearly useful", "Something the reader will act on")),
    Criterion("attention", "Holds attention", TEXT,
              "How well does the Core text hold a reader's attention to the end?",
              ("Loses the reader at once", "Loses the reader halfway",
               "Holds an interested reader", "Holds most readers",
               "Hard to stop reading")),
)  # fmt: skip

AI_WRITTEN = Criterion(
    "ai_written", "Reads as AI-written", "piece",
    "Does this text read as if it was written by an AI language model rather than by a "
    "person?",
    kind=PERCENT,
)  # fmt: skip

BUILT_IN = {c.key: c for c in (*FOR_IDEAS, *FOR_TEXTS, AI_WRITTEN)}


def own(db: Session) -> list[Criterion]:
    stored = settings_store.get(db, OWN_KEY) or []
    return [
        Criterion(
            item["key"],
            item["name"],
            item["applies_to"],
            item["sentence"],
            STANDARD_LADDER,
            own=True,
        )  # fmt: skip
        for item in stored
        if isinstance(item, dict)
    ]


def all_for(db: Session, which: str) -> list[Criterion]:
    built_in = FOR_IDEAS if which == IDEA else FOR_TEXTS
    return [*built_in, *(c for c in own(db) if c.applies_to == which)]


def find(db: Session, key: str) -> Criterion | None:
    return BUILT_IN.get(key) or next((c for c in own(db) if c.key == key), None)


def ticked(db: Session, which: str) -> list[str]:
    """The Criteria ticked last time; all of them before the first time."""
    known = [c.key for c in all_for(db, which)]
    stored = settings_store.get(db, ticked_key(which))
    if not isinstance(stored, list):
        return known
    return [key for key in stored if key in known]


def remember(db: Session, which: str, keys: list[str]) -> None:
    settings_store.put(db, ticked_key(which), keys)


def add_own(db: Session, which: str, name: str, sentence: str) -> Criterion:
    name, sentence = " ".join(name.split()), " ".join(sentence.split())
    if not name or not sentence:
        raise RudconError("A Criterion needs a name and one sentence saying what it asks.",
                          code="invalid_input", status=422)  # fmt: skip
    taken = {c.name.lower() for c in all_for(db, which)}
    if name.lower() in taken:
        raise RudconError(f"There is already a Criterion called {name}.", code="duplicate",
                          status=409)  # fmt: skip
    slug = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")[:40] or "own"
    key = f"own_{slug}"
    existing = {c.key for c in own(db)}
    n = 2
    while key in existing or key in BUILT_IN:
        key, n = f"own_{slug}_{n}", n + 1
    stored = settings_store.get(db, OWN_KEY) or []
    stored.append({"key": key, "name": name[:60], "applies_to": which,
                   "sentence": sentence[:300]})  # fmt: skip
    settings_store.put(db, OWN_KEY, stored)
    ticked_now = ticked(db, which)
    remember(db, which, [*ticked_now, key])
    return find(db, key)


def remove_own(db: Session, key: str) -> None:
    stored = settings_store.get(db, OWN_KEY) or []
    settings_store.put(db, OWN_KEY, [item for item in stored if item.get("key") != key])


def data(criterion: Criterion) -> dict:
    return {
        "key": criterion.key,
        "name": criterion.name,
        "applies_to": criterion.applies_to,
        "question": criterion.question,
        "levels": list(criterion.levels),
        "kind": criterion.kind,
        "needs_sources": criterion.needs_sources,
        "own": criterion.own,
    }
