// The Preview's arithmetic: names, links, LinkedIn's cut and a Short's timing.

import { describe, expect, test } from "vitest";

import {
  clock,
  cueLines,
  initials,
  linkedInFold,
  markedStretches,
  overFrom,
  spokenSeconds,
  withLinks,
} from "./preview";

describe("the name a Piece is shown under", () => {
  test.each([
    ["Rudolf Römisch", "RR"],
    ["ada lovelace byron", "AB"],
    ["Cher", "C"],
    ["", "Y"],
    ["   ", "Y"],
  ])("%j gives %s", (name, expected) => {
    expect(initials(name)).toBe(expected);
  });
});

describe("web addresses shown as links", () => {
  test("an address between words is cut out of the text", () => {
    expect(withLinks("Read example.com today")).toEqual([
      { text: "Read ", link: false },
      { text: "example.com", link: true },
      { text: " today", link: false },
    ]);
  });

  test("a text without addresses is one plain stretch", () => {
    expect(withLinks("No links here.")).toEqual([{ text: "No links here.", link: false }]);
  });
});

describe("where LinkedIn cuts a post", () => {
  test("a short post is shown whole", () => {
    expect(linkedInFold("One line.\nTwo lines.")).toEqual({ shown: "One line.\nTwo lines.", more: false });
  });

  test("after three lines comes see more", () => {
    const fold = linkedInFold("One.\nTwo.\nThree.\nFour.");
    expect(fold).toEqual({ shown: "One.\nTwo.\nThree.", more: true });
  });

  test("a long first line is cut at the last space before 210 characters", () => {
    const text = "word ".repeat(60).trim();
    const fold = linkedInFold(text);
    expect(fold.more).toBe(true);
    expect(fold.shown.length).toBeLessThanOrEqual(210);
    expect(fold.shown.endsWith("word")).toBe(true);
  });

  test("trailing blank lines do not count as more", () => {
    expect(linkedInFold("Short.\n\n").more).toBe(false);
  });
});

describe("how long a Short takes to say", () => {
  test("150 words take a minute", () => {
    expect(spokenSeconds("word ".repeat(150))).toBe(60);
    expect(spokenSeconds("")).toBe(0);
  });

  test("clock times", () => {
    expect([clock(0), clock(3.4), clock(65), clock(-2)]).toEqual(["0:00", "0:03", "1:05", "0:00"]);
  });

  test("the hook comes first, then each sentence of the script with when it starts", () => {
    const lines = cueLines(
      "Your agent can leak your data.",
      "Three things meet. " + "word ".repeat(10).trim() + ".\nRemove one!",
    );
    expect(lines.map((line) => line.text)).toEqual([
      "Your agent can leak your data.",
      "Three things meet.",
      "word ".repeat(10).trim() + ".",
      "Remove one!",
    ]);
    // 6 words of hook, then 3, then 10: at 150 words a minute.
    expect(lines.map((line) => line.at)).toEqual(["0:00", "0:02", "0:04", "0:08"]);
  });

  test("no hook: the script starts at once", () => {
    expect(cueLines("", "Only this.")).toEqual([{ at: "0:00", text: "Only this." }]);
  });
});

describe("the part of a text over its limit", () => {
  test("a text that fits has nothing over", () => {
    expect(overFrom("Short enough.", 280, "x")).toBeNull();
    expect(overFrom("Anything", null, "chars")).toBeNull();
  });

  test("characters past the limit are over, counted as the platform counts", () => {
    expect(overFrom("abcdef", 4, "chars")).toBe(4);
    // An emoji counts 2 on X, and is one character of two code units in JavaScript.
    expect(overFrom("ab😀cd", 3, "x")).toBe(2);
    // An address counts 23 on X however long it is.
    const text = `${"a".repeat(250)} https://example.com/a/very/long/path ${"b".repeat(20)}`;
    expect(overFrom(text, 280, "x")).toBe(text.length - 15); // the sixth b
  });

  test("for a script counted in words, the first word past the limit is over", () => {
    expect(overFrom("one two three four", 2, "words")).toBe(8);
  });

  test("marks cut a text into stretches, each knowing which marks apply to it", () => {
    expect(markedStretches("abcdef", [{ from: 2, kind: "folded" }, { from: 4, kind: "over" }])).toEqual([
      { text: "ab", kinds: [] },
      { text: "cd", kinds: ["folded"] },
      { text: "ef", kinds: ["folded", "over"] },
    ]);
    expect(markedStretches("abc", [{ from: null, kind: "over" }])).toEqual([{ text: "abc", kinds: [] }]);
  });
});
