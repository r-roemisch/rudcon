// Ideas: the shapes the API answers with, and the calls.
// The server side is src/rudcon/api/ideas.py.

import { api } from "./api";

export type IdeaStatus = "open" | "closed" | "discarded";

export interface IdeaLink {
  url: string;
  title: string;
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
  created_at: string;
  updated_at: string;
}

export interface IdeaList {
  ideas: Idea[];
  counts: Record<IdeaStatus, number>;
}

export const listIdeas = (status: IdeaStatus, subjectId: number | null) =>
  api<IdeaList>(
    `/api/ideas?${new URLSearchParams({
      status,
      ...(subjectId === null ? {} : { subject_id: String(subjectId) }),
    })}`,
  );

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
