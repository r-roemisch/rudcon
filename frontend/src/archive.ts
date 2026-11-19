// The Archive: the shapes the API answers with, and the calls.
// The server side is src/rudcon/api/archive.py and src/rudcon/archive.py.

import { api } from "./api";
import type { Piece } from "./pieces";
import type { ChannelKey } from "./screens";

export interface ArchivedPiece extends Piece {
  // The parts the Model wrote and the Author fine-tuned; a Blog post without its text.
  shown_text: string;
}

export interface ArchiveGroup {
  idea: { id: number; title: string; status: string; subject: string };
  core_text: { text: string; words: number };
  pieces: ArchivedPiece[];
}

export interface Archive {
  groups: ArchiveGroup[];
  counts: Record<"all" | ChannelKey, number>;
  // How much of the Archive search finds by meaning, and why not more.
  search: { passages: number; words_only: number; reason: string };
}

export const readArchive = (channel: ChannelKey | null) =>
  api<Archive>(`/api/archive${channel ? `?channel=${channel}` : ""}`);

export const makeArchiveSearchable = () =>
  api<{ ready: boolean; reason: string }>("/api/archive/meaning", { method: "POST" });
