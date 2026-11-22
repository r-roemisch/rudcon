"""Plain-code tests on text: whether a passage reads as prose, when a document was written,
how many words a text has. No Model is involved."""

from __future__ import annotations

import re

WORD = re.compile(r"^[A-Za-z][a-z'’-]*[a-z][.,;:!?)\"”’]*$|^[A-Za-z]{1,2}[.,;:]?$")
SENTENCE_END = re.compile(r"[.!?][\"”’)]?(\s|$)")


def words(text: str) -> int:
    return len(text.split())


def word_share(text: str) -> float:
    """The share of tokens that look like ordinary words: low for tables, references, code,
    and text a PDF reader garbled."""
    tokens = text.split()
    if not tokens:
        return 0.0
    return sum(1 for t in tokens if WORD.match(t.strip('("“‘'))) / len(tokens)


def usable_passage(text: str, *, min_chars: int = 400, max_chars: int = 1800) -> bool:
    """A passage a question can be written from: running prose of a fair length."""
    if not min_chars <= len(text) <= max_chars:
        return False
    if words(text) < 60 or word_share(text) < 0.72:
        return False
    digits = sum(c.isdigit() for c in text) / len(text)
    if digits > 0.06 or text.count("http") > 2 or text.count("et al") > 2:
        return False
    lines = [line for line in text.splitlines() if line.strip()]
    if len(lines) > 4 and sum(len(line) < 40 for line in lines) / len(lines) > 0.5:
        return False  # a list or a table, not prose
    return len(SENTENCE_END.findall(text)) >= 3


def prose(text: str) -> bool:
    """Stricter: a passage that could pass for a person's writing on its own."""
    return usable_passage(text, min_chars=300, max_chars=2400) and word_share(text) >= 0.8


ARXIV = re.compile(r"arxiv\.org/(?:abs|pdf)/(\d{2})(\d{2})\.\d{4,5}", re.IGNORECASE)
TITLE_YEAR = re.compile(r"\b(19[5-9]\d|20[0-4]\d)\)\s*$")
URL_YEAR = re.compile(r"/(19[5-9]\d|20[0-4]\d)/")


def written(title: str, url: str) -> tuple[int, int, str] | None:
    """When a document was written, as (year, month or 0, how it is known), or None.

    An arXiv number gives the month it was first posted, which is when it was written even if
    a conference published it later; then a year closing the title, as "(UK government,
    2020)"; then a year in the address."""
    if match := ARXIV.search(url or ""):
        year, month = 2000 + int(match.group(1)), int(match.group(2))
        return year, month, f"arXiv number {match.group(1)}{match.group(2)}"
    if match := TITLE_YEAR.search(title or ""):
        return int(match.group(1)), 0, "the year in its title"
    if match := URL_YEAR.search(url or ""):
        return int(match.group(1)), 0, "the year in its address"
    return None


def before_chatgpt(year: int, month: int) -> bool:
    """Written before ChatGPT was released (30 November 2022)."""
    return year < 2022 or (year == 2022 and 0 < month <= 11)
