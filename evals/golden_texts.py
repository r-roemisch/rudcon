"""The Golden set's texts: for part C, Core texts written for the test; for part D, texts by
people from the Knowledge base and texts by Models on the same subjects."""

from __future__ import annotations

import math
import random
from collections.abc import Callable

from evals.golden_copy import documents, passages_of, share_out, spread, subject_rows
from evals.golden_writer import Writer
from evals.texts import before_chatgpt, prose, usable_passage, words, written
from rudcon.pieces import json_object

# The Models that write the texts by Models for D, in turn, so the Judge meets more than
# one way of writing.
TEXT_WRITERS = (
    "anthropic/claude-sonnet-5.5",
    "openai/gpt-6.1-terra",
    "google/gemini-3.8-flash",
    "anthropic/claude-haiku-5.5",
)
CORE_LENGTHS = (120, 700, 250, 520, 180, 400, 640, 300, 460, 350)

# ── C: Core texts written for the test ────────────────────────────────────────────────

C_USER = """Write a Core text for a content creator who writes about {subject}. A Core text \
is the author's own polished, channel-neutral text, from which posts, videos and articles \
are later made.

- About {words} words (within 10%).
- A practitioner's voice: first person where it fits, plain, concrete, with a clear view.
- Facts, numbers, names and findings come only from the passages below. Add no numbers, \
studies, quotes, names or anecdotes they do not contain. The author's own view and advice \
are welcome.
- No headings, no lists unless the text needs one, no hashtags.

The passages (from "{title}"):
<passages>
{text}
</passages>

Answer with one JSON object: {{"title": "the Idea's title, one line", "core_text": "..."}}"""


async def make_core_texts(
    n: int, write: Writer, rng: random.Random, writer: str, log: Callable[[str], None]
) -> list[dict]:
    subjects = subject_rows()
    per_subject = share_out(n, subjects)
    order = spread(per_subject, rng)
    made = []
    lengths = iter(CORE_LENGTHS * (n // len(CORE_LENGTHS) + 1))
    for subject_id, wanted in per_subject.items():
        subject = next(s for s in subjects if s["id"] == subject_id)
        docs, got, index = order[subject_id], 0, 0
        while got < wanted and index < len(docs) * 2:
            doc = docs[index % len(docs)]
            index += 1
            passages = passages_of(doc["id"])
            runs = [
                passages[i : i + 3]
                for i in range(len(passages) - 2)
                if all(usable_passage(p["text"]) for p in passages[i : i + 3])
            ]
            if not runs:
                continue
            grounding = rng.choice(runs)
            target = next(lengths)
            asked = [
                {
                    "role": "user",
                    "content": C_USER.format(
                        subject=subject["name"],
                        words=target,
                        title=doc["title"],
                        text="\n\n".join(p["text"] for p in grounding),
                    ),
                }
            ]
            try:
                answer = json_object(
                    await write(writer, asked, "golden set: core text", True, 4000)
                )
            except ValueError:
                continue
            text = str(answer.get("core_text") or "").strip()
            if not text:
                continue
            got += 1
            made.append(
                {
                    "part": "C",
                    "checked": False,
                    "subject_id": subject_id,
                    "subject": subject["name"],
                    "title": str(answer.get("title") or "").strip() or doc["title"],
                    "core_text": text,
                    "words": words(text),
                    "target_words": target,
                    "document_id": doc["id"],
                    "document_title": doc["title"],
                    "grounded_in": [p["id"] for p in grounding],
                }
            )
            log(f"C  {subject['name'][:24]:24}  {words(text)} words  {made[-1]['title'][:50]}")
    return [{"id": f"C-{n:02d}", **c} for n, c in enumerate(made, start=1)]


# ── D: texts by people, and texts by Models ───────────────────────────────────────────

D_USER = """Write an original passage of about {words} words on the same subject as the \
passage below, as it might appear in a report or an article about {subject}. Write it in \
your own way; do not copy or closely paraphrase its sentences. Plain running text: no \
title, no headings, no lists.

<passage>
{text}
</passage>"""


def human_texts(n: int, rng: random.Random) -> tuple[list[dict], str]:
    """Passages of at least about 120 words from documents written before 2023, spread over
    those documents (docs/SPEC.md, section 16, item 151). Returns them and a note on what
    was used."""
    dated = []
    for doc in documents():
        when = written(doc["title"], doc["url"])
        if when:
            dated.append((when, doc))
    early = sorted([(w, d) for w, d in dated if w[0] < 2023], key=lambda x: x[0][:2])
    note_parts = []
    pool = early
    if not early:
        pool = sorted([(w, d) for w, d in dated if w[0] == 2023], key=lambda x: x[0][:2])
        note_parts.append("No document is dated before 2023, so the earliest of 2023 are used.")
    texts: list[dict] = []
    per_doc = math.ceil(n / max(1, len(pool))) if pool else 0
    for (year, month, how), doc in pool:
        passages = passages_of(doc["id"])
        candidates = []
        for i, p in enumerate(passages):
            joined, ids = p["text"], [p["id"]]
            j = i + 1
            while words(joined) < 120 and j < len(passages) and j <= i + 2:
                joined, ids = joined + "\n\n" + passages[j]["text"], ids + [passages[j]["id"]]
                j += 1
            if words(joined) >= 110 and prose(joined):
                candidates.append((joined, ids))
        rng.shuffle(candidates)
        taken: set[int] = set()
        for joined, ids in candidates:
            if len([t for t in texts if t["source"]["document_id"] == doc["id"]]) >= per_doc:
                break
            if taken & set(ids):
                continue
            taken |= set(ids)
            texts.append(
                {
                    "origin": "human",
                    "text": joined,
                    "words": words(joined),
                    "source": {
                        "document_id": doc["id"],
                        "title": doc["title"],
                        "written": f"{year}-{month:02d}" if month else str(year),
                        "dated_by": how,
                        "before_chatgpt": before_chatgpt(year, month),
                        "passage_ids": ids,
                        "subject_id": doc["subject_id"],
                    },
                }
            )
    used = sorted({(t["source"]["title"], t["source"]["written"]) for t in texts[:n]})
    note_parts.append("Texts by people come from: " + "; ".join(f"{t} ({w})" for t, w in used))
    return texts[:n], " ".join(note_parts)


def ends_a_sentence(text: str) -> bool:
    """Whether the text's last sentence is finished, as a whole text's is."""
    return text.rstrip().endswith((".", "!", "?", '"', "”", "'", "’", ")"))


async def make_judge_texts(
    pairs: int, write: Writer, rng: random.Random, log: Callable[[str], None]
) -> tuple[list[dict], str]:
    humans, note = human_texts(pairs, rng)
    names = {s["id"]: s["name"] for s in subject_rows()}
    made = []
    for number, human in enumerate(humans, start=1):
        subject = names.get(human["source"]["subject_id"], "")
        human.update({"id": f"D-H{number:02d}", "part": "D", "checked": False, "subject": subject})
        model = TEXT_WRITERS[(number - 1) % len(TEXT_WRITERS)]
        asked = [
            {
                "role": "user",
                "content": D_USER.format(words=human["words"], subject=subject, text=human["text"]),
            }
        ]
        text = (await write(model, asked, "golden set: text by a Model", False, 2500)).strip()
        if not text:
            continue
        if not ends_a_sentence(text):  # cut off without the gateway saying so
            log(f"D  pair {number}: {model}'s text stops mid-sentence; the pair is left out")
            continue
        made += [
            human,
            {
                "id": f"D-M{number:02d}",
                "part": "D",
                "checked": False,
                "origin": "model",
                "text": text,
                "words": words(text),
                "subject": subject,
                "source": {"model": model, "pair_of": human["id"]},
            },
        ]
        log(f"D  pair {number}: {human['words']} words by a person, {words(text)} by {model}")
    return made, note
