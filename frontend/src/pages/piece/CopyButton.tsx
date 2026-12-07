import { useEffect, useState } from "react";

// Copies one part of an approved Piece, to paste where it is posted.
export function CopyButton({
  text,
  label,
  idle = "Copy",
  className = "button button-small button-quiet copy-button",
}: {
  text: string;
  label: string;
  idle?: string;
  className?: string;
}) {
  const [state, setState] = useState<"idle" | "copied" | "failed">("idle");
  useEffect(() => {
    if (state === "idle") {
      return undefined;
    }
    const timer = window.setTimeout(() => setState("idle"), 2500);
    return () => window.clearTimeout(timer);
  }, [state]);
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text);
      setState("copied");
    } catch {
      setState("failed");
    }
  };
  return (
    <button type="button" className={className} onClick={() => void copy()} aria-label={label}>
      {state === "copied" ? "Copied" : state === "failed" ? "Select and copy by hand" : idle}
    </button>
  );
}
