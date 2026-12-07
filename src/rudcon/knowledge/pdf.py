"""Reading PDFs, in a process of their own. Lifted from the first Rudcon.

PDFium is native code and a PDF can come from anywhere, so the reading happens in a worker
process with a memory limit, and the parent waits only so long for each file. A damaged or
hostile file can then at worst end the worker: the file is reported as unreadable and a new
worker is started for the next one.

Only the text layer is read. A scanned PDF has none and is reported as such.
"""

from __future__ import annotations

import atexit
import logging
import multiprocessing
import re
import threading
from dataclasses import dataclass, field
from pathlib import Path

log = logging.getLogger("rudcon.pdf")

# One file may take this long and the worker this much memory.
READ_SECONDS = 180.0
WORKER_MEMORY_BYTES = 4 * 1024**3
# Fewer characters than this per page on average means there is no text layer to speak of.
MIN_CHARS_PER_PAGE = 20


class PdfProblem(Exception):
    """This PDF could not be read. The message is for the Author."""


@dataclass(slots=True)
class PdfText:
    pages: list[str]
    # The PDF's own outline: (level, page index, title), in document order.
    outline: list[tuple[int, int, str]] = field(default_factory=list)
    title: str = ""
    author: str = ""


def tidy_page(raw: str) -> str:
    """A page's text with its line breaks undone: words split at a line end are joined, and
    lines run on as sentences. Blank lines stay as paragraph breaks."""
    text = raw.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f￾￿]", "", text)
    text = re.sub(r"(\w)[-­]\n(\w)", r"\1\2", text)
    text = re.sub(r"[ \t]*\n[ \t]*\n\s*", "\x00", text)
    text = re.sub(r"\s*\n\s*", " ", text)
    return re.sub(r"[ \t]+", " ", text.replace("\x00", "\n\n")).strip()


def _extract(path: str) -> dict:
    """Runs in the worker. Returns plain data only."""
    import pypdfium2 as pdfium

    try:
        document = pdfium.PdfDocument(path)
    except pdfium.PdfiumError as exc:
        reason = str(exc).lower()
        if "password" in reason:
            return {"error": "It is protected by a password."}
        return {"error": "It is not a PDF that can be opened (damaged, or not a PDF at all)."}
    try:
        pages = []
        for index in range(len(document)):
            page = document[index]
            textpage = page.get_textpage()
            pages.append(textpage.get_text_bounded())
            textpage.close()
            page.close()
        outline = []
        try:
            for bookmark in document.get_toc(max_depth=4):
                title = (bookmark.get_title() or "").strip()
                destination = bookmark.get_dest()
                index = destination.get_index() if destination is not None else None
                if title and index is not None:
                    outline.append((int(getattr(bookmark, "level", 0)), int(index), title[:200]))
        except Exception:  # an outline is a help, never a requirement
            outline = []
        try:
            meta = document.get_metadata_dict(skip_empty=True)
        except Exception:
            meta = {}
        return {
            "pages": pages,
            "outline": outline,
            "title": str(meta.get("Title", ""))[:300],
            "author": str(meta.get("Author", ""))[:300],
        }
    finally:
        document.close()


def _serve(connection, memory_bytes: int) -> None:
    """The worker's loop: a path comes in, the text goes out."""
    try:
        import resource

        resource.setrlimit(resource.RLIMIT_AS, (memory_bytes, memory_bytes))
    except Exception:  # no such limit on this platform; the time limit still holds
        pass
    while True:
        try:
            path = connection.recv()
        except (EOFError, OSError):
            return
        if path is None:
            return
        try:
            connection.send(_extract(path))
        except MemoryError:
            connection.send({"error": "It needs more memory than Rudcon allows one PDF."})
        except Exception as exc:
            connection.send({"error": f"It could not be read ({type(exc).__name__})."})


class PdfReader:
    """The parent's side: one worker, restarted whenever a file takes it down."""

    def __init__(
        self, seconds: float = READ_SECONDS, memory_bytes: int = WORKER_MEMORY_BYTES
    ) -> None:
        self.seconds = seconds
        self.memory_bytes = memory_bytes
        self._lock = threading.Lock()
        self._process: multiprocessing.process.BaseProcess | None = None
        self._connection = None

    def _start(self) -> None:
        context = multiprocessing.get_context("spawn")
        parent, child = context.Pipe()
        process = context.Process(target=_serve, args=(child, self.memory_bytes), daemon=True)
        process.start()
        child.close()
        self._process, self._connection = process, parent

    def _stop(self) -> None:
        process, connection = self._process, self._connection
        self._process, self._connection = None, None
        if connection is not None:
            connection.close()
        if process is not None and process.is_alive():
            process.kill()
            process.join(timeout=5)

    def close(self) -> None:
        with self._lock:
            self._stop()

    def read(self, path: Path) -> PdfText:
        """The text of one PDF, page by page. Raises PdfProblem with the reason."""
        with self._lock:
            if self._process is None or not self._process.is_alive():
                self._stop()
                self._start()
            assert self._connection is not None
            try:
                self._connection.send(str(path))
                if not self._connection.poll(self.seconds):
                    self._stop()
                    raise PdfProblem(
                        f"Reading it took longer than {self.seconds:.0f} seconds; it was stopped."
                    )
                answer = self._connection.recv()
            except (EOFError, OSError) as exc:
                self._stop()
                raise PdfProblem("Reading it failed and was stopped.") from exc
        if "error" in answer:
            raise PdfProblem(answer["error"])
        pages = [tidy_page(page) for page in answer["pages"]]
        if not pages:
            raise PdfProblem("It has no pages.")
        if sum(len(page) for page in pages) < MIN_CHARS_PER_PAGE * len(pages):
            raise PdfProblem(
                "No text found in it. A scanned PDF has no text layer for Rudcon to read."
            )
        return PdfText(
            pages=pages,
            outline=[tuple(entry) for entry in answer["outline"]],
            title=" ".join(answer["title"].split()),
            author=" ".join(answer["author"].split()),
        )


_reader: PdfReader | None = None


def get_reader() -> PdfReader:
    """The one reader of this process, started on first use."""
    global _reader
    if _reader is None:
        _reader = PdfReader()
        atexit.register(_reader.close)
    return _reader
