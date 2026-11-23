// Pieces and the Channel pages: the shapes the API answers with, the calls, and the length
// counting. The server side is src/rudcon/api/pieces.py and src/rudcon/lengths.py; the
// counting here mirrors lengths.py exactly, so the counters on screen agree with the check
// that decides whether a Piece can be approved.

import tldList from "../../src/rudcon/x_tlds.txt?raw";
import { api } from "./api";
import type { ChannelKey } from "./screens";
import type { CriterionResult } from "./judge";
import type { Thumb } from "./feedback";
import type { PieceNumbers } from "./stats";

export type PieceStatus = "draft" | "approved" | "published";
export type PartKind = "line" | "text" | "posts" | "datetime";
export type Unit = "x" | "chars" | "words";

// A Piece's parts: text for most, a list of posts for a thread.
export type Fields = Record<string, string | string[]>;

export interface Part {
  key: string;
  name: string;
  kind: PartKind;
  what: string;
  limit: number | null;
  unit: Unit;
  by_model: boolean;
  required: boolean;
}

export interface Format {
  key: string;
  name: string;
  parts: Part[];
  min_posts: number;
  max_posts: number;
  // One-click redrafts for this Format: a button's label and the note it redrafts with.
  quick: { label: string; note: string }[];
  rules: string;
  default_rules: string;
}

export interface Piece {
  id: number;
  idea_id: number;
  idea_title: string;
  channel: ChannelKey;
  channel_name: string;
  format: string;
  format_name: string;
  status: PieceStatus;
  drafted: boolean;
  // A Model is drafting or redrafting it right now, asked from this or another screen, or
  // it waits for its turn on the server after a Send.
  drafting: boolean;
  // Why its draft, made on the server after a Send, failed; null otherwise.
  draft_error: string | null;
  // Its new draft is being read for whether it sounds AI-written: the reading is pending.
  ai_reading: boolean;
  fields: Fields;
  problems: string[];
  revision: number;
  older_than_core_text: boolean;
  drafted_by: string | null;
  drafted_by_name: string;
  redraft_notes: { note: string; at: string }[];
  // Every version of the draft, oldest first, and the number of the one it shows; 0 for a
  // Piece drafted before versions were kept (docs/SPEC.md, section 4.9).
  versions: { shown: number; list: PieceVersion[] };
  planned_for: string | null;
  url: string | null;
  exported_to: string | null;
  // Whether it reads as AI-written, as the Judge read it after the last draft.
  ai_written: (CriterionResult & { verdict_id: number; model: string; outdated: boolean }) | null;
  thumb: Thumb | null;
  // A published Piece's latest numbers, once a Connection has read them.
  numbers: PieceNumbers | null;
  created_at: string;
  drafted_at: string | null;
  approved_at: string | null;
  published_at: string | null;
}

// One version of a draft: the first draft ("model"), a redraft, the Core text's changes
// brought in ("update"), or the Piece as the Author started it ("author").
export interface PieceVersion {
  number: number;
  made_by: "model" | "redraft" | "update" | "author";
  note: string;
  at: string;
}

// How a version is named under the Preview.
export function versionLabel(version: PieceVersion): string {
  switch (version.made_by) {
    case "redraft":
      return version.note ? `Redrafted: ${version.note}` : "A fresh redraft";
    case "update":
      return "With the Core text's changes";
    case "author":
      return "Started by you";
    default:
      return "The first draft";
  }
}

export interface ChannelPage {
  channel: { key: ChannelKey; name: string };
  formats: Format[];
  in_work: Piece[];
  waiting: Piece[];
  voice_guide_set: boolean;
  blog_folder: string;
}

export const readChannel = (key: string) => api<ChannelPage>(`/api/channels/${key}`);

export const changeRules = (channel: string, format: string, rules: string) =>
  api<{ rules: string; default_rules: string }>(`/api/channels/${channel}/rules/${format}`, {
    method: "PUT",
    body: { rules },
  });

export const resetRules = (channel: string, format: string) =>
  api<void>(`/api/channels/${channel}/rules/${format}`, { method: "DELETE" });

export const readPiece = (id: number) => api<Piece>(`/api/pieces/${id}`);

// One Piece in the waiting line, as Next Piece and its arrows name it.
export interface QueuedPiece {
  id: number;
  channel: ChannelKey;
  format_name: string;
  idea_title: string;
  status: PieceStatus;
}

// Where a Piece is among the Pieces waiting for the Author, across all Channels: drafts and
// approved Pieces, those with a planned day first, then in the order they were sent. The
// line goes round. A Piece no longer waiting has no position.
export interface PieceQueue {
  position: number | null;
  total: number;
  previous: QueuedPiece | null;
  next: QueuedPiece | null;
}

// A Piece's own page: the Piece, its Channel and Format, and what its Preview and
// Hand-off need.
export interface PiecePageData {
  piece: Piece;
  channel: { key: ChannelKey; name: string };
  format: Format;
  voice_guide_set: boolean;
  blog_folder: string;
  // The name the Preview shows; "" until the Author sets one in Settings.
  preview_name: string;
  queue: PieceQueue;
  // Its Idea: whether it is open, how many of its Pieces are not published yet, its Subject.
  idea: { status: string; pieces_left: number; subject: string };
  // What the Model was told when it drafted: the Adaptation rules, the Voice guide and the
  // Lessons switched on for this Channel, as they are now.
  told: { rules: string; voice_guide: string; lessons: string[] };
}

// "2 of 5 waiting", or "4 waiting" for a Piece that no longer waits.
export function queueCount(queue: PieceQueue): string {
  return queue.position === null ? `${queue.total} waiting` : `${queue.position} of ${queue.total} waiting`;
}

export const readPiecePage = (id: number) => api<PiecePageData>(`/api/pieces/${id}/page`);

// Where a Piece's own page is.
export const piecePath = (piece: { id: number; channel: ChannelKey }) => `/channels/${piece.channel}/pieces/${piece.id}`;

// Waits for the Model: a draft takes some seconds.
// Where this browser keeps a Piece's edits until the server has them (useAutosave).
export const pieceBackupKey = (id: number) => `rudcon-piece-${id}`;

// With `update`, the Core text's changes since the draft are brought into it instead.
export const draftPiece = (id: number, note = "", update = false) =>
  api<Piece>(`/api/pieces/${id}/draft`, { method: "POST", body: { note, update } });

// Three versions of one part of a draft, or of one post of a thread; changes nothing.
export const partOptions = (id: number, part: string, post: number | null) =>
  api<{ options: string[] }>(`/api/pieces/${id}/part-options`, { method: "POST", body: { part, post } });

// Three new versions of words selected in one part, for those words only; changes nothing.
export type SelectionHow = "shorter" | "sharper" | "concrete" | "note";
export const selectionOptions = (
  id: number,
  part: string,
  post: number | null,
  start: number,
  end: number,
  how: SelectionHow,
  note = "",
) =>
  api<{ options: string[] }>(`/api/pieces/${id}/selection-options`, {
    method: "POST",
    body: { part, post, start, end, how, note },
  });

export const writeMyself = (id: number) => api<Piece>(`/api/pieces/${id}/write-myself`, { method: "POST" });

// Bring back one version of the draft; every other version stays kept.
export const showVersion = (id: number, number: number) =>
  api<Piece>(`/api/pieces/${id}/versions/${number}`, { method: "POST" });

export const judgePiece = (id: number) => api<Piece>(`/api/pieces/${id}/judge`, { method: "POST" });

export const savePiece = (id: number, fields: Fields, baseRevision: number) =>
  api<{ revision: number; problems: string[] }>(`/api/pieces/${id}`, {
    method: "PUT",
    body: { fields, base_revision: baseRevision },
  });

export const planPiece = (id: number, plannedFor: string | null) =>
  api<Piece>(`/api/pieces/${id}`, { method: "PATCH", body: { planned_for: plannedFor } });

export const approvePiece = (id: number) => api<Piece>(`/api/pieces/${id}/approve`, { method: "POST" });

export const backToDraft = (id: number) => api<Piece>(`/api/pieces/${id}/back-to-draft`, { method: "POST" });

export const exportPiece = (id: number) =>
  api<{ path: string; piece: Piece }>(`/api/pieces/${id}/export`, { method: "POST" });

export const publishPiece = (id: number, url: string) =>
  api<Piece>(`/api/pieces/${id}/publish`, { method: "POST", body: { url } });

export const correctAddress = (id: number, url: string) =>
  api<Piece>(`/api/pieces/${id}/address`, { method: "PUT", body: { url } });

export const withdrawPiece = (id: number) => api<void>(`/api/pieces/${id}`, { method: "DELETE" });

// ── Counting, as rudcon.lengths counts ───────────────────────────────────────────────
// tests/length_cases.json holds the cases both sides are tested with (pieces.test.ts).

const X_URL_LENGTH = 23;
// Whitespace as Python knows it (str.split and \s), which differs from JavaScript's \s.
const SPACE = "\\t\\n\\v\\f\\r\\x1c-\\x1f \\x85\\xa0\\u1680\\u2000-\\u200a\\u2028\\u2029\\u202f\\u205f\\u3000";
const URL_RE = new RegExp(`https?://[^${SPACE}]+`, "gi");
const WORD_RE = new RegExp(`[^${SPACE}]+`, "g");
// An address written without https://, as X links it: see BARE_RE in rudcon.lengths.
const BARE_RE = new RegExp(
  "(?<![A-Za-z0-9@＠$#＃\\-_./])" +
    "((?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\\.)+([A-Za-z]{2,63}))" +
    "(?::[0-9]{1,5})?" +
    `(/[^${SPACE}]*)?` +
    "(?![A-Za-z0-9@_-])",
  "g",
);
const TLDS = new Set(tldList.split(/\s+/).filter((line) => line && !line.startsWith("#")));

// Numbers as the server writes them, whatever the browser's language.
const thousands = (n: number) => n.toLocaleString("en-US");

function weighted(text: string): number {
  let total = 0;
  for (const char of text) {
    const code = char.codePointAt(0) ?? 0;
    const light =
      code <= 4351 ||
      (code >= 8192 && code <= 8205) ||
      (code >= 8208 && code <= 8223) ||
      (code >= 8242 && code <= 8247);
    total += light ? 1 : 2;
  }
  return total;
}

function linked(match: RegExpMatchArray): boolean {
  const name = (match[1] ?? "").toLowerCase();
  const ending = (match[2] ?? "").toLowerCase();
  if (!TLDS.has(ending)) {
    return false;
  }
  // A short name with a country's two-letter ending, such as README.md, is linked only
  // with a path; X's own t.co always is.
  return Boolean(match[3]) || name === "t.co" || !(ending.length === 2 && name.split(".").length === 2);
}

// Where X sees web addresses in a text: [start, end] of each.
export function addresses(text: string): [number, number][] {
  const found: [number, number][] = [];
  let position = 0;
  for (const match of [...text.matchAll(URL_RE), null]) {
    const gapEnd = match ? match.index : text.length;
    const gap = text.slice(position, gapEnd);
    for (const bare of gap.matchAll(BARE_RE)) {
      if (linked(bare)) {
        found.push([position + bare.index, position + bare.index + bare[0].length]);
      }
    }
    if (match) {
      found.push([match.index, match.index + match[0].length]);
      position = match.index + match[0].length;
    }
  }
  return found;
}

// Length as X counts it: an address is 23, most characters 1, emoji and CJK 2.
export function xLength(text: string): number {
  let total = 0;
  let position = 0;
  for (const [start, end] of addresses(text)) {
    total += weighted(text.slice(position, start)) + X_URL_LENGTH;
    position = end;
  }
  return total + weighted(text.slice(position));
}

export function count(text: string, unit: Unit): number {
  if (unit === "x") {
    return xLength(text);
  }
  if (unit === "words") {
    return text.match(WORD_RE)?.length ?? 0;
  }
  return [...text].length;
}

export const UNIT_WORDS: Record<Unit, string> = {
  x: "characters as X counts them",
  chars: "characters",
  words: "words",
};

const UNIT_SHORT: Record<Unit, string> = { x: "characters", chars: "characters", words: "words" };

export function limitLabel(part: Part): string {
  if (part.limit === null) {
    return "No limit";
  }
  const each = part.kind === "posts" ? " each" : "";
  const asX = part.unit === "x" ? " (an address counts as 23)" : "";
  return `${thousands(part.limit)} ${UNIT_SHORT[part.unit]}${each}${asX}`;
}

function partProblems(part: Part, value: unknown, label: string): string[] {
  if (typeof value !== "string" || !value.trim()) {
    return part.required ? [`${label} is empty.`] : [];
  }
  if (part.limit === null) {
    return [];
  }
  const length = count(value, part.unit);
  if (length > part.limit) {
    return [
      `${label} is ${thousands(length)} ${UNIT_WORDS[part.unit]}; the limit is ${thousands(part.limit)}.`,
    ];
  }
  return [];
}

// Everything that keeps these fields from being approved, in the server's words.
export function problems(format: Format, fields: Fields): string[] {
  const found: string[] = [];
  for (const part of format.parts) {
    const value = fields[part.key];
    if (part.kind === "posts") {
      const posts = (Array.isArray(value) ? (value as unknown[]) : []).filter(
        (p): p is string => typeof p === "string" && p.trim() !== "",
      );
      if (posts.length < format.min_posts) {
        found.push(`This ${format.name} needs at least ${format.min_posts} posts.`);
      }
      if (format.max_posts && posts.length > format.max_posts) {
        found.push(`This ${format.name} can have at most ${format.max_posts} posts.`);
      }
      posts.forEach((post, index) => found.push(...partProblems(part, post, `Post ${index + 1}`)));
    } else if (part.kind === "datetime") {
      if (part.required && !value) {
        found.push(`${part.name} is not set.`);
      }
    } else {
      found.push(...partProblems(part, value, `The ${part.name.toLowerCase()}`));
    }
  }
  return found;
}


export const PIECE_STATUS: Record<PieceStatus, string> = {
  draft: "Draft",
  approved: "Approved",
  published: "Published",
};
