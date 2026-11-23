import { useState } from "react";

import { type ApiError, asApiError } from "../../api";
import { type Piece, pieceBackupKey, withdrawPiece } from "../../pieces";
import { clearBackup } from "../../useAutosave";

// Withdraw a Piece, asked once more first because its draft is deleted.
export function Withdraw({ piece, disabled, onWithdrawn }: { piece: Piece; disabled: boolean; onWithdrawn: () => void }) {
  const [asking, setAsking] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  if (!asking) {
    return (
      <button type="button" className="button button-quiet" disabled={disabled} onClick={() => setAsking(true)}>
        Withdraw
      </button>
    );
  }
  const withdraw = async () => {
    setBusy(true);
    setError(null);
    try {
      await withdrawPiece(piece.id);
      clearBackup(pieceBackupKey(piece.id));
      onWithdrawn();
    } catch (caught) {
      setError(asApiError(caught));
      setBusy(false);
    }
  };
  return (
    <span className="confirm-inline" role="group" aria-label="Withdraw this Piece?">
      <span>Withdraw it? The draft is deleted.</span>
      <button type="button" className="button button-small button-danger" disabled={busy} onClick={() => void withdraw()}>
        Withdraw it
      </button>
      <button type="button" className="button button-small button-quiet" disabled={busy} onClick={() => setAsking(false)}>
        Keep it
      </button>
      {error ? <span className="row-error">{error.message}</span> : null}
    </span>
  );
}
