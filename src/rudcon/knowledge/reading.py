"""Reading: a note, a file or a web page becomes text and passages.

A Knowledge base takes PDFs, Markdown and text files, web pages, and typed notes, and
nothing else (docs/SPEC.md, section 16, item 10). Anything that cannot be read raises
Unreadable with the reason, and nothing is added.

Reading a long text into passages takes a while, so it runs in a worker thread: nothing
else waits for it, autosave included.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from urllib.parse import unquote, urlsplit

from starlette.concurrency import run_in_threadpool

from rudcon.config import get_settings
from rudcon.errors import RudconError
from rudcon.knowledge.fetch import FetchDoor, FetchError
from rudcon.knowledge.pdf import PdfProblem, get_reader
from rudcon.knowledge.text import (
    PassageDraft,
    clean,
    first_heading,
    html_title,
    page_drafts,
    page_text,
    passage_drafts,
)

FILE_TYPES = {
    ".pdf": "application/pdf",
    ".md": "text/markdown",
    ".markdown": "text/markdown",
    ".txt": "text/plain",
}
_HTML_TYPES = {"text/html", "application/xhtml+xml"}
_TEXT_TYPES = {"text/plain": "text/plain", "text/markdown": "text/markdown",
               "text/x-markdown": "text/markdown"}  # fmt: skip


class Unreadable(RudconError):
    status = 422
    code = "unreadable"


@dataclass(slots=True)
class Reading:
    title: str
    text: str
    drafts: list[PassageDraft]
    media_type: str
    page_count: int | None = None
    # The original bytes, kept on disk beside the database. None for notes and web pages.
    original: bytes | None = None
    filename: str = ""
    url: str = ""


def _checked(text: str, what: str) -> str:
    if not text.strip():
        raise Unreadable(f"No text found in {what}.")
    limit = get_settings().document_max_chars
    if len(text) > limit:
        raise Unreadable(
            f"{what} has {len(text):,} characters of text; a Knowledge base document can have "
            f"up to {limit:,}. Split it into parts and add them one by one."
        )
    return text


def read_note(title: str, body: str) -> Reading:
    text = _checked(body.replace("\r\n", "\n").strip(), "the note")
    title = " ".join(title.split())[:300] or first_heading(text) or text.split("\n", 1)[0][:80]
    return Reading(title=title, text=text, drafts=passage_drafts(text), media_type="text/plain")


def decode_text(data: bytes, what: str) -> str:
    if b"\x00" in data[:8192]:
        raise Unreadable(f"{what} is not a text file.")
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise Unreadable(f"{what} is not a text file Rudcon can read.")


def _text_reading(data: bytes, media_type: str, name: str, fallback_title: str) -> Reading:
    text = _checked(clean(decode_text(data, name)), name)
    title = first_heading(text) if media_type == "text/markdown" else ""
    return Reading(
        title=(title or fallback_title)[:300],
        text=text,
        drafts=passage_drafts(text),
        media_type=media_type,
    )


def _html_reading(html: str, url: str) -> Reading:
    text = _checked(page_text(html), "the page")
    return Reading(
        title=html_title(html) or urlsplit(url).netloc,
        text=text,
        drafts=passage_drafts(text),
        media_type="text/html",
    )


async def read_pdf(data: bytes, name: str) -> Reading:
    if not data.startswith(b"%PDF"):
        raise Unreadable(f"{name} is not a PDF.")
    scratch = get_settings().data_dir / "tmp"
    scratch.mkdir(parents=True, exist_ok=True)
    path = scratch / f"{uuid.uuid4().hex}.pdf"
    path.write_bytes(data)
    try:
        pdf = await run_in_threadpool(get_reader().read, path)
    except PdfProblem as exc:
        raise Unreadable(f"{name} could not be read. {exc}") from exc
    finally:
        path.unlink(missing_ok=True)
    text = _checked("\n\n".join(page for page in pdf.pages if page), name)
    return Reading(
        title=(pdf.title or Path(name).stem)[:300],
        text=text,
        drafts=await run_in_threadpool(page_drafts, pdf.pages, pdf.outline),
        media_type="application/pdf",
        page_count=len(pdf.pages),
        original=data,
        filename=name,
    )


async def read_file(filename: str, data: bytes) -> Reading:
    name = Path(filename).name or "the file"
    media_type = FILE_TYPES.get(Path(name).suffix.lower())
    if media_type is None:
        raise Unreadable(
            f"Rudcon takes PDF, Markdown (.md) and text (.txt) files. {name} is none of these."
        )
    if not data:
        raise Unreadable(f"{name} is empty.")
    if media_type == "application/pdf":
        return await read_pdf(data, name)
    reading = await run_in_threadpool(_text_reading, data, media_type, name, Path(name).stem)
    reading.original = data
    reading.filename = name
    return reading


def _name_from_url(url: str, suffix: str) -> str:
    last = unquote(PurePosixPath(urlsplit(url).path).name) or "page"
    return last if last.lower().endswith(suffix) else f"{last}{suffix}"


async def read_web_page(url: str, door: FetchDoor) -> Reading:
    url = url.strip()
    if not url:
        raise Unreadable("Give the address of the web page.")
    if "://" not in url:
        url = f"https://{url}"
    try:
        fetched = await door.get(url)
    except FetchError as exc:
        raise Unreadable(str(exc), code=f"fetch_{exc.reason}") from exc

    media_type = fetched.media_type
    if media_type == "application/pdf" or fetched.body.startswith(b"%PDF"):
        reading = await read_pdf(fetched.body, _name_from_url(fetched.url, ".pdf"))
    elif media_type in _TEXT_TYPES:
        kind = _TEXT_TYPES[media_type]
        # Code hosts serve Markdown files as plain text; the address says what they are.
        if urlsplit(fetched.url).path.lower().endswith((".md", ".markdown")):
            kind = "text/markdown"
        reading = await run_in_threadpool(
            _text_reading, fetched.body, kind, "the page", _name_from_url(fetched.url, "")
        )
    elif media_type in _HTML_TYPES or (not media_type and b"<html" in fetched.body[:2000].lower()):
        reading = await run_in_threadpool(_html_reading, fetched.text(), fetched.url)
    else:
        raise Unreadable(
            f"The address gave {media_type or 'something'} that Rudcon cannot read. It reads "
            "web pages, PDFs and plain text."
        )
    reading.url = fetched.url
    return reading
