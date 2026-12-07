// How a Model's words are read into blocks for the chat and the Council (words.ts).

import { describe, expect, test } from "vitest";

import { blocks, boldParts } from "./words";

describe("a Model's words", () => {
  test("a numbered list stays numbered, from its own first number", () => {
    expect(blocks("Three steps:\n1. Read\n2. Cut\n3. Send")).toEqual([
      { kind: "paragraph", lines: ["Three steps:"] },
      { kind: "numbered", items: ["Read", "Cut", "Send"], start: 1 },
    ]);
    expect(blocks("4) Then this")).toEqual([{ kind: "numbered", items: ["Then this"], start: 4 }]);
  });

  test("a heading is a heading, without its marks", () => {
    expect(blocks("## What to change\nThe opening.")).toEqual([
      { kind: "heading", text: "What to change" },
      { kind: "paragraph", lines: ["The opening."] },
    ]);
    expect(blocks("### Closed heading ###")).toEqual([{ kind: "heading", text: "Closed heading" }]);
  });

  test("bullets, and an indented line that goes on with its item", () => {
    expect(blocks("- one\n  still one\n* two\n• three")).toEqual([
      { kind: "bullets", items: ["one still one", "two", "three"] },
    ]);
  });

  test("a bulleted and a numbered list next to each other stay apart", () => {
    expect(blocks("- a\n1. b").map((b) => b.kind)).toEqual(["bullets", "numbered"]);
  });

  test("blank lines separate paragraphs, single line breaks stay in one", () => {
    expect(blocks("One\ntwo\n\n\nThree")).toEqual([
      { kind: "paragraph", lines: ["One", "two"] },
      { kind: "paragraph", lines: ["Three"] },
    ]);
  });

  test("a year at the start of a line is not a list", () => {
    expect(blocks("2026 was the year agents went to work.")[0]?.kind).toBe("paragraph");
  });

  test("**bold** and nothing else", () => {
    expect(boldParts("A **strong** claim and <b>tags</b>")).toEqual([
      ["A ", false],
      ["strong", true],
      [" claim and <b>tags</b>", false],
    ]);
  });
});
