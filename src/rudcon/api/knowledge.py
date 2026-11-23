"""The Knowledge base: documents per Subject, and search over them."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, File, Form, Response, UploadFile
from pydantic import BaseModel, Field

from rudcon.config import get_settings
from rudcon.errors import RudconError
from rudcon.knowledge import reading, service
from rudcon.knowledge.fetch import FetchDoor, get_door
from rudcon.llm import embeddings

router = APIRouter(prefix="/api")

Origin = Literal["mine", "someone_else"]
Whose = Literal["all", "mine", "someone_else"]


class NoteIn(BaseModel):
    title: str = Field("", max_length=300)
    text: str = Field(max_length=2_000_000)
    origin: Origin = "mine"


class WebPageIn(BaseModel):
    url: str = Field(max_length=2000)
    origin: Origin = "someone_else"


class DocumentChange(BaseModel):
    title: str | None = Field(None, max_length=300)
    origin: Origin | None = None


def _added(document_id: int, meaning: service.Meaning) -> dict:
    return {
        "document": service.document_summary(document_id),
        "meaning": {"ready": meaning.ready, "reason": meaning.reason},
    }


def _meaning(meaning: service.Meaning) -> dict:
    return {"ready": meaning.ready, "reason": meaning.reason}


@router.get("/knowledge/status")
def status() -> dict:
    because = service.meaning_unavailable()
    return {
        "meaning_search": not because,
        "words_only_because": because,
        "embedding_model": embeddings.current_model(),
    }


@router.get("/subjects/{subject_id}/documents")
def documents(subject_id: int) -> list[dict]:
    return service.list_documents(subject_id)


@router.post("/subjects/{subject_id}/documents/note", status_code=201)
async def add_note(subject_id: int, body: NoteIn) -> dict:
    read = reading.read_note(body.title, body.text)
    document_id, meaning = await service.add_document(
        subject_id, read, kind="note", origin=body.origin
    )
    return _added(document_id, meaning)


@router.post("/subjects/{subject_id}/documents/web-page", status_code=201)
async def add_web_page(
    subject_id: int, body: WebPageIn, door: FetchDoor = Depends(get_door)
) -> dict:
    read = await reading.read_web_page(body.url, door)
    document_id, meaning = await service.add_document(
        subject_id, read, kind="web_page", origin=body.origin
    )
    return _added(document_id, meaning)


@router.post("/subjects/{subject_id}/documents/file", status_code=201)
async def add_file(
    subject_id: int,
    file: UploadFile = File(...),
    origin: Origin = Form("someone_else"),
) -> dict:
    limit = get_settings().upload_max_bytes
    data = await file.read(limit + 1)
    if len(data) > limit:
        raise RudconError(
            f"{file.filename} is larger than {limit // 1_000_000} MB, the most a Knowledge base "
            "file can be.",
            code="too_large",
            status=413,
        )
    read = await reading.read_file(file.filename or "file", data)
    document_id, meaning = await service.add_document(subject_id, read, kind="file", origin=origin)
    return _added(document_id, meaning)


@router.post("/subjects/{subject_id}/meaning")
async def make_subject_searchable(subject_id: int) -> dict:
    return _meaning(await service.make_subject_searchable(subject_id))


@router.get("/subjects/{subject_id}/search")
async def search(subject_id: int, q: str = "", whose: Whose = "all") -> dict:
    mine = None if whose == "all" else whose == "mine"
    result = await service.search(subject_id, q, mine=mine)
    return {
        "hits": result.hits,
        "words_only_because": result.words_only_because,
        "reworded_as": result.reworded_as,
        "reordered": result.reordered,
        "helper_problem": result.helper_problem,
    }


@router.get("/documents/{document_id}")
def document(document_id: int) -> dict:
    return service.document_with_text(document_id)


@router.patch("/documents/{document_id}")
def change_document(document_id: int, body: DocumentChange) -> dict:
    service.update_document(document_id, title=body.title, origin=body.origin)
    return service.document_summary(document_id)


@router.delete("/documents/{document_id}", status_code=204)
def remove_document(document_id: int) -> Response:
    service.remove_document(document_id)
    return Response(status_code=204)


@router.post("/documents/{document_id}/meaning")
async def make_document_searchable(document_id: int) -> dict:
    return _meaning(await service.make_document_searchable(document_id))
