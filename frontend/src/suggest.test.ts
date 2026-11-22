import { describe, expect, it } from "vitest";

import { groupByRun, type Suggestion } from "./suggest";

const item = (id: number, runId: number | null, at: string | null = null): Suggestion => ({
  id,
  kind: "suggest",
  title: `Suggestion ${id}`,
  note: "",
  reason: "",
  rests_on: [],
  subject_id: null,
  status: "new",
  idea_id: null,
  run_id: runId,
  run_at: at,
  thumb: null,
});

describe("Suggestions on Inspiration are grouped by the run that found them", () => {
  it("puts the newest run first and keeps the order within a group", () => {
    const groups = groupByRun([item(5, 2, "b"), item(1, 1, "a"), item(4, 2, "b"), item(2, 1, "a")]);
    expect(groups.map((g) => g.runId)).toEqual([2, 1]);
    const [newer, older] = groups;
    expect(newer?.suggestions.map((s) => s.id)).toEqual([5, 4]);
    expect(older).toMatchObject({ at: "a" });
    expect(older?.suggestions.map((s) => s.id)).toEqual([1, 2]);
  });

  it("gives nothing for no Suggestions", () => {
    expect(groupByRun([])).toEqual([]);
  });
});
