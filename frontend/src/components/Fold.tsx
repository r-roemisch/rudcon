import { type ReactNode, useState } from "react";

// One main thing per screen, the rest folded (docs/SPEC.md, section 4.9). A fold's name says
// what is inside, and its line how that stands, so the closed fold already answers the
// question it holds. Every fold opens closed; what is inside stays on the page while it is
// closed, so nothing typed in it is lost.
export function Fold({
  title,
  line,
  className,
  open: startOpen = false,
  children,
}: {
  title: string;
  line?: ReactNode;
  className?: string;
  open?: boolean;
  children: ReactNode;
}) {
  const [open, setOpen] = useState(startOpen);
  return (
    <details
      className={className ? `fold ${className}` : "fold"}
      open={open}
      onToggle={(event) => setOpen(event.currentTarget.open)}
    >
      <summary className="fold-summary">
        <span className="fold-text">
          <span className="fold-title">{title}</span>
          {line ? <span className="fold-line">{line}</span> : null}
        </span>
      </summary>
      <div className="fold-body">{children}</div>
    </details>
  );
}
