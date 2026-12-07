"""What all work on a Piece starts from (docs/SPEC.md, section 4.4): finding the Piece, its
Channel and Format, the rules for the Format, what its parts hold, its text, and whether
it is in the state an action needs. The keys under which the Voice guide, the Blog post
folder and the name shown in the Preview are kept in Settings are here too.

No Model is asked here and nothing is changed. The other modules about a Piece stand on
this one; the rest of Rudcon reaches it through rudcon.pieces.
"""

from __future__ import annotations

import json

from sqlalchemy.orm import Session

from rudcon import settings_store
from rudcon.channels import Channel, Format, find_format
from rudcon.errors import RudconError
from rudcon.knowledge.service import NotFound
from rudcon.tables import APPROVED, DRAFT, PUBLISHED, Piece

VOICE_KEY = "voice_guide"
FOLDER_KEY = "blog_folder"
# The name the Preview shows a Piece under; "You" until the Author sets one.
PREVIEW_NAME_KEY = "preview_name"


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


DRAFTING = "A Model is drafting this Piece already. Its draft appears here when it is ready."
