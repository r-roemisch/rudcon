// The Models page: the shapes the API answers with, and the calls.
// The server side is src/rudcon/api/models.py.

import { api } from "./api";

export type ModelKind = "language" | "decision" | "embedding";

export interface CheckResult {
  ok: boolean;
  message: string;
  at: string;
}

export interface ModelEntry {
  id: string;
  name: string;
  maker: string;
  kind: ModelKind;
  tier: "small" | "mid" | "strong";
  price_in: number;
  price_out: number;
  temperature: boolean;
  note: string;
  check: CheckResult | null;
}

export interface Usage {
  calls: number;
  input_tokens: number;
  output_tokens: number;
  cost_usd: number;
}

export interface TaskRow {
  key: string;
  name: string;
  kind: ModelKind;
  what: string;
  step: number;
  model: string;
  default_model: string;
  temperature: number | null;
  max_tokens: number | null;
  usage: Usage;
}

export interface Spending {
  month: string;
  total_usd: number;
  cap_usd: number;
  calls: number;
  calls_without_cost: number;
  reached: boolean;
}

export interface ModelsPageData {
  key_set: boolean;
  spending: Spending;
  tasks: TaskRow[];
  other_usage: (Usage & { task: string })[];
  catalogue: ModelEntry[];
}

export const getModelsPage = () => api<ModelsPageData>("/api/models");

export const changeTask = (
  key: string,
  change: { model?: string; temperature?: number; clear_temperature?: boolean; max_tokens?: number },
) => api<unknown>(`/api/models/tasks/${key}`, { method: "PATCH", body: change });

export const changeCap = (capUsd: number) =>
  api<Spending>("/api/spending/cap", { method: "PUT", body: { cap_usd: capUsd } });

export const checkModels = (models?: string[]) =>
  api<({ model: string } & CheckResult)[]>("/api/models/check", {
    method: "POST",
    body: models ? { models } : {},
  });

// Words for money and models.

export function usd(value: number): string {
  if (value === 0) {
    return "$0.00";
  }
  if (value < 0.01) {
    return `$${value.toFixed(4)}`;
  }
  return `$${value.toFixed(2)}`;
}

export function priceLabel(model: ModelEntry): string {
  // Two decimals, or three where the price has them: $0.10, $0.825, $2.00.
  const perMillion = (value: number) => {
    const three = value.toFixed(3);
    return `$${three.endsWith("0") ? value.toFixed(2) : three}`;
  };
  if (model.kind === "language") {
    return `${perMillion(model.price_in)} in, ${perMillion(model.price_out)} out`;
  }
  return `${perMillion(model.price_in)} in`;
}

export const KIND_LABELS: Record<ModelKind, string> = {
  language: "Writes",
  decision: "Decides",
  embedding: "Search by meaning",
};
