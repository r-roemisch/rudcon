import type { ReactNode } from "react";

import type { Format } from "../../pieces";

// The Piece on the left, the panel of what to do with it on the right, in view while the
// page scrolls. On a narrow screen the panel comes under the Piece.
export function PieceLayout({ main, panel }: { main: ReactNode; panel: ReactNode }) {
  return (
    <div className="pp-layout">
      <section className="pp-main" aria-label="The Piece">
        {main}
      </section>
      <aside className="pp-panel" aria-label="What you can do">
        {panel}
      </aside>
    </div>
  );
}

// The Preview, as wide as the platform shows it.
export function PreviewFrame({ format, children }: { format: Format; children: ReactNode }) {
  return (
    <div className="pp-preview" data-format={format.key}>
      {children}
    </div>
  );
}
