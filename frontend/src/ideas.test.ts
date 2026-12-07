import { describe, expect, it } from "vitest";

import { type Idea, ideaToOpen } from "./ideas";

const on = (...ids: number[]) => ids.map((id) => ({ id }) as Idea);

describe("which Idea Deciding opens", () => {
  it("opens the one asked for when it is on Deciding", () => {
    expect(ideaToOpen(on(1, 2, 3), 2, 3)).toBe(2);
  });

  it("opens nothing when the one asked for is not on Deciding", () => {
    expect(ideaToOpen(on(1, 2), 9, 1)).toBeNull();
  });

  it("without one asked for, opens the one last worked on there, else the first", () => {
    expect(ideaToOpen(on(1, 2, 3), null, 3)).toBe(3);
    expect(ideaToOpen(on(1, 2, 3), null, 7)).toBe(1);
    expect(ideaToOpen(on(1, 2, 3), null, null)).toBe(1);
  });

  it("opens nothing when nothing is on Deciding", () => {
    expect(ideaToOpen([], null, 4)).toBeNull();
  });
});
