import { useState } from "react";
import { Link } from "react-router";

import { type ApiError, asApiError } from "../../api";
import { ErrorNotice } from "../../components/ErrorNotice";
import { draftPiece, type PiecePageData, writeMyself } from "../../pieces";
import { PieceLayout, PreviewFrame } from "./PieceLayout";
import { Withdraw } from "./Withdraw";

// A Piece not drafted yet: have a Model draft it, or write it yourself.
export function PieceStart({
  data,
  onChanged,
  onWithdrawn,
}: {
  data: PiecePageData;
  onChanged: () => void;
  onWithdrawn: () => void;
}) {
  const { piece, format } = data;
  const [starting, setStarting] = useState<"draft" | "write" | null>(null);
  const [error, setError] = useState<ApiError | null>(null);

  const start = async (how: "draft" | "write") => {
    setStarting(how);
    setError(null);
    try {
      await (how === "draft" ? draftPiece : writeMyself)(piece.id);
      onChanged();
    } catch (caught) {
      setError(asApiError(caught));
    } finally {
      setStarting(null);
    }
  };

  const busy = starting !== null || piece.drafting;
  return (
    <PieceLayout
      main={
        <PreviewFrame format={format}>
          <p className="pv-empty pp-empty">The Preview shows here once the Piece is drafted or written.</p>
        </PreviewFrame>
      }
      panel={
        <div className="pp-panel-stack" aria-busy={busy}>
          <p className="pp-state">{piece.drafting || starting === "draft" ? "A Model is drafting it…" : "Not drafted yet"}</p>
          {piece.draft_error && !busy ? (
            <p className="pp-draft-failed" role="status">
              Its draft failed: {piece.draft_error}
            </p>
          ) : null}
          {data.voice_guide_set ? null : (
            <p className="hint">
              No Voice guide yet, so a draft is written plainly. <Link to="/settings#voice-guide">Write one</Link>
            </p>
          )}
          <button type="button" className="button pp-wide pp-primary" disabled={busy} onClick={() => void start("draft")}>
            Draft it
          </button>
          <button type="button" className="button button-quiet pp-wide" disabled={busy} onClick={() => void start("write")}>
            Write it myself
          </button>
          <Withdraw piece={piece} disabled={busy} onWithdrawn={onWithdrawn} />
          {error ? <ErrorNotice error={error} /> : null}
        </div>
      }
    />
  );
}
