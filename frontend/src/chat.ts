// The chat beside the Core text: the shapes the API answers with, and the calls.
// The server side is src/rudcon/api/chat.py and src/rudcon/chat/.

import { api } from "./api";
import type { Thumb } from "./feedback";

export interface Source {
  id: string;
  kind: "document" | "piece" | "core_text" | "web";
  title: string;
  where: string;
  document_id: number | null;
  idea_id: number | null;
  url: string;
  origin: string;
  text: string;
}

export interface ChatMessage {
  id: number;
  role: "author" | "model";
  text: string;
  model: string;
  model_name: string;
  status: "done" | "working" | "waiting" | "interrupted" | "failed";
  // What each Tool used did, one line each. While the answer is being written this grows.
  trail: string[];
  // While the answer is being written: the Tool in use right now, by its name, and the
  // answer as far as it has come. Both are empty at any other time.
  doing: string;
  partial: string;
  sources: Source[];
  inserts: { label: string; text: string }[];
  search_plan: { searches?: string[]; estimated_usd?: number };
  error: string;
  thumb: Thumb | null;
  created_at: string;
}

export interface Conversation {
  messages: ChatMessage[];
  tools: { key: string; name: string; on: boolean }[];
  models: { id: string; name: string; maker: string }[];
  // Council seats, to address one of them: id "seat:N".
  seats: { id: string; name: string }[];
  default_model: string;
}

export const readChat = (ideaId: number) => api<Conversation>(`/api/ideas/${ideaId}/chat`);

export const sendChat = (ideaId: number, text: string, model: string, tools: string[], selection: string) =>
  api<Conversation>(`/api/ideas/${ideaId}/chat`, { method: "POST", body: { text, model, tools, selection } });

export const confirmSearch = (messageId: number, searches: string[] | null) =>
  api<Conversation>(`/api/chat/${messageId}/search`, { method: "POST", body: { searches } });

export const resumeAnswer = (messageId: number) =>
  api<Conversation>(`/api/chat/${messageId}/resume`, { method: "POST" });

export const discardAnswer = (messageId: number) => api<Conversation>(`/api/chat/${messageId}`, { method: "DELETE" });

export const readToolDefaults = () => api<{ defaults: Record<string, boolean> }>("/api/settings/tools");

export const saveToolDefaults = (defaults: Record<string, boolean>) =>
  api<{ defaults: Record<string, boolean> }>("/api/settings/tools", { method: "PUT", body: { defaults } });

// The three shortcut buttons (docs/SPEC.md, section 6.4) post these requests.
export const SHORTCUTS = {
  outline:
    "Propose an outline for my Core text: its parts in order, each with one line on what it says. Point out what is missing for the reader.",
  critique:
    "Critique my Core text: what is weak, boring or unclear, and what would make it more valuable for the reader. Be specific and quote the lines you mean.",
  tighten:
    "Tighten the passage I selected: keep its meaning and my voice, make it shorter and sharper. Give the tightened version to insert.",
};
