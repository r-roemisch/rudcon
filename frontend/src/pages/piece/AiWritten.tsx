import { useState } from "react";

import { type ApiError, asApiError } from "../../api";
import { ErrorNotice } from "../../components/ErrorNotice";
import { AI_WRITTEN_LIMITS, askSecondOpinion, opinionValue } from "../../judge";
import { judgePiece, type Piece } from "../../pieces";

// Whether the draft reads as AI-written (docs/SPEC.md, section 6.3): read by the Judge
// after every draft, and again on request after the Author's edits.
export function AiWritten({ piece, onChanged }: { piece: Piece; onChanged: () => void }) {
  const [busy, setBusy] = useState<"judge" | "opinion" | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const reading = piece.ai_written;
  const run = async (kind: "judge" | "opinion", work: () => Promise<unknown>) => {
    setBusy(kind);
    setError(null);
    try {
      await work();
      onChanged();
    } catch (caught) {
      setError(asApiError(caught));
    } finally {
      setBusy(null);
    }
  };
  const readAgain = (
    <button type="button" className="link-button" disabled={busy !== null} onClick={() => void run("judge", () => judgePiece(piece.id))}>
      {busy === "judge" ? "Reading…" : reading ? "Read it again" : "Read it now"}
    </button>
  );
  if (piece.ai_reading && busy === null) {
    return (
      <div className="ai-written">
        <p>
          Reads as AI-written: <span className="pp-pending">being read…</span>
        </p>
        <p className="hint">{AI_WRITTEN_LIMITS}</p>
      </div>
    );
  }
  return (
    <div className="ai-written">
      {reading && !reading.refused ? (
        <p>
          Reads as AI-written: <strong>{reading.percent}%</strong>{" "}
          <span className={reading.sure ? "verdict-sure" : "verdict-unsure"}>{reading.sure ? "sure" : "unsure"}</span>
          {reading.outdated ? <span className="hint"> Read before your edits.</span> : null} {readAgain}
          <button
            type="button"
            className="link-button"
            disabled={busy !== null}
            onClick={() => void run("opinion", () => askSecondOpinion(reading.verdict_id, "ai_written"))}
          >
            {busy === "opinion" ? "Asking…" : "Second opinion"}
          </button>
        </p>
      ) : (
        <p>
          Not read yet for whether it sounds AI-written. {readAgain}
        </p>
      )}
      {reading?.second_opinion ? (
        <p className="verdict-opinion">
          <span className="verdict-opinion-value">
            Second opinion: {opinionValue(reading.second_opinion, true)}
          </span>{" "}
          {reading.second_opinion.reason}
        </p>
      ) : null}
      <p className="hint">{AI_WRITTEN_LIMITS}</p>
      {error ? <ErrorNotice error={error} /> : null}
    </div>
  );
}
