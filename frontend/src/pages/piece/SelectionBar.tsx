import { useEffect, useState } from "react";

import type { SelectionHow } from "../../pieces";

// Words selected in one part of the Preview.
export interface Selected {
  part: string;
  post: number | null;
  start: number;
  end: number;
  text: string;
  name: string;
}

const SELECTION_ASKS: { how: SelectionHow; label: string }[] = [
  { how: "shorter", label: "Shorter" },
  { how: "sharper", label: "Sharper" },
  { how: "concrete", label: "More concrete" },
];

// Above the Preview: select words in it to rewrite only those (docs/SPEC.md, 4.9).
export function SelectionBar({
  selected,
  disabled,
  onAsk,
}: {
  selected: Selected | null;
  disabled: boolean;
  onAsk: (how: SelectionHow, note: string) => void;
}) {
  const [noting, setNoting] = useState(false);
  const [note, setNote] = useState("");
  useEffect(() => {
    if (selected === null) {
      setNoting(false);
    }
  }, [selected]);
  if (selected === null) {
    return <p className="pp-select-bar pp-select-hint">Select words in the Preview to rewrite only those.</p>;
  }
  // A button press keeps the selection: the words stay chosen while the choice is made.
  const keep = (event: React.MouseEvent) => event.preventDefault();
  return (
    <div className="pp-select-bar" role="group" aria-label="Rewrite the selected words">
      <span className="pp-select-label">Rewrite the selected words:</span>
      {SELECTION_ASKS.map((ask) => (
        <button
          key={ask.how}
          type="button"
          className="pp-chip"
          disabled={disabled}
          onMouseDown={keep}
          onClick={() => onAsk(ask.how, "")}
        >
          {ask.label}
        </button>
      ))}
      {noting ? (
        <form
          className="pp-select-note"
          onSubmit={(event) => {
            event.preventDefault();
            if (note.trim()) {
              onAsk("note", note);
              setNote("");
            }
          }}
        >
          <label htmlFor="selection-note" className="visually-hidden">
            What should change in the selected words?
          </label>
          <input
            id="selection-note"
            value={note}
            maxLength={1000}
            placeholder="What should change?"
            onChange={(event) => setNote(event.target.value)}
          />
          <button type="submit" className="button button-small" disabled={disabled || !note.trim()}>
            Ask
          </button>
        </form>
      ) : (
        <button type="button" className="pp-chip" disabled={disabled} onMouseDown={keep} onClick={() => setNoting(true)}>
          With a note
        </button>
      )}
    </div>
  );
}
