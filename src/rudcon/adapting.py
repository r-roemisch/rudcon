"""Adapting: a Model drafts a Piece from the Core text, the Adaptation rules for the
Format and the Voice guide (docs/SPEC.md, sections 4.4 and 6.6).

`messages` builds what the Model is given: for a first draft, for a redraft following the
Author's note, or for bringing the Core text's changes since the draft into it, with the
Lessons switched on and Examples the Author approved. `draft` asks the Model for Adapting,
asks once more when the answer cannot be used and once to shorten a draft over a platform
limit, and keeps the result as a new version of the draft (rudcon.draft_versions).

The prompt files are read through rudcon.pieces.prompt (`prompt`, below).
"""

from __future__ import annotations

import json
import logging
from string import Template

from sqlalchemy import select

from rudcon import examples as examples_module
from rudcon import feedback, lengths, running, settings_store
from rudcon import lessons as lesson_rules
from rudcon.channels import Channel, Format
from rudcon.db import session_scope
from rudcon.draft_failures import forget_failure
from rudcon.draft_versions import _keep_shown, _new_version
from rudcon.errors import RudconError
from rudcon.fence import Fence
from rudcon.llm import language
from rudcon.llm.openrouter import ModelError
from rudcon.piece_basics import (
    DRAFTING,
    VOICE_KEY,
    _iso,
    _must_be,
    channel_format,
    fields_of,
    piece_or_404,
    render,
    rules_for,
)
from rudcon.tables import DRAFT, CoreText, Idea, Piece, utcnow

log = logging.getLogger("rudcon.pieces")

NO_VOICE = "The author has not written a Voice guide yet. Write plainly and directly."


def prompt(name: str) -> Template:
    """A prompt file, read through rudcon.pieces.prompt and not from here: a version put in
    its place for one Evaluation run (evals/variants.py) is then the one the Model is given,
    and the one the version of the instructions is taken from (rudcon.prompt_versions)."""
    from rudcon import pieces

    return pieces.prompt(name)


def _parts_spec(fmt: Format) -> str:
    lines = []
    for part in fmt.parts:
        if not part.by_model:
            continue
        limit = ""
        if part.limit:
            unit = lengths.UNIT_WORDS[part.unit]
            if part.unit == "x":
                unit += " (a web address counts as 23)"
            limit = f" At most {part.limit:,} {unit}."
        if part.kind == "posts":
            lines.append(
                f'- "{part.key}": a list of strings, one per post, {fmt.min_posts} to '
                f"{fmt.max_posts} posts. {part.what} Each post:{limit}"
            )
        else:
            lines.append(f'- "{part.key}": a string. {part.what}{limit}')
    return "\n".join(lines)


def _model_keys(fmt: Format) -> list[str]:
    return [part.key for part in fmt.parts if part.by_model]


def json_object(text: str) -> dict:
    """The JSON object in a Model's answer, which may come inside a code fence."""
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end < start:
        raise ValueError("there is no JSON object in it")
    try:
        value = json.loads(text[start : end + 1])
    except json.JSONDecodeError as exc:
        raise ValueError(f"its JSON does not parse ({exc.msg})") from exc
    if not isinstance(value, dict):
        raise ValueError("it is not a JSON object")
    return value


def parse_draft(fmt: Format, text: str) -> dict:
    """The parts a Model wrote. Raises ValueError saying what is wrong."""
    answer = json_object(text)
    fields: dict = {}
    for part in fmt.parts:
        if not part.by_model:
            continue
        value = answer.get(part.key)
        if part.kind == "posts":
            if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
                raise ValueError(f'"{part.key}" is not a list of strings')
            fields[part.key] = [v.strip() for v in value if v.strip()]
            if not fields[part.key]:
                raise ValueError(f'"{part.key}" is empty')
        else:
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f'"{part.key}" is missing or empty')
            fields[part.key] = value.strip()
    return fields


def messages(
    channel: Channel,
    fmt: Format,
    *,
    idea_title: str,
    core_text: str,
    voice: str,
    rules: str,
    previous: dict | None = None,
    note: str = "",
    lessons: list[str] | None = None,
    examples: list[str] | None = None,
    made_from: str | None = None,
    answer_keys: str | None = None,
    fence: Fence | None = None,
) -> list[dict]:
    """The messages that draft a Piece. With a note, they redraft `previous` following it;
    with `made_from` (the Core text the draft was made from, or "" when it is not known),
    they bring the Core text's changes since into `previous`. `answer_keys` replaces the
    Format's parts as what to answer with, and `fence` lets a caller add material."""
    # The title may come from a Suggestion, and the Examples and an earlier draft are a
    # Model's words: all of it is material, as is the Core text it adapts.
    fence = fence or Fence()
    # The Voice guide and the Format's rules are the Author's own and are followed; they are
    # marked too, so that nothing in them can end their block.
    system = prompt("adapt_system").substitute(
        format=fmt.name, channel=channel.name,
        voice=fence.own("the Voice guide", voice.strip() or NO_VOICE),
        rules=fence.own("the rules for this Format", rules.strip() or "(none)"),
        parts=answer_keys or _parts_spec(fmt), material_rule=fence.rule, own_rule=fence.own_rule,
    )  # fmt: skip
    if lessons:
        system += "\n\n" + lesson_rules.as_rules(lessons, fence)
    if examples:
        system += (
            "\n\nEarlier Pieces in this Format that the author approved are given below as "
            "examples. Follow their tone and shape where it fits; never copy their content."
        )
    user = prompt("adapt_core").substitute(
        title=fence.wrap("the Idea's title", idea_title),
        core=fence.wrap("the Core text", core_text.strip()),
    )
    if examples:
        user += "\n" + "\n".join(
            fence.wrap(f"example {n}: a Piece the author approved", text)
            for n, text in enumerate(examples, start=1)
        )
    shown = {key: value for key, value in (previous or {}).items() if key in _model_keys(fmt)}
    if made_from is not None:
        before = (
            "\nThe Core text the draft was made from:\n"
            + fence.wrap("the Core text before", made_from.strip())
            if made_from.strip()
            else ""
        )
        user += "\n" + prompt("adapt_update").substitute(
            previous=fence.wrap("your previous draft, with the author's edits",
                                json.dumps(shown, ensure_ascii=False, indent=2)),
            before=before,
        )  # fmt: skip
    elif note:
        user += "\n" + prompt("adapt_redraft").substitute(
            previous=fence.wrap("your previous draft", json.dumps(shown, ensure_ascii=False,
                                                                  indent=2)),
            note=note.strip(),
        )  # fmt: skip
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


async def draft(piece_id: int, note: str = "", *, update: bool = False) -> None:
    """Have the Adapting Model draft a Piece, or redraft it following the Author's note,
    or, with `update`, bring the Core text's changes since the draft into it. One draft at
    a time per Piece: a second request while one runs is refused."""
    with running.job("draft", piece_id, refuse=DRAFTING):
        forget_failure(piece_id)
        await _draft(piece_id, note, update)


async def _draft(piece_id: int, note: str, update: bool = False) -> None:
    with session_scope() as db:
        piece = piece_or_404(db, piece_id)
        _must_be(piece, DRAFT, "redrafted" if piece.drafted_at else "drafted")
        channel, fmt = channel_format(piece)
        core = db.scalar(select(CoreText).where(CoreText.idea_id == piece.idea_id))
        idea = db.get(Idea, piece.idea_id)
        if core is None or idea is None or not core.text.strip():
            raise RudconError("The Core text is empty, so there is nothing to adapt.", status=409)
        # Only a draft can take in the Core text's changes; without one, it is drafted.
        update = update and bool(piece.drafted_at)
        asked = messages(
            channel, fmt, idea_title=idea.title, core_text=core.text,
            voice=settings_store.get(db, VOICE_KEY) or "", rules=rules_for(db, fmt),
            previous=fields_of(piece), note="" if update else note,
            lessons=lesson_rules.active(db, channel.key),
            examples=examples_module.choose(db, piece, core.text),
            made_from=piece.made_from_text if update else None,
        )  # fmt: skip
        core_text, core_revision = core.text, core.revision
        if update:
            note = ""  # not the Author's note on the draft: no Feedback

    purpose = f"{'update' if update else 'redraft' if note else 'draft'} {fmt.key}"
    keys = ", ".join(f'"{k}"' for k in _model_keys(fmt))
    answer = await language.complete("adapt", asked, purpose=purpose, json_mode=True)
    repaired = False
    try:
        fields = parse_draft(fmt, answer.text)
    except ValueError as problem:
        repaired = True
        # One repair attempt (docs/SPEC.md, section 9, rule 5).
        log.info("draft of piece %d unusable (%s); asking once more", piece_id, problem)
        repair = prompt("adapt_repair").substitute(problem=str(problem), keys=keys)
        again = asked + [
            {"role": "assistant", "content": answer.text},
            {"role": "user", "content": repair},
        ]
        answer = await language.complete("adapt", again, purpose=f"{purpose} (repair)",
                                         json_mode=True)  # fmt: skip
        try:
            fields = parse_draft(fmt, answer.text)
        except ValueError as still:
            raise ModelError(
                f"The Model for Adapting answered twice with something that is not a usable "
                f"draft ({still}). Try again, or choose another Model for Adapting on the "
                "Models page.",
                code="bad_draft",
                retry=True,
                action=("Open Models", "/models"),
            ) from still

    # Models often overshoot a limit by a few characters. One request to shorten it, unless
    # the one repair attempt was already used; a draft still over is kept for the Author.
    too_long = [] if repaired else lengths.over_limits(fmt, fields)
    if too_long:
        log.info("draft of piece %d over a limit; asking once to shorten it", piece_id)
        shorten = prompt("adapt_shorten").substitute(problem=" ".join(too_long), keys=keys)
        again = asked + [
            {"role": "assistant", "content": answer.text},
            {"role": "user", "content": shorten},
        ]
        try:
            shorter = await language.complete("adapt", again, purpose=f"{purpose} (shorten)",
                                              json_mode=True)  # fmt: skip
            fields, answer = parse_draft(fmt, shorter.text), shorter
        except (ValueError, RudconError) as failed:
            log.info("shortening the draft of piece %d failed (%s); keeping it", piece_id, failed)

    with session_scope() as db:
        piece = db.get(Piece, piece_id)
        if piece is None or piece.status != DRAFT:
            raise RudconError(
                "The Piece was withdrawn or approved while it was being drafted.", status=409
            )
        existing = fields_of(piece)
        redraft = bool(piece.drafted_at)
        if redraft:
            # A redraft replaces the draft, the Author's edits included: that version is
            # kept as it stands, among all the others.
            _keep_shown(db, piece, existing)
        for part in fmt.parts:
            if not part.by_model:
                if part.key == "body":
                    fields["body"] = core_text  # a Blog post's text is the Core text
                elif part.key in existing:
                    fields[part.key] = existing[part.key]
        now = utcnow()
        piece.fields = json.dumps(fields, ensure_ascii=False)
        piece.text = render(fmt, fields)
        if not piece.first_draft:
            piece.first_draft = piece.fields
        if note:
            # Feedback on the draft being replaced, by the Model that wrote it, if one did.
            if piece.drafted_by:
                feedback.redraft_noted(db, piece, note.strip())
            notes = json.loads(piece.redraft_notes or "[]")
            notes.append({"note": note.strip(), "at": _iso(now)})
            piece.redraft_notes = json.dumps(notes, ensure_ascii=False)
        piece.made_from_revision = core_revision
        piece.made_from_text = core_text
        piece.drafted_by = answer.model
        piece.drafted_at = now
        piece.revision += 1
        piece.updated_at = now
        made_by = "update" if update else "redraft" if redraft else "model"
        _new_version(db, piece, fields, made_by, note.strip())
