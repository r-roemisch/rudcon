"""Plain text and passages from what was read. Lifted from the first Rudcon."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from html.parser import HTMLParser

_SKIPPED_TAGS = {"script", "style", "noscript", "template", "svg", "head"}
_BLOCK_TAGS = {
    "p", "div", "br", "li", "ul", "ol", "tr", "table", "section", "article", "blockquote",
    "pre", "h1", "h2", "h3", "h4", "h5", "h6",
}  # fmt: skip
# On a whole web page these hold the site, not the piece of writing.
_CHROME_TAGS = {"nav", "header", "footer", "aside", "form", "button", "menu", "dialog"}
# The same, without the two that some sites wrap around everything, writing included.
_NAVIGATION_TAGS = _CHROME_TAGS - {"header", "form"}


class _TextExtractor(HTMLParser):
    def __init__(self, skipped: set[str] = _SKIPPED_TAGS, only_inside: str | None = None) -> None:
        super().__init__(convert_charrefs=True)
        self._parts: list[str] = []
        self._skipped = skipped
        self._skipping = 0
        # When set, only text inside this element is kept (the page's main content).
        self._only_inside = only_inside
        self._inside = 0

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag == self._only_inside:
            self._inside += 1
        if tag in self._skipped:
            self._skipping += 1
        elif tag in _BLOCK_TAGS:
            self._parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag == self._only_inside:
            self._inside = max(0, self._inside - 1)
        if tag in self._skipped:
            self._skipping = max(0, self._skipping - 1)
        elif tag in _BLOCK_TAGS:
            self._parts.append("\n")

    def handle_data(self, data: str) -> None:
        if not self._skipping and (self._only_inside is None or self._inside):
            self._parts.append(data)

    def text(self) -> str:
        return "".join(self._parts)


def html_to_text(html: str) -> str:
    """Plain text from HTML or from text that merely contains a few tags."""
    if "<" not in html and "&" not in html:
        return clean(html)
    parser = _TextExtractor()
    try:
        parser.feed(html)
        parser.close()
    except Exception:  # malformed markup: fall back to stripping tags crudely
        return clean(re.sub(r"<[^>]{0,2000}>", " ", html))
    return clean(parser.text())


def page_text(html: str) -> str:
    """The piece of writing on a whole web page, as plain text.

    Text inside <article> is preferred, then <main>; navigation, headers, footers, sidebars
    and forms are left out. Some sites wrap the whole page, writing included, in a form or a
    header: when leaving those out leaves too little, they are kept. Falls back to all the
    page's text.
    """
    lowered = html.lower()
    first_try = ""
    for skipped in (_SKIPPED_TAGS | _CHROME_TAGS, _SKIPPED_TAGS | _NAVIGATION_TAGS):
        for element in ("article", "main"):
            if f"<{element}" in lowered:
                found = _extract(html, skipped, element)
                if found is not None and len(found) > 200:
                    return found
        found = _extract(html, skipped)
        if found is None:
            return html_to_text(html)
        if len(found) > 200:
            return found
        first_try = first_try or found
    return first_try or html_to_text(html)


def _extract(html: str, skipped: set[str], only_inside: str | None = None) -> str | None:
    """The page's text without the skipped elements, or None for markup it cannot read."""
    parser = _TextExtractor(skipped, only_inside=only_inside)
    try:
        parser.feed(html)
        parser.close()
    except Exception:
        return None
    return clean(parser.text())


class _TitleFinder(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.title = ""
        self.shared = ""  # og:title or twitter:title, often without the site's name
        self._in_title = False

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag == "title":
            self._in_title = True
        elif tag == "meta":
            values = dict(attrs)
            if values.get("property") == "og:title" or values.get("name") == "twitter:title":
                self.shared = self.shared or (values.get("content") or "")

    def handle_endtag(self, tag: str) -> None:
        if tag == "title":
            self._in_title = False

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.title += data


def html_title(html: str) -> str:
    """A web page's own title, preferring the one it gives for sharing."""
    finder = _TitleFinder()
    try:
        finder.feed(html[:300_000])
        finder.close()
    except Exception:
        return ""
    # Some sites put markup inside the title they give for sharing.
    title = re.sub(r"<[^>]{0,500}>", " ", finder.shared or finder.title)
    return " ".join(title.split())[:300]


def clean(text: str) -> str:
    """Collapse runs of spaces and blank lines; drop control characters."""
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", text.replace("\r\n", "\n"))
    text = re.sub(r"[ \t\xa0]+", " ", text)
    text = re.sub(r" ?\n ?", "\n", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def truncate(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


# What a text cut short for a Model ends with, so a part is never read, or cited, as the
# whole.
CUT_MARK = " […]"


def cut(text: str, limit: int) -> str:
    """The text, or its first `limit` characters marked as cut."""
    return text if len(text) <= limit else text[:limit].rstrip() + CUT_MARK


def content_hash(text: str) -> str:
    """What two documents are compared by: their words, whatever the spacing."""
    return hashlib.sha256(" ".join(text.split()).lower().encode("utf-8")).hexdigest()


# A passage is about this long, and never longer than twice that: a paragraph up to twice
# the target stays whole. What searches the Knowledge base for a Model gives it passages
# up to LONGEST_PASSAGE, so each arrives as it was stored.
PASSAGE_TARGET = 900
LONGEST_PASSAGE = 2 * PASSAGE_TARGET


def split_passages(text: str, target: int = PASSAGE_TARGET) -> list[str]:
    """Cut text into passages of roughly `target` characters, on paragraph boundaries, none
    longer than twice the target.

    A paragraph longer than twice the target is cut on sentence ends, then hard.
    """
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    pieces: list[str] = []
    for paragraph in paragraphs:
        if len(paragraph) <= target * 2:
            pieces.append(paragraph)
            continue
        sentence = ""
        for part in re.split(r"(?<=[.!?])\s+", paragraph):
            while len(part) > target * 2:
                pieces.append(part[: target * 2])
                part = part[target * 2 :]
            if sentence and len(sentence) + len(part) + 1 > target:
                pieces.append(sentence)
                sentence = part
            else:
                sentence = f"{sentence} {part}".strip()
        if sentence:
            pieces.append(sentence)

    passages: list[str] = []
    current = ""
    for piece in pieces:
        if current and len(current) + len(piece) + 2 > target:
            passages.append(current)
            current = piece
        else:
            current = f"{current}\n\n{piece}".strip()
    if current:
        passages.append(current)
    return passages


@dataclass(slots=True)
class PassageDraft:
    """A passage on its way into the index, with its place in the document."""

    text: str
    heading: str = ""  # the section headings above it: "Method > Setup"
    page: int | None = None  # for a PDF


def heading_of(line: str) -> tuple[int, str] | None:
    """(level, title) if the line is a Markdown heading, else None. Plain string work: a
    pattern with nested repeats here would take hours on a line crafted for it."""
    if not line.startswith("#"):
        return None
    level = len(line) - len(line.lstrip("#"))
    rest = line[level:]
    if not 1 <= level <= 6 or not rest or not rest[0].isspace():
        return None
    title = rest.strip().rstrip("#").strip()
    return (level, title[:300]) if title else None


def sections(text: str) -> list[tuple[str, str]]:
    """Markdown cut at its headings: (heading path, text) pairs, each text starting with its
    own heading line. Text before the first heading has an empty path. A line that starts
    with # inside a code fence is code, not a heading."""
    out: list[tuple[str, str]] = []
    stack: list[tuple[int, str]] = []
    path, current, fenced = "", [], False
    for line in text.split("\n"):
        if line.lstrip().startswith("```"):
            fenced = not fenced
        found = None if fenced else heading_of(line)
        if found:
            if any(part.strip() for part in current):
                out.append((path, "\n".join(current)))
            level, title = found
            stack = [entry for entry in stack if entry[0] < level]
            stack.append((level, title))
            path = " > ".join(title for _level, title in stack)
            current = [line]
        else:
            current.append(line)
    if any(part.strip() for part in current):
        out.append((path, "\n".join(current)))
    return out


def first_heading(text: str) -> str:
    """The title of the first Markdown heading, if there is one."""
    for line in text.split("\n")[:200]:
        found = heading_of(line)
        if found:
            return found[1]
    return ""


def passage_drafts(text: str, target: int = PASSAGE_TARGET) -> list[PassageDraft]:
    """The passages of a text document, each with the headings it sits under."""
    drafts: list[PassageDraft] = []
    for path, body in sections(text):
        drafts += [PassageDraft(passage, truncate(path, 300)) for passage in split_passages(body)]
    return drafts


def page_drafts(
    pages: list[str], outline: list[tuple[int, int, str]], target: int = PASSAGE_TARGET
) -> list[PassageDraft]:
    """The passages of a paged document. Each keeps its page, and the heading of the
    outline entry it falls under when the document has an outline."""
    drafts: list[PassageDraft] = []
    entries = sorted(outline, key=lambda entry: entry[1])
    stack: list[tuple[int, str]] = []
    position = 0
    for index, page in enumerate(pages):
        while position < len(entries) and entries[position][1] <= index:
            level, _page, title = entries[position]
            stack = [entry for entry in stack if entry[0] < level]
            stack.append((level, title))
            position += 1
        path = truncate(" > ".join(title for _level, title in stack), 300)
        drafts += [
            PassageDraft(passage, path, index + 1) for passage in split_passages(page, target)
        ]
    return drafts
