"""One part of a draft rewritten, in three versions to choose from (docs/SPEC.md, sections
4.4 and 4.9): a whole part, one post of a thread, or only the words the Author selected.

The Model for Adapting gets the same instructions as for a draft (rudcon.adapting), the
draft as it stands, and which part or words to write anew. Nothing is stored: the version
the Author chooses is saved like any edit.
"""

from __future__ import annotations

import json

from sqlalchemy import select

from rudcon import lengths, running, settings_store
from rudcon import lessons as lesson_rules
from rudcon.adapting import _model_keys, json_object, messages, prompt
from rudcon.channels import Format, Part
from rudcon.db import session_scope
from rudcon.errors import RudconError
from rudcon.fence import Fence
from rudcon.llm import language
from rudcon.llm.openrouter import ModelError
from rudcon.piece_basics import (
    DRAFTING,
    VOICE_KEY,
    _must_be,
    channel_format,
    fields_of,
    piece_or_404,
    rules_for,
)
from rudcon.tables import DRAFT, CoreText, Idea

OPTIONS = 3
REWRITABLE = ("line", "text", "posts")


def _rewritable(fmt: Format, part_key: str, post: int | None, fields: dict) -> tuple[Part, str]:
    """The part to rewrite and how the Model is told which it is. Raises RudconError."""
    part = next((p for p in fmt.parts if p.key == part_key), None)
    if part is None or not part.by_model or part.kind not in REWRITABLE:
        raise RudconError(f"A {fmt.name} has no part {part_key!r} that a Model can rewrite.",
                          code="invalid_input", status=422)  # fmt: skip
    if part.kind != "posts":
        return part, f"the {part.name.lower()} ({part.what})"
    posts = fields.get(part.key) if isinstance(fields.get(part.key), list) else []
    if post is None or not 0 <= post < len(posts):
        raise RudconError(f"This {fmt.name} has no post {'' if post is None else post + 1}.",
                          code="invalid_input", status=422)  # fmt: skip
    return part, f"post {post + 1} of the thread"


def _current(part: Part, post: int | None, fields: dict) -> str:
    value = fields.get(part.key)
    if part.kind == "posts":
        return value[post] if isinstance(value, list) and post is not None else ""
    return value if isinstance(value, str) else ""


def parse_options(text: str, current: str) -> list[str]:
    """Up to three new versions from a Model's answer. Raises ValueError saying what is
    wrong."""
    answer = json_object(text)
    given = answer.get("options")
    if not isinstance(given, list) or not all(isinstance(v, str) for v in given):
        raise ValueError('"options" is not a list of strings')
    found: list[str] = []
    for value in (v.strip() for v in given):
        if value and value != current.strip() and value not in found:
            found.append(value)
    if not found:
        raise ValueError('"options" has no new version in it')
    return found[:OPTIONS]


async def part_options(piece_id: int, part_key: str, post: int | None = None) -> list[str]:
    """Three versions of one part of a draft, or of one post of a thread, for the Author to
    choose from. Nothing is stored: the chosen one is saved like any edit."""

    def ask(part: Part, which: str, current: str, fence: Fence, draft: str) -> tuple[str, str]:
        limit = (
            f" Each at most {part.limit:,} {lengths.UNIT_WORDS[part.unit]}." if part.limit else ""
        )
        keys = f'- "options": a list of {OPTIONS} strings, each a new version of {which}.{limit}'
        return keys, prompt("adapt_part").substitute(
            draft=draft, which=which, current=fence.wrap(f"the current {which}", current)
        )

    return await _options(piece_id, part_key, post, ask, current_of=lambda text: text)


# What the Author can ask of selected words, besides a note of their own.
SELECTION_HOW = {
    "shorter": "Make them shorter: say the same in fewer words.",
    "sharper": "Make them sharper: more direct and pointed, without filler.",
    "concrete": "Make them more concrete: a specific example, number or detail from the Core "
    "text in place of a general claim.",
}
MAX_SELECTION_NOTE = 1000


def selection_how(how: str, note: str) -> str:
    """What the Model is asked to do with the selected words. Raises RudconError."""
    if how in SELECTION_HOW:
        return SELECTION_HOW[how]
    if how == "note" and note.strip():
        return "Change them as the author asks: " + note.strip()[:MAX_SELECTION_NOTE]
    raise RudconError("Choose Shorter, Sharper, More concrete, or write what to change.",
                      code="invalid_input", status=422)  # fmt: skip


async def selection_options(
    piece_id: int, part_key: str, post: int | None, start: int, end: int, how: str, note: str = ""
) -> list[str]:
    """Three new versions of words the Author selected in one part, for those words only, to
    choose from (docs/SPEC.md, section 4.9). Nothing is stored: the chosen one takes the
    selected words' place and is saved like any edit."""
    instruction = selection_how(how, note)

    def selected_in(current: str) -> str:
        if not 0 <= start < end <= len(current) or not current[start:end].strip():
            raise RudconError("Select some words in the part first; the selection is no longer "
                              "there.", code="invalid_input", status=422)  # fmt: skip
        return current[start:end]

    def ask(part: Part, which: str, current: str, fence: Fence, draft: str) -> tuple[str, str]:
        selected = selected_in(current)
        limit = ""
        if part.limit:
            limit = (f" With a version in place, {which} must stay within {part.limit:,} "
                     f"{lengths.UNIT_WORDS[part.unit]}.")  # fmt: skip
        keys = (f'- "options": a list of {OPTIONS} strings, each a new version of the selected '
                f"words only, not of {which}.{limit}")  # fmt: skip
        marked = current[:start] + "[[" + selected + "]]" + current[end:]
        return keys, prompt("adapt_selection").substitute(
            draft=draft,
            which=which,
            marked=fence.wrap(f"{which}, with the selection marked", marked),
            selected=fence.wrap("the selected words", selected),
            how=instruction,
        )

    return await _options(piece_id, part_key, post, ask, current_of=selected_in)


async def _options(piece_id: int, part_key: str, post: int | None, ask, current_of) -> list[str]:
    """New versions to choose from, for a part or for words in it: `ask` gives what to
    answer with and what to write; `current_of` the words the versions replace."""
    with running.job("part options", piece_id, refuse="A part of this Piece is being "
                     "rewritten already. Its versions appear when they are ready."):  # fmt: skip
        if running.is_running("draft", piece_id):
            raise RudconError(DRAFTING, code="busy", status=409)
        with session_scope() as db:
            piece = piece_or_404(db, piece_id)
            _must_be(piece, DRAFT, "rewritten")
            if not piece.drafted_at:
                raise RudconError("Draft the Piece first; then its parts can be rewritten.",
                                  code="not_drafted", status=409)  # fmt: skip
            channel, fmt = channel_format(piece)
            fields = fields_of(piece)
            part, which = _rewritable(fmt, part_key, post, fields)
            whole = _current(part, post, fields)
            current = current_of(whole)
            core = db.scalar(select(CoreText).where(CoreText.idea_id == piece.idea_id))
            idea = db.get(Idea, piece.idea_id)
            fence = Fence()
            shown = {k: v for k, v in fields.items() if k in _model_keys(fmt)}
            draft = fence.wrap("the draft", json.dumps(shown, ensure_ascii=False, indent=2))
            keys, request = ask(part, which, whole, fence, draft)
            asked = messages(
                channel, fmt, idea_title=idea.title if idea else "",
                core_text=core.text if core else "",
                voice=settings_store.get(db, VOICE_KEY) or "", rules=rules_for(db, fmt),
                lessons=lesson_rules.active(db, channel.key), answer_keys=keys, fence=fence,
            )  # fmt: skip
            asked[1]["content"] += "\n" + request

        purpose = f"rewrite {fmt.key} {part.key}"
        answer = await language.complete("adapt", asked, purpose=purpose, json_mode=True)
        try:
            return parse_options(answer.text, current)
        except ValueError as problem:
            repair = prompt("adapt_repair").substitute(problem=str(problem), keys='"options"')
            again = asked + [
                {"role": "assistant", "content": answer.text},
                {"role": "user", "content": repair},
            ]
            answer = await language.complete("adapt", again, purpose=f"{purpose} (repair)",
                                             json_mode=True)  # fmt: skip
            try:
                return parse_options(answer.text, current)
            except ValueError as still:
                raise ModelError(
                    f"The Model for Adapting answered twice with no usable versions ({still}). "
                    "Try again, or choose another Model for Adapting on the Models page.",
                    code="bad_options",
                    retry=True,
                    action=("Open Models", "/models"),
                ) from still
