"""Hand-off (CONTEXT.md; docs/SPEC.md, section 4.4): the Author posts an approved Piece by
hand, then marks it published and records its address.

The address must belong to the Piece's Channel, since the Piece's numbers are matched
through it. A Blog post is also written as a Markdown file with front matter into the
folder chosen in Settings.
"""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path
from urllib.parse import urlsplit

from sqlalchemy.orm import Session

from rudcon import settings_store
from rudcon.channels import Channel, Format
from rudcon.errors import RudconError
from rudcon.piece_basics import FOLDER_KEY, _must_be, channel_format, fields_of
from rudcon.tables import APPROVED, PUBLISHED, Idea, Piece, Subject, utcnow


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
