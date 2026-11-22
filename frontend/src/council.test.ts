// A Council member's answer, folded to one line (docs/SPEC.md, section 4.3).

import { expect, test } from "vitest";

import { verdictLine } from "./council";

test("a member's one line is the first sentence of its answer", () => {
  expect(verdictLine("The opening drags. Cut the first paragraph and start with the invoice.")).toBe(
    "The opening drags.",
  );
});

test("Markdown marks and line breaks do not show in the line", () => {
  expect(verdictLine("**Verdict:** keep it.\n\n- One more point")).toBe("Verdict: keep it.");
  expect(verdictLine("# Too long\nfor a reader")).toBe("Too long for a reader");
});

test("a number with a point does not end the sentence", () => {
  expect(verdictLine("Version 2.5 is better! Use it.")).toBe("Version 2.5 is better!");
});
