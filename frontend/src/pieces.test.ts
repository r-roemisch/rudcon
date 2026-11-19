// How long a Piece is, and what keeps it from approval, from the cases the server shares:
// tests/length_cases.json is read here and by tests/test_lengths.py, so the screens and the
// server count alike.

import { afterAll, beforeAll, describe, expect, test, vi } from "vitest";

import cases from "../../tests/length_cases.json";
import { count, type Fields, type Format, problems, type Unit } from "./pieces";

// {"repeat": s, "times": n} stands for s repeated n times.
function expand(value: unknown): unknown {
  if (Array.isArray(value)) {
    return value.map(expand);
  }
  if (value !== null && typeof value === "object" && "repeat" in value && "times" in value) {
    return String(value.repeat).repeat(Number(value.times));
  }
  return value;
}

const formats = cases.formats as Record<string, Omit<Format, "rules" | "default_rules">>;

describe("counting, as the server counts", () => {
  test.each(cases.count)("$why", ({ text, unit, length }) => {
    expect(count(expand(text) as string, unit as Unit)).toBe(length);
  });
});

describe("what keeps a Piece from approval, in the server's words", () => {
  // In a browser set to German, as the Author's may be: left to itself, it writes 3,001 as 3.001.
  beforeAll(() => {
    const own = Number.prototype.toLocaleString;
    vi.spyOn(Number.prototype, "toLocaleString").mockImplementation(function (
      this: number,
      locales?: Intl.LocalesArgument,
      options?: Intl.NumberFormatOptions,
    ) {
      return own.call(this, locales ?? "de-DE", options);
    });
  });
  afterAll(() => {
    vi.restoreAllMocks();
  });

  test.each(cases.problems)("$why", (found) => {
    const format = formats[`${found.channel}/${found.format}`];
    expect(format).toBeDefined();
    const fields = Object.fromEntries(Object.entries(found.fields).map(([key, value]) => [key, expand(value)]));
    expect(problems({ ...format!, rules: "", default_rules: "" }, fields as Fields)).toEqual(found.problems);
  });
});
