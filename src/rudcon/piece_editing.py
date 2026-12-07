"""Editing and approving a Piece (docs/SPEC.md, section 4.4): the Author's edits to a
draft, a Piece the Author writes instead of a Model, approval, and the way back to draft.

Only a draft is edited, and edits written on an older revision are refused, so that two
windows cannot overwrite each other. A Piece over a platform limit cannot be approved
(rudcon.lengths).
"""

from __future__ import annotations

import json
import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from rudcon import lengths, running
from rudcon.channels import Part
from rudcon.draft_failures import forget_failure
from rudcon.draft_versions import _keep_shown, _new_version
from rudcon.errors import RudconError
from rudcon.piece_basics import DRAFTING, _must_be, channel_format, fields_of, render
from rudcon.tables import APPROVED, DRAFT, CoreText, Piece, utcnow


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
