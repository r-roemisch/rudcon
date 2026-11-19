import { useState } from "react";

import { type ApiError, asApiError } from "../api";
import type { SaveState } from "../useAutosave";

// Whether what the Author wrote is saved: beside the Core text and beside each Piece.
export function SaveStatus({ state }: { state: SaveState }) {
  const text: Record<SaveState["kind"], string> = {
    saved: "Saved",
    unsaved: "Not saved yet",
    saving: "Saving…",
    failed: "Not saved",
    conflict: "Not saved",
  };
  return (
    <span className={`save-state save-${state.kind}`} role="status" aria-live="polite">
      {text[state.kind]}
      {state.kind === "failed" ? (
        <span className="save-reason">
          : {state.message} What you wrote is kept in this browser, and Rudcon tries again.
        </span>
      ) : null}
    </span>
  );
}

// It was changed in another window since this one loaded it: keep this version, or load
// the latest. `keep` fetches the latest revision and saves this version over it;
// `loadLatest` fetches the latest version and shows it instead.
export function SaveConflict({
  message,
  keep,
  loadLatest,
}: {
  message: string;
  keep: () => Promise<unknown>;
  loadLatest: () => Promise<unknown>;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const run = async (work: () => Promise<unknown>) => {
    setBusy(true);
    setError(null);
    try {
      await work();
    } catch (caught) {
      setError(asApiError(caught));
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="notice notice-warn" role="alert">
      <p>{message}</p>
      <div className="notice-actions">
        <button type="button" className="button button-small" disabled={busy} onClick={() => void run(keep)}>
          Keep this version
        </button>
        <button
          type="button"
          className="button button-small button-quiet"
          disabled={busy}
          onClick={() => void run(loadLatest)}
        >
          Load the latest instead
        </button>
      </div>
      {error ? <p className="row-error">{error.message}</p> : null}
    </div>
  );
}
