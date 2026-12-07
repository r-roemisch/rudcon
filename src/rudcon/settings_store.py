"""Values the Author sets inside Rudcon, kept in the database as JSON.

The .env file holds what Rudcon needs before it starts (keys, port, data directory). What
the Author changes on a screen, such as the monthly cap, is kept here and wins over the
.env default.
"""

from __future__ import annotations

import json
from typing import Any

from sqlalchemy.orm import Session

from rudcon.tables import Setting


def get(db: Session, key: str, default: Any = None) -> Any:
    row = db.get(Setting, key)
    return json.loads(row.value) if row is not None else default


def put(db: Session, key: str, value: Any) -> None:
    row = db.get(Setting, key)
    encoded = json.dumps(value)
    if row is None:
        db.add(Setting(key=key, value=encoded))
    else:
        row.value = encoded
