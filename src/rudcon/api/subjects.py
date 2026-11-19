"""Subjects: the fields the Author makes content about. Managed in Settings."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from rudcon.db import get_db
from rudcon.errors import RudconError
from rudcon.knowledge.service import subject_or_404
from rudcon.tables import Document, Subject

router = APIRouter(prefix="/api/subjects")


class SubjectIn(BaseModel):
    name: str = Field(max_length=120)
    description: str = Field("", max_length=1000)


class SubjectChange(BaseModel):
    name: str | None = Field(None, max_length=120)
    description: str | None = Field(None, max_length=1000)


def _view(subject: Subject, documents: int) -> dict:
    return {
        "id": subject.id,
        "name": subject.name,
        "description": subject.description,
        "documents": documents,
    }


def _documents(db: Session, subject_id: int) -> int:
    return db.scalar(select(func.count()).where(Document.subject_id == subject_id)) or 0


def _checked_name(db: Session, name: str, *, besides: int | None = None) -> str:
    name = " ".join(name.split())
    if not name:
        raise RudconError("Give the Subject a name.", code="invalid_input", status=422)
    same = db.scalar(select(Subject).where(func.lower(Subject.name) == name.lower()))
    if same is not None and same.id != besides:
        raise RudconError(
            f"There is already a Subject called “{same.name}”.", code="duplicate", status=409
        )
    return name


@router.get("")
def list_subjects(db: Session = Depends(get_db)) -> list[dict]:
    counts = dict(
        db.execute(select(Document.subject_id, func.count()).group_by(Document.subject_id)).all()
    )
    subjects = db.scalars(select(Subject).order_by(Subject.id))
    return [_view(subject, counts.get(subject.id, 0)) for subject in subjects]


@router.post("", status_code=201)
def add_subject(body: SubjectIn, db: Session = Depends(get_db)) -> dict:
    subject = Subject(name=_checked_name(db, body.name), description=body.description.strip())
    db.add(subject)
    db.flush()
    return _view(subject, 0)


@router.patch("/{subject_id}")
def change_subject(subject_id: int, body: SubjectChange, db: Session = Depends(get_db)) -> dict:
    subject = subject_or_404(db, subject_id)
    if body.name is not None:
        subject.name = _checked_name(db, body.name, besides=subject.id)
    if body.description is not None:
        subject.description = body.description.strip()
    return _view(subject, _documents(db, subject.id))


@router.delete("/{subject_id}", status_code=204)
def remove_subject(subject_id: int, db: Session = Depends(get_db)) -> Response:
    subject = subject_or_404(db, subject_id)
    documents = _documents(db, subject.id)
    if documents:
        plural = "document" if documents == 1 else "documents"
        raise RudconError(
            f"“{subject.name}” still has {documents} {plural} in its Knowledge base. Remove "
            "them first, then the Subject.",
            code="subject_in_use",
            status=409,
        )
    db.delete(subject)
    return Response(status_code=204)
