// Suggestions (on Inspiration) and Sharpen (on Deciding): the shapes the API answers with,
// and the calls.
// The server side is src/rudcon/api/suggest.py and src/rudcon/suggest/.

import { api } from "./api";
import type { Thumb } from "./feedback";

// At most this many web searches at once (src/rudcon/chat/tools.py).
export const MAX_SEARCHES = 3;

export interface RestsOn {
  kind: "web" | "document" | "piece" | "core_text" | "idea";
  title: string;
  url: string;
  document_id: number | null;
  idea_id: number | null;
  where: string;
}

export interface Suggestion {
  id: number;
  kind: "suggest" | "sharpen";
  title: string;
  note: string;
  reason: string;
  rests_on: RestsOn[];
  subject_id: number | null;
  status: "new" | "accepted" | "dismissed" | "set_aside";
  idea_id: number | null;
  // The run that found it, and when; null for a Sharpen variant.
  run_id: number | null;
  run_at: string | null;
  thumb: Thumb | null;
}

export interface SuggestionGroup {
  runId: number | null;
  at: string | null;
  suggestions: Suggestion[];
}

// Suggestions in groups, one per run, the newest run first; the order within a group is kept.
export function groupByRun(suggestions: Suggestion[]): SuggestionGroup[] {
  const groups: SuggestionGroup[] = [];
  for (const item of suggestions) {
    let group = groups.find((g) => g.runId === item.run_id);
    if (!group) {
      group = { runId: item.run_id, at: item.run_at, suggestions: [] };
      groups.push(group);
    }
    group.suggestions.push(item);
  }
  return groups.sort((a, b) => (b.runId ?? 0) - (a.runId ?? 0));
}

export interface SuggestionsPage {
  run: {
    id: number;
    status: "working" | "waiting" | "done" | "failed" | "interrupted";
    trail: string[];
    search_plan: { searches?: string[]; estimated_usd?: number };
    error: string;
  } | null;
  suggestions: Suggestion[];
  tools: { key: string; name: string; on: boolean }[];
}

export const readSuggestions = () => api<SuggestionsPage>("/api/suggestions");

export const startRun = (subjects: number[], tools: string[]) =>
  api<SuggestionsPage>("/api/suggestions/run", { method: "POST", body: { subjects, tools } });

export const confirmRunSearch = (runId: number, searches: string[] | null) =>
  api<SuggestionsPage>(`/api/suggestions/runs/${runId}/search`, { method: "POST", body: { searches } });

export const resumeRun = (runId: number) =>
  api<SuggestionsPage>(`/api/suggestions/runs/${runId}/resume`, { method: "POST" });

export const discardRun = (runId: number) => api<SuggestionsPage>(`/api/suggestions/runs/${runId}`, { method: "DELETE" });

export const setAsideRun = (runId: number) =>
  api<SuggestionsPage>(`/api/suggestions/runs/${runId}/set-aside`, { method: "POST" });

export const acceptSuggestion = (id: number) =>
  api<{ idea_id: number }>(`/api/suggestions/${id}/accept`, { method: "POST" });

export const dismissSuggestion = (id: number) => api<void>(`/api/suggestions/${id}/dismiss`, { method: "POST" });

export const readVariants = (ideaId: number) => api<Suggestion[]>(`/api/ideas/${ideaId}/sharpen`);

export const sharpenIdea = (ideaId: number) => api<Suggestion[]>(`/api/ideas/${ideaId}/sharpen`, { method: "POST" });
