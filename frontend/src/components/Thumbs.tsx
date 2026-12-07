import { useState } from "react";

import { asApiError } from "../api";
import { giveThumb, type Thumb, type ThumbTarget } from "../feedback";

// Thumbs up or down on a Model's output, with an optional reason (docs/SPEC.md, section
// 6.8). One click; the reason can follow.

function Icon({ down }: { down?: boolean }) {
  return (
    <svg viewBox="0 0 20 20" width="16" height="16" aria-hidden="true" style={down ? { transform: "rotate(180deg)" } : undefined}>
      <path
        d="M2 9h3v9H2zM7 18h7.5a2 2 0 0 0 2-1.6l1.3-6A2 2 0 0 0 15.8 8H12V4.5A2.5 2.5 0 0 0 9.5 2L7 9z"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.6"
        strokeLinejoin="round"
      />
    </svg>
  );
}

export function Thumbs({
  target,
  targetId,
  sub = "",
  initial,
}: {
  target: ThumbTarget;
  targetId: number;
  sub?: string;
  initial: Thumb | null | undefined;
}) {
  const [thumb, setThumb] = useState<Thumb | null>(initial ?? null);
  const [reason, setReason] = useState(initial?.reason ?? "");
  const [asking, setAsking] = useState(false);
  const [problem, setProblem] = useState("");

  const give = async (up: boolean | null, why = "") => {
    setProblem("");
    try {
      const saved = await giveThumb(target, targetId, sub, up, why);
      setThumb(saved.thumb);
      setAsking(up !== null && !why);
    } catch (caught) {
      setProblem(asApiError(caught).message);
    }
  };

  return (
    <span className="thumbs">
      <button
        type="button"
        className="thumb"
        aria-pressed={thumb?.up === true}
        aria-label="Thumbs up"
        title="Thumbs up"
        onClick={() => void give(thumb?.up === true ? null : true)}
      >
        <Icon />
      </button>
      <button
        type="button"
        className="thumb"
        aria-pressed={thumb?.up === false}
        aria-label="Thumbs down"
        title="Thumbs down"
        onClick={() => void give(thumb?.up === false ? null : false)}
      >
        <Icon down />
      </button>
      {asking && thumb ? (
        <span className="thumb-reason">
          <input
            aria-label="Why? (optional)"
            placeholder="Why? (optional)"
            value={reason}
            maxLength={500}
            onChange={(event) => setReason(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === "Enter") {
                void give(thumb.up, reason);
              }
            }}
          />
          <button type="button" className="link-button" onClick={() => void give(thumb.up, reason)}>
            Save
          </button>
        </span>
      ) : thumb?.reason ? (
        <span className="hint thumb-said">“{thumb.reason}”</span>
      ) : null}
      {problem ? <span className="row-error">{problem}</span> : null}
    </span>
  );
}
