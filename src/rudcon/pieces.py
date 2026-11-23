"""Pieces: drafting, editing, approving and handing them off (docs/SPEC.md, sections 4.4
and 6.6).

A Model drafts a Piece from three things: the Core text, the Channel's Adaptation rules for
the Format, and the Voice guide. The Author edits it, asks for a redraft with a note (typed,
or one of the Format's quick notes), has one part rewritten in three versions to choose
from, or brings in the Core text's changes since the draft; then approves it. A Piece over
a platform limit cannot be approved. Hand-off is by hand:
the Author posts it, then records where. A Blog post is also written as a Markdown file
into the folder chosen in Settings.
"""

from __future__ import annotations

import json
import logging
import re
import threading
import unicodedata
from datetime import date
from pathlib import Path
from string import Template
from urllib.parse import urlsplit

from sqlalchemy import select
from sqlalchemy.orm import Session

from rudcon import examples as examples_module
from rudcon import feedback, lengths, prompt_versions, running, settings_store
from rudcon import lessons as lesson_rules
from rudcon.channels import Channel, Format, Part, find_format
from rudcon.config import get_settings
from rudcon.db import session_scope
from rudcon.errors import RudconError
from rudcon.fence import Fence
from rudcon.knowledge.service import NotFound
from rudcon.llm import catalogue, language
from rudcon.llm.openrouter import ModelError
from rudcon.stats import store as stats_store
from rudcon.tables import (
    APPROVED,
    DRAFT,
    PUBLISHED,
    CoreText,
    Idea,
    Piece,
    PieceVersion,
    Subject,
    Verdict,
    utcnow,
)  # fmt: skip

log = logging.getLogger("rudcon.pieces")

PROMPTS = Path(__file__).parent / "prompts"
VOICE_KEY = "voice_guide"
FOLDER_KEY = "blog_folder"
# The name the Preview shows a Piece under; "You" until the Author sets one.
PREVIEW_NAME_KEY = "preview_name"
NO_VOICE = "The author has not written a Voice guide yet. Write plainly and directly."


def prompt(name: str) -> Template:
    return Template((PROMPTS / f"{name}.txt").read_text(encoding="utf-8"))


def rules_key(format_key: str) -> str:
    return f"rules:{format_key}"


def rules_for(db: Session, fmt: Format) -> str:
    return settings_store.get(db, rules_key(fmt.key)) or fmt.rules


def channel_format(piece: Piece) -> tuple[Channel, Format]:
    found = find_format(piece.channel, piece.format)
    if found is None:
        raise RudconError(f"Rudcon has no Format {piece.format} on {piece.channel}.", status=500)
    return found


def piece_or_404(db: Session, piece_id: int) -> Piece:
    piece = db.get(Piece, piece_id)
    if piece is None:
        raise NotFound("That Piece does not exist. It may have been withdrawn.")
    return piece


def fields_of(piece: Piece) -> dict:
    try:
        value = json.loads(piece.fields or "{}")
    except json.JSONDecodeError:
        return {}
    return value if isinstance(value, dict) else {}


def render(fmt: Format, fields: dict) -> str:
    """The Piece as plain text: one part alone, or several, each under its name."""
    shown = []
    for part in fmt.parts:
        value = fields.get(part.key)
        if part.kind == "posts" and isinstance(value, list):
            text = "\n\n".join(p for p in value if isinstance(p, str) and p.strip())
        elif isinstance(value, str):
            text = value.strip()
        else:
            text = ""
        if text:
            shown.append((part.name, text))
    if len(fmt.parts) == 1:
        return shown[0][1] if shown else ""
    return "\n\n".join(f"{name}:\n{text}" for name, text in shown)


def view(db: Session, piece: Piece) -> dict:
    channel, fmt = channel_format(piece)
    core = db.scalar(select(CoreText).where(CoreText.idea_id == piece.idea_id))
    idea = db.get(Idea, piece.idea_id)
    fields = fields_of(piece)
    drafted = bool(piece.drafted_at)
    return {
        "id": piece.id,
        "idea_id": piece.idea_id,
        "idea_title": idea.title if idea else "",
        "channel": channel.key,
        "channel_name": channel.name,
        "format": fmt.key,
        "format_name": fmt.name,
        "status": piece.status,
        "drafted": drafted,
        # A Model is drafting or redrafting it right now, asked from this or another screen,
        # or it waits for its turn after a Send.
        "drafting": running.is_running("draft", piece.id),
        # Why its draft, made on the server after a Send, failed.
        "draft_error": None if drafted else draft_failure(piece.id),
        # Its new draft is being read for whether it sounds AI-written.
        "ai_reading": running.is_running("ai reading", piece.id),
        "fields": fields,
        "problems": lengths.problems(fmt, fields) if drafted else [],
        "revision": piece.revision,
        "older_than_core_text": core is not None
        and drafted
        and piece.made_from_revision < core.revision,
        "drafted_by": piece.drafted_by,
        "drafted_by_name": _model_name(piece.drafted_by),
        "redraft_notes": json.loads(piece.redraft_notes or "[]"),
        # Every version of the draft, and which one it shows (docs/SPEC.md, section 4.9).
        "versions": versions_view(db, piece),
        "planned_for": piece.planned_for.isoformat() if piece.planned_for else None,
        "url": piece.url,
        "exported_to": piece.exported_to,
        "ai_written": _ai_written(db, piece, fields),
        "thumb": feedback.thumb(db, "piece", piece.id),
        "numbers": (
            stats_store.latest_numbers(db, [piece.id]).get(piece.id)
            if piece.status == PUBLISHED
            else None
        ),
        "created_at": _iso(piece.created_at),
        "drafted_at": _iso(piece.drafted_at),
        "approved_at": _iso(piece.approved_at),
        "published_at": _iso(piece.published_at),
    }


def _model_name(model_id: str | None) -> str:
    if not model_id:
        return ""
    try:
        spec = catalogue.load().models.get(model_id)
    except RudconError:
        spec = None
    return spec.name if spec else model_id


def _ai_written(db: Session, piece: Piece, fields: dict) -> dict | None:
    """The latest reading of whether the Piece reads as AI-written (rudcon.judge)."""
    verdict = db.scalars(
        select(Verdict)
        .where(Verdict.target == "piece", Verdict.target_id == piece.id)
        .order_by(Verdict.id.desc())
        .limit(1)
    ).first()
    if verdict is None:
        return None
    results = json.loads(verdict.results or "[]")
    if not results:
        return None
    _channel, fmt = channel_format(piece)
    current = render(fmt, {part.key: fields.get(part.key) for part in fmt.parts if part.by_model})
    return {
        **results[0],
        "verdict_id": verdict.id,
        "model": verdict.model,
        # The Author changed the text since it was judged.
        "outdated": current.strip() != verdict.judged.strip(),
    }


def _iso(moment) -> str | None:
    return moment.isoformat(timespec="seconds") + "Z" if moment else None


_AS_WORDS = {DRAFT: "A draft", APPROVED: "An approved", PUBLISHED: "A published"}


def _must_be(piece: Piece, status: str, doing: str) -> None:
    if piece.status != status:
        hint = " Move it back to draft first." if piece.status == APPROVED else ""
        raise RudconError(
            f"{_AS_WORDS.get(piece.status, 'This')} Piece cannot be {doing}.{hint}",
            code="wrong_status",
            status=409,
        )


# ── Drafting ──────────────────────────────────────────────────────────────────────────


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


DRAFTING = "A Model is drafting this Piece already. Its draft appears here when it is ready."

# Why a Piece's last draft, made on the server while the Author went on (rudcon.drafting),
# failed. Kept in memory, as running work is: a restart ends the work, and the Piece then
# waits for its first draft. By database and Piece, since Demo mode's Pieces have numbers
# of their own.
_failures_lock = threading.Lock()
_failures: dict[tuple[str, int], str] = {}


def _failure_key(piece_id: int) -> tuple[str, int]:
    return (str(get_settings().db_path), piece_id)


def draft_failure(piece_id: int) -> str | None:
    with _failures_lock:
        return _failures.get(_failure_key(piece_id))


def draft_failed(piece_id: int, message: str) -> None:
    with _failures_lock:
        _failures[_failure_key(piece_id)] = message


def forget_failure(piece_id: int) -> None:
    with _failures_lock:
        _failures.pop(_failure_key(piece_id), None)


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


# ── One part rewritten, in three versions to choose from ──────────────────────────────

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


# ── Editing and approving ─────────────────────────────────────────────────────────────


def _clean(part: Part, value) -> object:
    if part.kind == "posts":
        if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
            raise RudconError(f"{part.name} must be a list of texts.", code="invalid_input",
                              status=422)  # fmt: skip
        return [v for v in value][:100]
    if part.kind == "datetime":
        if value in (None, ""):
            return ""
        if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}", value):
            raise RudconError(f"{part.name} must be a date and time.", code="invalid_input",
                              status=422)  # fmt: skip
        return value
    if not isinstance(value, str):
        raise RudconError(f"{part.name} must be text.", code="invalid_input", status=422)
    return value


def save(db: Session, piece: Piece, fields: dict, base_revision: int) -> None:
    """Save the Author's edits, written on `base_revision`."""
    _must_be(piece, DRAFT, "edited")
    if base_revision != piece.revision:
        raise RudconError(
            "This Piece was changed in another window, or redrafted, since this page loaded "
            "it. Keep the version on this page, or load the latest instead.",
            code="conflict",
            status=409,
        )
    _channel, fmt = channel_format(piece)
    cleaned = dict(fields_of(piece))
    for part in fmt.parts:
        if part.key in fields:
            cleaned[part.key] = _clean(part, fields[part.key])
    serialised = json.dumps(cleaned, ensure_ascii=False)
    if serialised != piece.fields:
        piece.fields = serialised
        piece.text = render(fmt, cleaned)
        piece.revision += 1
        piece.updated_at = utcnow()
        _keep_shown(db, piece, cleaned)


def write_myself(db: Session, piece: Piece) -> None:
    """The Author writes the Piece instead of a Model: with no key, at the cap, or by
    choice. It starts empty, except a Blog post's text, which is its Core text."""
    _must_be(piece, DRAFT, "started by hand")
    if piece.drafted_at:
        raise RudconError("This Piece has a draft already; edit it there.", code="drafted",
                          status=409)  # fmt: skip
    if running.is_running("draft", piece.id):
        raise RudconError(DRAFTING, code="busy", status=409)
    forget_failure(piece.id)
    _channel, fmt = channel_format(piece)
    core = db.scalar(select(CoreText).where(CoreText.idea_id == piece.idea_id))
    fields: dict = {}
    for part in fmt.parts:
        if part.key == "body" and not part.by_model:
            fields["body"] = core.text if core else ""
        else:
            fields[part.key] = [""] if part.kind == "posts" else ""
    now = utcnow()
    piece.fields = json.dumps(fields, ensure_ascii=False)
    piece.text = render(fmt, fields)
    piece.made_from_revision = core.revision if core else 0
    piece.made_from_text = core.text if core else ""
    piece.drafted_by = ""  # no Model: the Author's own
    piece.drafted_at = now
    piece.revision += 1
    piece.updated_at = now
    _new_version(db, piece, fields, "author")


# ── Versions ──────────────────────────────────────────────────────────────────────────


def _versions(db: Session, piece: Piece) -> list[PieceVersion]:
    return list(
        db.scalars(
            select(PieceVersion)
            .where(PieceVersion.piece_id == piece.id)
            .order_by(PieceVersion.number)
        )
    )


def _new_version(
    db: Session, piece: Piece, fields: dict, made_by: str, note: str = "", *,
    just_drafted: bool = True,
) -> None:  # fmt: skip
    """A new version, after all the others; the Piece shows it. A version a Model just
    wrote records the instructions it was given; `just_drafted` is False for a draft from
    before versions were kept, whose instructions are not known."""
    numbers = [v.number for v in _versions(db, piece)]
    number = max(numbers, default=0) + 1
    by_model = made_by != "author"
    db.add(PieceVersion(piece_id=piece.id, number=number, made_by=made_by, note=note,
                        fields=json.dumps(fields, ensure_ascii=False),
                        model=(piece.drafted_by or "") if by_model else "",
                        prompts=prompt_versions.of("adapt") if by_model and just_drafted
                        else ""))  # fmt: skip
    piece.version = number
    db.flush()


def _keep_shown(db: Session, piece: Piece, fields: dict) -> None:
    """The version shown takes the Author's edits, so it comes back as they left it. A
    Piece drafted before versions were kept gets its first one here."""
    shown = next((v for v in _versions(db, piece) if v.number == piece.version), None)
    if shown is not None:
        shown.fields = json.dumps(fields, ensure_ascii=False)
    elif piece.drafted_at:
        _new_version(db, piece, fields, "model" if piece.drafted_by else "author",
                     just_drafted=False)  # fmt: skip


def versions_view(db: Session, piece: Piece) -> dict:
    return {
        "shown": piece.version,
        "list": [
            {
                "number": v.number,
                "made_by": v.made_by,
                "note": v.note,
                "at": _iso(v.created_at),
                "model": v.model,
                "prompts": v.prompts,
            }
            for v in _versions(db, piece)
        ],
    }


def show_version(db: Session, piece: Piece, number: int) -> None:
    """Bring back one version of the draft: it becomes the text, and every other version,
    the newer ones too, stays kept."""
    _must_be(piece, DRAFT, "changed")
    if running.is_running("draft", piece.id):
        raise RudconError(DRAFTING, code="busy", status=409)
    _keep_shown(db, piece, fields_of(piece))
    wanted = next((v for v in _versions(db, piece) if v.number == number), None)
    if wanted is None:
        raise NotFound(f"This Piece has no version {number}.")
    if number == piece.version:
        return
    _channel, fmt = channel_format(piece)
    fields = json.loads(wanted.fields)
    piece.fields = wanted.fields
    piece.text = render(fmt, fields)
    piece.version = number
    piece.revision += 1
    piece.updated_at = utcnow()


def approve(piece: Piece) -> None:
    _must_be(piece, DRAFT, "approved")
    if not piece.drafted_at:
        raise RudconError("Draft the Piece before approving it.", code="not_drafted", status=409)
    _channel, fmt = channel_format(piece)
    found = lengths.problems(fmt, fields_of(piece))
    if found:
        raise RudconError(
            "It cannot be approved yet. " + " ".join(found), code="too_long", status=409
        )
    piece.status = APPROVED
    piece.approved_at = utcnow()
    piece.updated_at = utcnow()


def back_to_draft(piece: Piece) -> None:
    _must_be(piece, APPROVED, "moved back to draft")
    piece.status = DRAFT
    piece.approved_at = None
    piece.updated_at = utcnow()


# ── Next Piece ────────────────────────────────────────────────────────────────────────


def _in_line(piece: Piece) -> tuple:
    """Where a Piece stands in the waiting line: those with a planned day first, the
    earliest first, then in the order they were sent."""
    return (piece.planned_for is None, piece.planned_for or date.min, piece.id)


def waiting(db: Session) -> list[Piece]:
    """The Pieces waiting for the Author across all Channels, in the order Next Piece goes
    through them: drafts (drafted or not) and approved Pieces waiting for Hand-off."""
    found = db.scalars(select(Piece).where(Piece.status.in_((DRAFT, APPROVED)))).all()
    return sorted(found, key=_in_line)


def _brief(db: Session, piece: Piece | None) -> dict | None:
    if piece is None:
        return None
    _channel, fmt = channel_format(piece)
    idea = db.get(Idea, piece.idea_id)
    return {
        "id": piece.id,
        "channel": piece.channel,
        "format_name": fmt.name,
        "idea_title": idea.title if idea else "",
        "status": piece.status,
    }


def queue(db: Session, piece: Piece) -> dict:
    """Where a Piece is in the waiting line, and the Pieces before and after it. The line
    goes round: after the last comes the first. A Piece no longer waiting, such as one just
    published, has no place in it, and its next is the first that came after it."""
    line = waiting(db)
    ids = [p.id for p in line]
    position = ids.index(piece.id) + 1 if piece.id in ids else None
    others = [p for p in line if p.id != piece.id]
    later = [p for p in others if _in_line(p) > _in_line(piece)]
    earlier = [p for p in others if _in_line(p) < _in_line(piece)]
    after = (later or others or [None])[0]
    before = (earlier or others or [None])[-1]
    return {
        "position": position,
        "total": len(line),
        "previous": _brief(db, before),
        "next": _brief(db, after),
    }


def pieces_left(db: Session, idea_id: int) -> int:
    """How many of an Idea's Pieces are not published yet."""
    return len(
        db.scalars(
            select(Piece.id).where(Piece.idea_id == idea_id, Piece.status.in_((DRAFT, APPROVED)))
        ).all()
    )


# ── Hand-off ──────────────────────────────────────────────────────────────────────────


def published_address(channel: Channel, fmt: Format, url: str) -> str:
    """The address a Piece was published at, checked against its Channel."""
    url = url.strip()
    parts = urlsplit(url)
    host = (parts.hostname or "").lower()
    if parts.scheme not in ("http", "https") or not host:
        raise RudconError("Paste the full web address, starting with https://.",
                          code="invalid_input", status=422)  # fmt: skip
    if channel.hosts and not any(host == h or host.endswith("." + h) for h in channel.hosts):
        raise RudconError(
            f"That is not an address on {channel.name}. Paste the address of the published "
            f"{fmt.name}.",
            code="invalid_input",
            status=422,
        )
    return url[:2000]


def publish(piece: Piece, url: str) -> None:
    _must_be(piece, APPROVED, "marked published")
    channel, fmt = channel_format(piece)
    piece.url = published_address(channel, fmt, url)
    piece.status = PUBLISHED
    piece.published_at = utcnow()
    piece.updated_at = utcnow()


def change_address(piece: Piece, url: str) -> None:
    """Correct the address of a published Piece; its numbers are matched through it."""
    _must_be(piece, PUBLISHED, "given a corrected address")
    channel, fmt = channel_format(piece)
    piece.url = published_address(channel, fmt, url)
    piece.updated_at = utcnow()


def slug(text: str) -> str:
    ascii_text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", ascii_text.lower()).strip("-")[:80]


def _quoted(value: str) -> str:
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ") + '"'


def blog_markdown(fields: dict, *, published: str, tags: list[str]) -> str:
    """A Blog post as Markdown with front matter, lifted from the first Rudcon."""
    front = [
        "---",
        f"title: {_quoted(fields.get('title', ''))}",
        f"description: {_quoted(fields.get('summary', ''))}",
        f"pubDate: {published}",
        "tags: [" + ", ".join(_quoted(tag) for tag in tags) + "]",
        "---",
        "",
        "",
    ]
    return "\n".join(front) + str(fields.get("body", "")).strip() + "\n"


def blog_folder(db: Session) -> Path:
    folder = settings_store.get(db, FOLDER_KEY) or ""
    if not folder:
        raise RudconError(
            "Choose the folder for Blog posts in Settings first.",
            code="no_folder",
            status=409,
            action=("Open Settings", "/settings"),
        )
    path = Path(folder)
    if not path.is_dir():
        raise RudconError(
            f"The Blog post folder {folder} no longer exists. Choose it again in Settings.",
            code="no_folder",
            status=409,
            action=("Open Settings", "/settings"),
        )
    return path


def export(db: Session, piece: Piece) -> Path:
    """Write an approved Blog post as a Markdown file into the Blog post folder."""
    _must_be(piece, APPROVED, "written out")
    if piece.format != "blog_post":
        raise RudconError("Only a Blog post is written out as a file.", status=409)
    folder = blog_folder(db)
    fields = fields_of(piece)
    idea = db.get(Idea, piece.idea_id)
    subject = db.get(Subject, idea.subject_id) if idea and idea.subject_id else None
    published = (piece.planned_for or utcnow().date()).isoformat()
    text = blog_markdown(fields, published=published, tags=[subject.name] if subject else [])

    previous = Path(piece.exported_to) if piece.exported_to else None
    if previous is not None and previous.parent.resolve() == folder.resolve():
        target = previous  # written before: write it again in the same place
    else:
        name = slug(str(fields.get("title", ""))) or f"post-{piece.id}"
        target = folder / f"{name}.md"
        number = 2
        while target.exists():
            target = folder / f"{name}-{number}.md"
            number += 1
    target.write_text(text, encoding="utf-8")
    piece.exported_to = str(target)
    piece.updated_at = utcnow()
    return target
