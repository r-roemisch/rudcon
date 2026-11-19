// Feedback: thumbs, and the counts per Model and per Council seat.
// The server side is src/rudcon/api/feedback.py and src/rudcon/feedback.py.

import { api } from "./api";

export type ThumbTarget = "suggestion" | "chat_message" | "council_round" | "piece";

export interface Thumb {
  up: boolean;
  reason: string;
}

export const giveThumb = (target: ThumbTarget, targetId: number, sub: string, up: boolean | null, reason = "") =>
  api<{ thumb: Thumb | null }>("/api/feedback/thumbs", {
    method: "PUT",
    body: { target, target_id: targetId, sub, up, reason },
  });

export interface Rated {
  up: number;
  down: number;
}

export const readThumbsByModel = () =>
  api<{ models: (Rated & { model: string; name: string })[]; seats: (Rated & { seat: string })[] }>(
    "/api/feedback/models",
  );

export const readFeedbackCounts = () =>
  api<{ all: Record<string, number>; since_review: Record<string, number> }>("/api/feedback/counts");
