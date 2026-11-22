import type { ReactNode } from "react";

// Fewer walls of text (docs/SPEC.md, section 4.4): an explanation's first line is shown, and
// the rest waits behind More.
export function More({ children }: { children: ReactNode }) {
  return (
    <details className="more">
      <summary>More</summary>
      <div className="more-body">{children}</div>
    </details>
  );
}
