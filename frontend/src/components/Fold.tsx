import { type ReactNode, useEffect, useState } from "react";

// One main thing per screen, the rest folded (docs/SPEC.md, section 4.9). A fold's name says
// what is inside, and its line how that stands, so the closed fold already answers the
// question it holds. A fold opens closed, unless it holds a result the Author came for (the
// numbers on the Start page, a Channel's statistics, a Verdict there is): that one is given
// `open`, and opens also when `open` turns true later, as when a Verdict arrives. The Author
// can close it all the same. What is inside stays on the page while a fold is closed, so
// nothing typed in it is lost. A `lazy` fold puts its inside on the page only once it is
// first opened, for a list that need not load before it is asked for.
export function Fold({
  title,
  line,
  className,
  open: startOpen = false,
  lazy = false,
  children,
}: {
  title: string;
  line?: ReactNode;
  className?: string;
  open?: boolean;
  lazy?: boolean;
  children: ReactNode;
}) {
  const [open, setOpen] = useState(startOpen);
  const [opened, setOpened] = useState(startOpen);
  useEffect(() => {
    if (startOpen) {
      setOpen(true);
      setOpened(true);
    }
  }, [startOpen]);
  return (
    <details
      className={className ? `fold ${className}` : "fold"}
      open={open}
      onToggle={(event) => {
        setOpen(event.currentTarget.open);
        if (event.currentTarget.open) setOpened(true);
      }}
    >
      <summary className="fold-summary">
        <span className="fold-text">
          <span className="fold-title">{title}</span>
          {line ? <span className="fold-line">{line}</span> : null}
        </span>
      </summary>
      <div className="fold-body">{!lazy || opened ? children : null}</div>
    </details>
  );
}
