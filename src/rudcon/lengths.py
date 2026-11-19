"""How long a Piece is, as each platform counts it, and what is wrong with it (docs/SPEC.md,
section 9, rule 11: a Piece over its limit cannot be approved until it fits).

Plain code with no Model behind it. X's counting is lifted from the first Rudcon.
"""

from __future__ import annotations

import re

from rudcon.channels import CHARS, WORDS, X_CHARS, Format, Part

X_URL_LENGTH = 23
URL_RE = re.compile(r"https?://\S+", re.IGNORECASE)


def x_length(text: str) -> int:
    """Length as X counts it: an address is 23, most characters 1, emoji and CJK 2."""
    total = 0
    position = 0
    for match in URL_RE.finditer(text):
        total += _weighted(text[position : match.start()]) + X_URL_LENGTH
        position = match.end()
    return total + _weighted(text[position:])


def _weighted(text: str) -> int:
    total = 0
    for char in text:
        code = ord(char)
        light = code <= 4351 or 8192 <= code <= 8205 or 8208 <= code <= 8223 or 8242 <= code <= 8247
        total += 1 if light else 2
    return total


def count(text: str, unit: str) -> int:
    if unit == X_CHARS:
        return x_length(text)
    if unit == WORDS:
        return len(text.split())
    return len(text)


UNIT_WORDS = {X_CHARS: "characters as X counts them", CHARS: "characters", WORDS: "words"}


def _too_long(part: Part, value: str, label: str) -> str | None:
    if part.limit is None:
        return None
    length = count(value, part.unit)
    if length > part.limit:
        return f"{label} is {length:,} {UNIT_WORDS[part.unit]}; the limit is {part.limit:,}."
    return None


def _part_problems(part: Part, value, label: str) -> list[str]:
    if not isinstance(value, str) or not value.strip():
        return [f"{label} is empty."] if part.required else []
    found = _too_long(part, value, label)
    return [found] if found else []


def problems(fmt: Format, fields: dict) -> list[str]:
    """Everything that keeps these fields from being approved, in plain words."""
    found: list[str] = []
    for part in fmt.parts:
        value = fields.get(part.key)
        if part.kind == "posts":
            posts = [p for p in value if isinstance(p, str)] if isinstance(value, list) else []
            posts = [p for p in posts if p.strip()]
            if len(posts) < fmt.min_posts:
                found.append(f"This {fmt.name} needs at least {fmt.min_posts} posts.")
            if fmt.max_posts and len(posts) > fmt.max_posts:
                found.append(f"This {fmt.name} can have at most {fmt.max_posts} posts.")
            for number, post in enumerate(posts, start=1):
                found += _part_problems(part, post, f"Post {number}")
        elif part.kind == "datetime":
            if part.required and not value:
                found.append(f"{part.name} is not set.")
        else:
            found += _part_problems(part, value, f"The {part.name.lower()}")
    return found


def over_limits(fmt: Format, fields: dict) -> list[str]:
    """Only the problems a shorter draft would fix: parts, and threads, over a limit."""
    found: list[str] = []
    for part in fmt.parts:
        value = fields.get(part.key)
        if part.kind == "posts":
            posts = (
                [p for p in value if isinstance(p, str) and p.strip()]
                if isinstance(value, list)
                else []
            )
            if fmt.max_posts and len(posts) > fmt.max_posts:
                found.append(f"This {fmt.name} can have at most {fmt.max_posts} posts.")
            labelled = [(post, f"Post {n}") for n, post in enumerate(posts, start=1)]
        elif isinstance(value, str) and value.strip():
            labelled = [(value, f"The {part.name.lower()}")]
        else:
            labelled = []
        found += [p for p in (_too_long(part, v, label) for v, label in labelled) if p]
    return found


def measure(fmt: Format, fields: dict) -> dict:
    """The length of each part with a limit, for the screens: {part: [count, ...]}."""
    measured: dict = {}
    for part in fmt.parts:
        if part.limit is None:
            continue
        value = fields.get(part.key)
        if part.kind == "posts":
            posts = value if isinstance(value, list) else []
            measured[part.key] = [count(p, part.unit) for p in posts if isinstance(p, str)]
        else:
            measured[part.key] = [count(value if isinstance(value, str) else "", part.unit)]
    return measured
