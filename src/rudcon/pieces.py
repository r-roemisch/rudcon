"""Pieces: drafting, editing, approving and handing them off (docs/SPEC.md, sections 4.4
and 6.6).

A Model drafts a Piece from three things: the Core text, the Channel's Adaptation rules for
the Format, and the Voice guide. The Author edits it, asks for a redraft with a note (typed,
or one of the Format's quick notes), has one part rewritten in three versions to choose
from, or brings in the Core text's changes since the draft; then approves it. A Piece over
a platform limit cannot be approved. Hand-off is by hand:
the Author posts it, then records where. A Blog post is also written as a Markdown file
into the folder chosen in Settings.

This is the module the rest of Rudcon reaches Pieces through. What it hands on is kept in
smaller modules, one for each job:

- rudcon.piece_basics: finding a Piece, its Channel and Format, its parts and its text
- rudcon.piece_view: a Piece as the screens get it
- rudcon.adapting: what the Model is given, and the draft, the redraft and the update
- rudcon.draft_failures: why a Piece's last draft failed
- rudcon.rewriting: one part, or the words selected in it, in three versions
- rudcon.piece_editing: the Author's edits, a Piece written by hand, approving
- rudcon.draft_versions: every version of a draft, and bringing one back
- rudcon.next_piece: the line of Pieces waiting for the Author
- rudcon.handoff: Hand-off, and a Blog post written as a file
"""

from __future__ import annotations

from pathlib import Path
from string import Template

from rudcon.adapting import NO_VOICE, _draft, draft, json_object, messages, parse_draft
from rudcon.draft_failures import draft_failed, draft_failure, forget_failure
from rudcon.draft_versions import show_version, versions_view
from rudcon.handoff import (
    blog_folder,
    blog_markdown,
    change_address,
    export,
    publish,
    published_address,
    slug,
)
from rudcon.next_piece import pieces_left, queue, waiting
from rudcon.piece_basics import (
    DRAFTING,
    FOLDER_KEY,
    PREVIEW_NAME_KEY,
    VOICE_KEY,
    channel_format,
    fields_of,
    piece_or_404,
    render,
    rules_for,
    rules_key,
)
from rudcon.piece_editing import approve, back_to_draft, save, write_myself
from rudcon.piece_view import view
from rudcon.rewriting import (
    MAX_SELECTION_NOTE,
    OPTIONS,
    REWRITABLE,
    SELECTION_HOW,
    parse_options,
    part_options,
    selection_how,
    selection_options,
)

# Everything other modules take from here. `_draft` is among it: rudcon.drafting drafts on
# the server with it, having already claimed the Piece as being drafted.
__all__ = [
    "DRAFTING",
    "FOLDER_KEY",
    "MAX_SELECTION_NOTE",
    "NO_VOICE",
    "OPTIONS",
    "PREVIEW_NAME_KEY",
    "PROMPTS",
    "REWRITABLE",
    "SELECTION_HOW",
    "VOICE_KEY",
    "_draft",
    "approve",
    "back_to_draft",
    "blog_folder",
    "blog_markdown",
    "change_address",
    "channel_format",
    "draft",
    "draft_failed",
    "draft_failure",
    "export",
    "fields_of",
    "forget_failure",
    "json_object",
    "messages",
    "parse_draft",
    "parse_options",
    "part_options",
    "piece_or_404",
    "pieces_left",
    "prompt",
    "publish",
    "published_address",
    "queue",
    "render",
    "rules_for",
    "rules_key",
    "save",
    "selection_how",
    "selection_options",
    "show_version",
    "slug",
    "versions_view",
    "view",
    "waiting",
    "write_myself",
]

PROMPTS = Path(__file__).parent / "prompts"


# Prompt files are read with this. rudcon.adapting and rudcon.prompt_versions call it as
# rudcon.pieces.prompt each time they read one: for one Evaluation run another function
# is put in its place (evals/variants.py), and it is then the one that must be used.
def prompt(name: str) -> Template:
    return Template((PROMPTS / f"{name}.txt").read_text(encoding="utf-8"))
