// The Content Workshop: the shapes the API answers with, and the calls.
// The server side is src/rudcon/api/workshop.py.

import { api } from "./api";
import type { ChannelKey } from "./screens";
import type { Idea } from "./ideas";

export type CoreStatus = "in_work" | "finished";

export interface CoreView {
  text: string;
  status: CoreStatus;
  revision: number;
  words: number;
  updated_at: string;
  finished_at: string | null;
}

export interface PieceView {
  id: number;
  idea_id: number;
  channel: ChannelKey;
  channel_name: string;
  format: string;
  format_name: string;
  status: "draft" | "approved" | "published";
  drafted: boolean;
  older_than_core_text: boolean;
  created_at: string;
}

export interface ChannelInfo {
  key: ChannelKey;
  name: string;
  formats: { key: string; name: string }[];
}

export interface WorkshopDetail {
  idea: Idea;
  core: CoreView;
  pieces: PieceView[];
  channels: ChannelInfo[];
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

export const sendToChannels = (ideaId: number, targets: { channel: string; format: string }[]) =>
  api<WorkshopDetail>(`/api/ideas/${ideaId}/pieces`, { method: "POST", body: { targets } });

export const withdrawPiece = (pieceId: number) => api<void>(`/api/pieces/${pieceId}`, { method: "DELETE" });

export const CORE_STATUS_LABELS: Record<CoreStatus, string> = {
  in_work: "In work",
  finished: "Finished",
};
