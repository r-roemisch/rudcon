// The Judge: the shapes the API answers with, and the calls.
// The server side is src/rudcon/api/judge.py and src/rudcon/judge/.

import { api } from "./api";

export interface Criterion {
  key: string;
  name: string;
  applies_to: "idea" | "text" | "piece";
  question: string;
  levels: string[];
  kind: "level" | "percent";
  needs_sources: boolean;
  own: boolean;
}

export interface CriteriaPage {
  idea: Criterion[];
  text: Criterion[];
  ai_written: Criterion;
  ticked: { idea: string[]; text: string[] };
}

export interface SecondOpinion {
  // null: the Model found the material not enough to judge; its reason says what is missing.
  level?: number | null;
  percent?: number | null;
  reason: string;
  model: string;
  at: string;
}

export const opinionValue = (opinion: SecondOpinion, percent: boolean): string => {
  const value = percent ? opinion.percent : opinion.level;
  if (value === null || value === undefined) return "not enough to judge";
  return percent ? `${value}%` : `level ${value}`;
};

export interface CriterionResult {
  key: string;
  name: string;
  kind: "level" | "percent";
  question: string;
  levels: string[];
  // A level from 1 to 5, possibly between two levels; or a percentage.
  level: number | null;
  percent: number | null;
  confidence: number | null;
  sure: boolean | null;
  probabilities: Record<string, number>;
  refused: boolean;
  second_opinion: SecondOpinion | null;
  correction: number | null;
}

export interface Verdict {
  id: number;
  target: "idea" | "core_text" | "piece";
  target_id: number;
  model: string;
  created_at: string;
  judged: string;
  shown: { past_core_texts?: string[]; best_pieces?: string[]; web_sources?: string[]; voice_guide?: boolean };
  results: CriterionResult[];
}

export const readCriteria = () => api<CriteriaPage>("/api/criteria");

export const addCriterion = (appliesTo: "idea" | "text", name: string, sentence: string) =>
  api<CriteriaPage>("/api/criteria", { method: "POST", body: { applies_to: appliesTo, name, sentence } });

export const removeCriterion = (key: string) => api<void>(`/api/criteria/${key}`, { method: "DELETE" });

export const judgeIdea = (ideaId: number, criteria: string[]) =>
  api<Verdict>(`/api/ideas/${ideaId}/judge`, { method: "POST", body: { criteria } });

export const ideaVerdicts = (ideaId: number) => api<Verdict[]>(`/api/ideas/${ideaId}/verdicts`);

export const judgeCoreText = (ideaId: number, criteria: string[]) =>
  api<Verdict>(`/api/ideas/${ideaId}/core-text/judge`, { method: "POST", body: { criteria } });

export const coreTextVerdicts = (ideaId: number) => api<Verdict[]>(`/api/ideas/${ideaId}/core-text/verdicts`);

export const askSecondOpinion = (verdictId: number, criterion: string) =>
  api<Verdict>(`/api/verdicts/${verdictId}/second-opinion`, { method: "POST", body: { criterion } });

export const correctVerdict = (verdictId: number, criterion: string, value: number | null) =>
  api<Verdict>(`/api/verdicts/${verdictId}/correction`, { method: "PUT", body: { criterion, value } });

export const MODEL_NAMES: Record<string, string> = {
  "typesafe/jev-1.14": "Jev 1.14",
  "openai/gpt-6-luna-decisions": "GPT-6 Luna Decisions",
};

export const AI_WRITTEN_LIMITS =
  "A reading of style, not proof of authorship; short texts give it little to go on. No published accuracy was found for either decision Model on this task.";

export const JUDGE_LIMITS =
  "A Verdict advises and never blocks anything. Decision Models are weakest on open-ended judgments with nothing to compare against, which is why each Criterion has written levels and the Judge is shown evidence.";
