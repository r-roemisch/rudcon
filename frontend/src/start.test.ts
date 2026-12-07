import { describe, expect, it } from "vitest";

import { continueTo, type Longest } from "./start";

const idea: Longest = {
  kind: "decide",
  idea_id: 7,
  idea_title: "Explain jailbreaks",
  piece_id: null,
  channel: null,
  format_name: null,
  since: "2026-11-20T09:00:00Z",
};

describe("continueTo", () => {
  it("leads straight to the Idea or Piece waiting longest", () => {
    expect(continueTo(idea)).toBe("/deciding/7");
    expect(continueTo({ ...idea, kind: "write" })).toBe("/workshop/7");
    expect(continueTo({ ...idea, kind: "look_at" })).toBe("/ideas#idea-7");
    expect(continueTo({ ...idea, kind: "hand_off", piece_id: 12, channel: "x", format_name: "X post" })).toBe(
      "/channels/x/pieces/12",
    );
  });
});
