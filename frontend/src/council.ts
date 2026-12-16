// The Council: the shapes the API answers with, and the calls.
// The server side is src/rudcon/api/council.py and src/rudcon/council/.

import { api } from "./api";
import type { Thumb } from "./feedback";

export interface Seat {
  seat: number;
  name: string;
  stance: string;
  model: string;
  chair: boolean;
  model_name: string;
  maker: string;
  // The Model the seat had, when the catalogue no longer lists it.
  gone?: string;
  strong_model?: string;
  strong_model_name?: string;
}

export interface Said {
  seat: number;
  name: string;
  model: string;
  model_name: string;
  text: string;
  status: "done" | "failed";
  error: string;
  thumb?: Thumb | null;
}

export interface Round {
  id: number;
  question: string;
  seats: { seat: number; name: string; stance: string; chair: boolean; model: string }[];
  strong: boolean;
  status: "opinions" | "ready" | "discussing" | "done" | "interrupted";
  opinions: Said[];
  replies: Said[];
  summary: {
    name?: string;
    model_name?: string;
    status?: "done" | "failed";
    error?: string;
    agreements?: string[];
    disagreements?: string[];
    proposals?: { label: string; text: string }[];
  };
  created_at: string;
}

export interface Estimate {
  opinions_usd: number;
  discussion_usd: number;
}

export interface CouncilPage {
  rounds: Round[];
  seats: Seat[];
  estimate: Estimate;
}

export interface SeatsPage {
  seats: Seat[];
  models: { id: string; name: string; maker: string; tier: string }[];
}

export const readCouncil = (ideaId: number) => api<CouncilPage>(`/api/ideas/${ideaId}/council`);

export const estimateRound = (ideaId: number, seats: number[], strong: boolean) =>
  api<Estimate>(`/api/ideas/${ideaId}/council/estimate`, { method: "POST", body: { seats, strong } });

export const askCouncil = (ideaId: number, question: string, seats: number[], strong: boolean) =>
  api<CouncilPage>(`/api/ideas/${ideaId}/council`, { method: "POST", body: { question, seats, strong } });

export const letThemDiscuss = (roundId: number) => api<CouncilPage>(`/api/council/${roundId}/discuss`, { method: "POST" });

export const retrySeat = (roundId: number, seat: number) =>
  api<CouncilPage>(`/api/council/${roundId}/seats/${seat}/retry`, { method: "POST" });

export const retrySummary = (roundId: number) =>
  api<CouncilPage>(`/api/council/${roundId}/summary/retry`, { method: "POST" });

export const resumeRound = (roundId: number) => api<CouncilPage>(`/api/council/${roundId}/resume`, { method: "POST" });

export const discardRound = (roundId: number) => api<CouncilPage>(`/api/council/${roundId}`, { method: "DELETE" });

export const readSeats = () => api<SeatsPage>("/api/council/seats");

export const saveSeats = (seats: Partial<Seat>[]) => api<SeatsPage>("/api/council/seats", { method: "PUT", body: { seats } });

export function usd(value: number): string {
  return value < 0.01 ? "under a cent" : `about $${value.toFixed(2)}`;
}

// Who made a Model, read from the first part of its id ("anthropic/claude-…"), for a seat's
// line in a round. A maker not listed here is shown as its id names it.
const MAKERS: Record<string, string> = {
  anthropic: "Anthropic",
  openai: "OpenAI",
  google: "Google",
  deepseek: "DeepSeek",
  qwen: "Alibaba",
  moonshotai: "Moonshot AI",
  mistralai: "Mistral AI",
  "x-ai": "xAI",
  "meta-llama": "Meta",
};

export function makerOf(model: string): string {
  const slug = model.includes("/") ? (model.split("/")[0] ?? "") : "";
  return MAKERS[slug] ?? slug;
}

// The letter on a seat's face: the first letter of its stance's name, past a leading "The".
export function seatLetter(name: string): string {
  const word = name.trim().replace(/^the\s+/i, "");
  return (word[0] ?? "?").toUpperCase();
}

// A member's answer in one line: its first sentence, without Markdown marks.
export function verdictLine(text: string): string {
  const plain = text
    .replace(/^[\s>#*_-]+/gm, "")
    .replace(/[*_`]+/g, "")
    .replace(/\s+/g, " ")
    .trim();
  const end = plain.search(/[.!?](\s|$)/);
  return end >= 0 ? plain.slice(0, end + 1) : plain;
}
