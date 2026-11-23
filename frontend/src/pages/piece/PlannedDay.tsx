import { useState } from "react";

import { type ApiError, asApiError } from "../../api";
import { type Piece, planPiece } from "../../pieces";

// The day a Piece is planned for, saved as soon as it is chosen.
export function PlannedDay({ piece, onChanged }: { piece: Piece; onChanged: () => void }) {
  const [day, setDay] = useState(piece.planned_for ?? "");
  const [error, setError] = useState<ApiError | null>(null);
  const change = async (value: string) => {
    setDay(value);
    setError(null);
    try {
      await planPiece(piece.id, value || null);
      onChanged();
    } catch (caught) {
      setError(asApiError(caught));
    }
  };
  const id = `planned-${piece.id}`;
  return (
    <span className="planned-day">
      <label htmlFor={id}>Planned for</label>
      <input id={id} type="date" value={day} onChange={(event) => void change(event.target.value)} />
      {error ? <span className="row-error">{error.message}</span> : null}
    </span>
  );
}
