"""Small PDFs for tests, written by hand so that no PDF library is needed to make them.

Lifted from the first Rudcon's tests.
"""

from __future__ import annotations

import textwrap


def _escaped(text: str) -> bytes:
    text = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    return text.encode("latin-1", "replace")


def make_pdf(
    pages: list[str],
    *,
    title: str = "",
    author: str = "",
    outline: list[tuple[str, int]] | None = None,
) -> bytes:
    """A PDF with a text layer: one string per page. `outline` is a list of
    (heading, page index) pairs. A page given as "" has no text, like a scan."""
    objects: list[bytes] = [b"", b""]  # 1: catalog, 2: page tree; filled in below
    font = b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"
    objects.append(font)  # 3

    def add(body: bytes) -> int:
        objects.append(body)
        return len(objects)

    page_ids = []
    for text in pages:
        lines = textwrap.wrap(text, 90)
        shown = b" ".join(b"(" + _escaped(line) + b") Tj T*" for line in lines)
        stream = b"BT /F1 11 Tf 50 780 Td 14 TL " + shown + b" ET" if lines else b""
        content = add(b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream")
        page_ids.append(
            add(
                b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 842] "
                b"/Resources << /Font << /F1 3 0 R >> >> /Contents %d 0 R >>" % content
            )
        )

    outlines = 0
    if outline:
        outlines = add(b"")
        items = [outlines + 1 + n for n in range(len(outline))]
        for n, (heading, page_index) in enumerate(outline):
            entry = b"<< /Title (%s) /Parent %d 0 R /Dest [%d 0 R /Fit]" % (
                _escaped(heading),
                outlines,
                page_ids[page_index],
            )
            if n > 0:
                entry += b" /Prev %d 0 R" % items[n - 1]
            if n < len(outline) - 1:
                entry += b" /Next %d 0 R" % items[n + 1]
            add(entry + b" >>")
        objects[outlines - 1] = b"<< /Type /Outlines /First %d 0 R /Last %d 0 R /Count %d >>" % (
            items[0],
            items[-1],
            len(outline),
        )

    info = add(b"<< /Title (%s) /Author (%s) >>" % (_escaped(title), _escaped(author)))
    objects[0] = (
        b"<< /Type /Catalog /Pages 2 0 R"
        + (b" /Outlines %d 0 R" % outlines if outlines else b"")
        + b" >>"
    )
    objects[1] = (
        b"<< /Type /Pages /Kids ["
        + b" ".join(b"%d 0 R" % page for page in page_ids)
        + b"] /Count %d >>" % len(page_ids)
    )

    out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % number + body + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    out += b"".join(b"%010d 00000 n \n" % offset for offset in offsets)
    out += b"trailer\n<< /Size %d /Root 1 0 R /Info %d 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (
        len(objects) + 1,
        info,
        xref,
    )
    return bytes(out)
