"""Every version of a Piece's draft is kept (docs/SPEC.md, section 4.9): the first draft,
each redraft, each bringing in of the Core text's changes, and a start by hand.

The Piece shows one of them. That one takes the Author's edits, so it comes back as they
left it, and any other can be brought back while all the rest stay kept. A version a
Model wrote records which instructions the Model was given (rudcon.prompt_versions).
Each version records the Core text it was made from, and brings it back with it: a
version made before the Core text's last changes says so again, and bringing the changes
in starts from its own Core text.
"""

from __future__ import annotations

import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from rudcon import prompt_versions, running
from rudcon.errors import RudconError
from rudcon.knowledge.service import NotFound
from rudcon.piece_basics import DRAFTING, _iso, _must_be, channel_format, fields_of, render
from rudcon.tables import DRAFT, Piece, PieceVersion, utcnow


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
                        else "",
                        made_from_revision=piece.made_from_revision,
                        made_from_text=piece.made_from_text))  # fmt: skip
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
    the newer ones too, stays kept. The Core text it was made from comes back with it: a
    Blog post's body is its Core text, and any draft may say what an older one said."""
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
    if wanted.made_from_revision is not None:
        piece.made_from_revision = wanted.made_from_revision
        piece.made_from_text = wanted.made_from_text or ""
    piece.version = number
    piece.revision += 1
    piece.updated_at = utcnow()
