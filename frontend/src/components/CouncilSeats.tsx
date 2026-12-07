import { useState } from "react";

import { type ApiError, asApiError } from "../api";
import { readSeats, saveSeats, type Seat, type SeatsPage } from "../council";
import { useLeaveGuard } from "../useLeaveGuard";
import { useLoad } from "../useLoad";
import { ErrorNotice } from "./ErrorNotice";

// The Council's six seats on the Models page (docs/SPEC.md, section 6.5): a Model and a
// one-sentence stance each, one of them the chair.

export function CouncilSeats() {
  const loaded = useLoad(readSeats, []);
  if (loaded.state.status === "failed") {
    return <ErrorNotice error={loaded.state.error} onRetry={loaded.reload} />;
  }
  if (loaded.state.status === "loading") {
    return null;
  }
  return <SeatsForm key={JSON.stringify(loaded.state.data.seats)} page={loaded.state.data} onSaved={loaded.reload} />;
}

function SeatsForm({ page, onSaved }: { page: SeatsPage; onSaved: () => void }) {
  const [seats, setSeats] = useState<Seat[]>(page.seats);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const [saved, setSaved] = useState(false);
  useLeaveGuard(JSON.stringify(seats) !== JSON.stringify(page.seats));
  const change = (seat: number, patch: Partial<Seat>) => {
    setSaved(false);
    setSeats(seats.map((s) => (s.seat === seat ? { ...s, ...patch } : patch.chair ? { ...s, chair: false } : s)));
  };
  const save = async () => {
    setBusy(true);
    setError(null);
    try {
      await saveSeats(seats);
      setSaved(true);
      onSaved();
    } catch (caught) {
      setError(asApiError(caught));
    } finally {
      setBusy(false);
    }
  };
  const makers = [...new Set(page.models.map((m) => m.maker))];
  return (
    <section className="section" id="council-seats" aria-labelledby="seats-heading">
      <h2 id="seats-heading" className="section-title">
        The Council's seats
      </h2>
      <p className="section-lead">
        Up to six Models discuss your Core text in the Content Workshop, each from its own stance. The chair writes
        the summary. Small Models keep a round under a cent; the strong switch there uses each maker's strongest
        Model that passed the check below.
      </p>
      <ol className="seats">
        {seats.map((seat) => (
          <li key={seat.seat} className="seat" data-empty={seat.model ? undefined : ""}>
            <div className="field">
              <label htmlFor={`seat-model-${seat.seat}`}>Seat {seat.seat}</label>
              <select
                id={`seat-model-${seat.seat}`}
                value={seat.model}
                onChange={(event) => change(seat.seat, { model: event.target.value, chair: event.target.value ? seat.chair : false })}
              >
                <option value="">Empty</option>
                {makers.map((maker) => (
                  <optgroup key={maker} label={maker}>
                    {page.models
                      .filter((m) => m.maker === maker)
                      .map((m) => (
                        <option key={m.id} value={m.id}>
                          {m.name} ({m.tier})
                        </option>
                      ))}
                  </optgroup>
                ))}
              </select>
            </div>
            {seat.gone && !seat.model ? (
              <p className="row-error seat-gone" role="alert">
                Its Model, {seat.gone}, is no longer in the Model catalogue. Choose another to fill {seat.name || "the seat"}{" "}
                again.
              </p>
            ) : null}
            {seat.model ? (
              <>
                <div className="field">
                  <label htmlFor={`seat-name-${seat.seat}`}>Stance</label>
                  <input
                    id={`seat-name-${seat.seat}`}
                    value={seat.name}
                    maxLength={40}
                    placeholder="The Skeptic"
                    onChange={(event) => change(seat.seat, { name: event.target.value })}
                  />
                </div>
                <div className="field seat-stance">
                  <label htmlFor={`seat-stance-${seat.seat}`}>Its one sentence</label>
                  <input
                    id={`seat-stance-${seat.seat}`}
                    value={seat.stance}
                    maxLength={300}
                    placeholder="What is weak or wrong?"
                    onChange={(event) => change(seat.seat, { stance: event.target.value })}
                  />
                </div>
                <label className="seat-chair">
                  <input type="radio" name="council-chair" checked={seat.chair} onChange={() => change(seat.seat, { chair: true })} />
                  Chair
                </label>
              </>
            ) : null}
          </li>
        ))}
      </ol>
      <div className="form-actions">
        <button type="button" className="button" disabled={busy} onClick={() => void save()}>
          Save the seats
        </button>
        {saved ? <span className="save-state save-saved">Saved</span> : null}
      </div>
      {error ? <ErrorNotice error={error} /> : null}
    </section>
  );
}
