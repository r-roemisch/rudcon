"""Rudcon itself: whether it is up, and errors the screens report."""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from rudcon import __version__
from rudcon.db import get_db

router = APIRouter(prefix="/api")
log = logging.getLogger("rudcon.screens")


@router.get("/health")
def health(db: Session = Depends(get_db)) -> dict:
    """Answers when the server is up and its database can be read."""
    db.execute(text("SELECT 1"))
    return {"status": "ok", "version": __version__}


class ScreenError(BaseModel):
    message: str = Field(max_length=2000)
    stack: str = Field("", max_length=8000)
    path: str = Field("", max_length=500)


@router.post("/client-errors", status_code=204)
def screen_error(report: ScreenError) -> Response:
    """A screen failed in the browser. Written to Rudcon's log, so it can be diagnosed."""
    log.warning("a screen failed at %s: %s\n%s", report.path, report.message, report.stack)
    return Response(status_code=204)
