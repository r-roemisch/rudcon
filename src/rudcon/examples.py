"""Examples (docs/SPEC.md, section 6.8): when adapting, the Model is shown the most similar
Pieces the Author approved before for the same Channel and Format, favouring those that
performed best. Only the Author's own approved Pieces serve as Examples.
"""

from __future__ import annotations

import json
import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from rudcon.knowledge.index import STOPWORDS
from rudcon.stats import store
from rudcon.tables import APPROVED, PUBLISHED, CoreText, Piece

MAX_EXAMPLES = 3
CANDIDATES = 60
MIN_SIMILARITY = 0.04


def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z][a-z\-']{3,}", text.lower()) if w not in STOPWORDS}


def _similarity(a: set[str], b: set[str]) -> float:
    return len(a & b) / len(a | b) if a and b else 0.0


def choose(db: Session, piece: Piece, core_text: str) -> list[str]:
    """Up to three earlier approved Pieces like this one, as their text."""
    candidates = db.scalars(
        select(Piece)
        .where(
            Piece.channel == piece.channel,
            Piece.format == piece.format,
            Piece.status.in_((APPROVED, PUBLISHED)),
            Piece.id != piece.id,
            Piece.idea_id != piece.idea_id,
        )
        .order_by(Piece.id.desc())
        .limit(CANDIDATES)
    ).all()
    if not candidates:
        return []
    mine = _words(core_text)
    numbers = store.latest_numbers(db, [c.id for c in candidates])
    reached = {
        c.id: (numbers.get(c.id) or {}).get("views")
        or (numbers.get(c.id) or {}).get("impressions")
        or 0
        for c in candidates
    }
    best = max(reached.values()) or 1
    scored = []
    for candidate in candidates:
        core = db.scalar(select(CoreText.text).where(CoreText.idea_id == candidate.idea_id)) or ""
        # The Core text says what a Piece is about; its wording is the Format's.
        similar = _similarity(mine, _words(core))
        if similar < MIN_SIMILARITY:
            continue
        # Performance raises a Piece's place by up to half again.
        scored.append((similar * (1 + 0.5 * reached[candidate.id] / best), candidate))
    scored.sort(key=lambda pair: pair[0], reverse=True)
    examples = []
    for _score, candidate in scored[:MAX_EXAMPLES]:
        fields = json.loads(candidate.fields or "{}")
        fields.pop("body", None)  # a Blog post's text is its Core text
        examples.append(json.dumps(fields, ensure_ascii=False))
    return examples
