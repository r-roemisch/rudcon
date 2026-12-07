// Lessons and calibration: the shapes the API answers with, and the calls.
// The server side is src/rudcon/api/lessons.py, src/rudcon/lessons.py and
// src/rudcon/judge/calibration.py.

import { api } from "./api";

export interface Lesson {
  id: number;
  place: string;
  place_name: string;
  text: string;
  status: "proposed" | "on" | "off";
  rests_on: number[];
}

export interface Proposal {
  model: string;
  model_name: string;
  kind: "level" | "percent";
  current: number;
  proposed: number;
  corrections: number;
  right: number;
}

export interface LessonsPage {
  lessons: Lesson[];
  since_review: Record<string, number>;
  calibration: Proposal[];
}

export const readLessons = () => api<LessonsPage>("/api/lessons");

export const reviewFeedback = () => api<LessonsPage>("/api/lessons/review", { method: "POST" });

export const switchLesson = (id: number, status: "on" | "off" | "discarded") =>
  api<LessonsPage>(`/api/lessons/${id}`, { method: "PUT", body: { status } });

export const lessonFeedback = (id: number) =>
  api<{ id: number; kind: string; what: string }[]>(`/api/lessons/${id}/feedback`);

export const acceptLine = (p: Proposal) =>
  api<LessonsPage>("/api/calibration/accept", { method: "POST", body: { model: p.model, kind: p.kind, value: p.proposed } });

export const declineLine = (p: Proposal) =>
  api<LessonsPage>("/api/calibration/decline", { method: "POST", body: { model: p.model, kind: p.kind, value: p.proposed } });
