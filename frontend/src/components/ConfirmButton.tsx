import { useState } from "react";

// A button for what cannot be undone: the first press asks, in words, what will be lost; only
// the second carries it out.
export function ConfirmButton({
  label,
  question,
  confirm,
  onConfirm,
  disabled = false,
  className = "button button-small button-quiet",
}: {
  label: string;
  question: string;
  confirm: string;
  onConfirm: () => void;
  disabled?: boolean;
  className?: string;
}) {
  const [asking, setAsking] = useState(false);
  if (!asking) {
    return (
      <button type="button" className={className} disabled={disabled} onClick={() => setAsking(true)}>
        {label}
      </button>
    );
  }
  return (
    <span className="confirm-inline" role="group" aria-label={question}>
      <span>{question}</span>
      <button
        type="button"
        className="button button-small button-danger"
        disabled={disabled}
        onClick={() => {
          setAsking(false);
          onConfirm();
        }}
      >
        {confirm}
      </button>
      <button type="button" className="button button-small button-quiet" onClick={() => setAsking(false)}>
        Keep it
      </button>
    </span>
  );
}
