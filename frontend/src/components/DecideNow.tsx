import { type ReactNode, useState } from "react";
import { useNavigate } from "react-router";

import { type ApiError, asApiError } from "../api";
import { decideOn } from "../ideas";
import { DECIDING } from "../screens";
import { ErrorNotice } from "./ErrorNotice";

// The button that leads on after Accept on Inspiration and Capture on Ideas (docs/SPEC.md,
// section 4.9): beside the notice of what just happened, Decide on this now moves that new
// Idea to Deciding and opens it there, in one click.
export function DecideNow({ ideaId, children }: { ideaId: number; children: ReactNode }) {
  const navigate = useNavigate();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const decide = async () => {
    setBusy(true);
    setError(null);
    try {
      await decideOn(ideaId);
      navigate(`${DECIDING.path}/${ideaId}`);
    } catch (caught) {
      setError(asApiError(caught));
      setBusy(false);
    }
  };
  return (
    <div className="notice notice-done decide-now" role="status">
      <div className="decide-now-said">{children}</div>
      <button type="button" className="button button-small" disabled={busy} onClick={() => void decide()}>
        {busy ? "Moving it…" : "Decide on this now"}
      </button>
      {error ? <ErrorNotice error={error} /> : null}
    </div>
  );
}
