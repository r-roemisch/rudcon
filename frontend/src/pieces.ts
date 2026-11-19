// Pieces and the Channel pages: the shapes the API answers with, the calls, and the length
// counting. The server side is src/rudcon/api/pieces.py and src/rudcon/lengths.py; the
// counting here mirrors lengths.py exactly, so the counters on screen agree with the check
// that decides whether a Piece can be approved.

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
  // A Model is drafting or redrafting it right now, asked from this or another screen.
  drafting: boolean;
  fields: Fields;
  problems: string[];
  revision: number;
  older_than_core_text: boolean;
  drafted_by: string | null;
  drafted_by_name: string;
  redraft_notes: { note: string; at: string }[];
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

// Waits for the Model: a draft takes some seconds.
// Where this browser keeps a Piece's edits until the server has them (useAutosave).
export const pieceBackupKey = (id: number) => `rudcon-piece-${id}`;

export const draftPiece = (id: number, note = "") =>
  api<Piece>(`/api/pieces/${id}/draft`, { method: "POST", body: { note } });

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

const X_URL_LENGTH = 23;
const URL_RE = /https?:\/\/\S+/gi;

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

// Length as X counts it: an address is 23, most characters 1, emoji and CJK 2.
export function xLength(text: string): number {
  let total = 0;
  let position = 0;
  for (const match of text.matchAll(URL_RE)) {
    total += weighted(text.slice(position, match.index)) + X_URL_LENGTH;
    position = match.index + match[0].length;
  }
  return total + weighted(text.slice(position));
}

export function count(text: string, unit: Unit): number {
  if (unit === "x") {
    return xLength(text);
  }
  if (unit === "words") {
    return text.split(/\s+/).filter(Boolean).length;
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
  return `${part.limit.toLocaleString()} ${UNIT_SHORT[part.unit]}${each}${asX}`;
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
      `${label} is ${length.toLocaleString()} ${UNIT_WORDS[part.unit]}; the limit is ${part.limit.toLocaleString()}.`,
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
      const posts = (Array.isArray(value) ? value : []).filter((p) => p.trim());
      if (posts.length < format.min_posts) {
        found.push(`A ${format.name} needs at least ${format.min_posts} posts.`);
      }
      if (format.max_posts && posts.length > format.max_posts) {
        found.push(`A ${format.name} can have at most ${format.max_posts} posts.`);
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

// The Piece as plain text, for copying it whole: as rudcon.pieces.render writes it.
export function asText(format: Format, fields: Fields): string {
  const shown: [string, string][] = [];
  for (const part of format.parts) {
    const value = fields[part.key];
    const text = Array.isArray(value)
      ? value.filter((p) => p.trim()).join("\n\n")
      : typeof value === "string"
        ? value.trim()
        : "";
    if (text) {
      shown.push([part.name, text]);
    }
  }
  if (format.parts.length === 1) {
    return shown[0]?.[1] ?? "";
  }
  return shown.map(([name, text]) => `${name}:\n${text}`).join("\n\n");
}

export const PIECE_STATUS: Record<PieceStatus, string> = {
  draft: "Draft",
  approved: "Approved",
  published: "Published",
};
