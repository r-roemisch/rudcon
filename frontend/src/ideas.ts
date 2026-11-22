// Ideas: the shapes the API answers with, and the calls.
// The server side is src/rudcon/api/ideas.py.

import { api } from "./api";

export type IdeaStatus = "open" | "closed" | "discarded";

export interface IdeaLink {
  url: string;
  title: string;
}

// The answer to "Has it been done?" on Deciding: the searches, a few sentences, the pages.
export interface DoneCheck {
  searches: string[];
  summary: string;
  links: IdeaLink[];
  model: string;
  at: string;
}

export interface Idea {
  id: number;
  title: string;
  note: string;
  subject_id: number | null;
  status: IdeaStatus;
  links: IdeaLink[];
  // The Core text's status, or null when the Idea has none yet.
  core_text: "in_work" | "finished" | null;
  // Since when the Idea is on Deciding; null while it is on Ideas.
  deciding_since: string | null;
  judged: boolean;
  done_check: DoneCheck | null;
  created_at: string;
  updated_at: string;
}

// An open Idea without a Core text is on Ideas ("new") or on Deciding.
export type Stage = "new" | "deciding";

export interface IdeaList {
  ideas: Idea[];
  counts: Record<IdeaStatus | Stage, number>;
}

// On Ideas, the Open list holds the open Ideas not yet being decided on: `stage` "new".
export const listIdeas = (status: IdeaStatus, subjectId: number | null, stage: Stage | null = null) =>
  api<IdeaList>(
    `/api/ideas?${new URLSearchParams({
      status,
      ...(subjectId === null ? {} : { subject_id: String(subjectId) }),
      ...(stage === null ? {} : { stage }),
    })}`,
  );

export const readIdea = (id: number) => api<Idea>(`/api/ideas/${id}`);

export const decideOn = (id: number) => api<Idea>(`/api/ideas/${id}/decide`, { method: "POST" });

export const later = (id: number) => api<Idea>(`/api/ideas/${id}/later`, { method: "POST" });

export const drop = (id: number, reason: string) =>
  api<Idea>(`/api/ideas/${id}/drop`, { method: "POST", body: { reason } });

export interface DoneCheckPage {
  plan: { searches: string[]; per_search_usd: number; summary_usd: number };
  answer: DoneCheck | null;
}

export const readDoneCheck = (id: number) => api<DoneCheckPage>(`/api/ideas/${id}/done-check`);

export const runDoneCheck = (id: number, searches: string[]) =>
  api<DoneCheck>(`/api/ideas/${id}/done-check`, { method: "POST", body: { searches } });

export const MAX_LINKS = 10;

// Which Idea Deciding opens: the one asked for, else the one last worked on there, else the
// first on it. Null when nothing is on Deciding.
export function ideaToOpen(onDeciding: Idea[], asked: number | null, last: number | null): number | null {
  const there = (id: number | null) => id !== null && onDeciding.some((idea) => idea.id === id);
  if (there(asked)) return asked;
  if (asked === null && there(last)) return last;
  return asked === null ? (onDeciding[0]?.id ?? null) : null;
}

export const captureIdea = (title: string, subjectId: number | null) =>
  api<Idea>("/api/ideas", { method: "POST", body: { title, subject_id: subjectId } });

export const changeIdea = (
  id: number,
  change: {
    title?: string;
    note?: string;
    subject_id?: number | null;
    links?: IdeaLink[];
    status?: IdeaStatus;
  },
) => api<Idea>(`/api/ideas/${id}`, { method: "PATCH", body: change });

export const deleteIdea = (id: number) => api<void>(`/api/ideas/${id}`, { method: "DELETE" });

export const STATUS_LABELS: Record<IdeaStatus, string> = {
  open: "Open",
  closed: "Closed",
  discarded: "Discarded",
};
