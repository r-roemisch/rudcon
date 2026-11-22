// The Content Workshop: the shapes the API answers with, and the calls.
// The server side is src/rudcon/api/workshop.py.

import { api } from "./api";
import type { ChannelKey } from "./screens";
import type { Idea } from "./ideas";
import type { Piece } from "./pieces";

export type CoreStatus = "in_work" | "finished";

export interface CoreView {
  text: string;
  status: CoreStatus;
  revision: number;
  words: number;
  updated_at: string;
  finished_at: string | null;
}

export interface ChannelInfo {
  key: ChannelKey;
  name: string;
  formats: { key: string; name: string }[];
}

export interface WorkshopDetail {
  idea: Idea;
  core: CoreView;
  pieces: Piece[];
  channels: ChannelInfo[];
  // The Formats ticked at the last Send, which come ticked again.
  last_sent: { channel: string; format: string }[];
}

export interface WorkshopRow {
  idea_id: number;
  title: string;
  subject_id: number | null;
  status: CoreStatus;
  words: number;
  updated_at: string;
  pieces: number;
}

export const listWorkshop = () => api<WorkshopRow[]>("/api/workshop");

export const startCoreText = (ideaId: number) =>
  api<WorkshopDetail>(`/api/ideas/${ideaId}/core-text`, { method: "POST" });

export const readCoreText = (ideaId: number) => api<WorkshopDetail>(`/api/ideas/${ideaId}/core-text`);

export const saveCoreText = (ideaId: number, text: string, baseRevision: number) =>
  api<{ revision: number; words: number; updated_at: string }>(`/api/ideas/${ideaId}/core-text`, {
    method: "PUT",
    body: { text, base_revision: baseRevision },
  });

export const finishCoreText = (ideaId: number) =>
  api<WorkshopDetail>(`/api/ideas/${ideaId}/core-text/finish`, { method: "POST" });

// The server drafts the new Pieces right away, several at a time, while the Author goes on.
export const sendToChannels = (ideaId: number, targets: { channel: string; format: string }[]) =>
  api<WorkshopDetail>(`/api/ideas/${ideaId}/pieces`, { method: "POST", body: { targets, draft: true } });

export const CORE_STATUS_LABELS: Record<CoreStatus, string> = {
  in_work: "In work",
  finished: "Finished",
};
