import { useState } from "react";

import { type ApiError, asApiError } from "../api";
import { changeIdea } from "../ideas";
import { ConfirmButton } from "./ConfirmButton";
import { ErrorNotice } from "./ErrorNotice";

// Closing an Idea, when nothing more will come of it (docs/SPEC.md, section 3): it leaves
// the Workshop and can be reopened on Ideas. The first press asks; the second closes.
export function CloseIdea({
  ideaId,
  saveFirst = async () => true,
  onClosed,
  className,
}: {
  ideaId: number;
  saveFirst?: () => Promise<boolean>;
  onClosed: () => void;
  className?: string;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const close = async () => {
    setBusy(true);
    setError(null);
    try {
      if (await saveFirst()) {
        await changeIdea(ideaId, { status: "closed" });
        onClosed();
      }
    } catch (caught) {
      setError(asApiError(caught));
    } finally {
      setBusy(false);
    }
  };
  return (
    <>
      <ConfirmButton
        label="Close the Idea"
        question="Close it? Its Core text goes to no more Channels. You can reopen it on Ideas."
        confirm="Close it"
        disabled={busy}
        className={className}
        onConfirm={() => void close()}
      />
      {error ? <ErrorNotice error={error} /> : null}
    </>
  );
}
