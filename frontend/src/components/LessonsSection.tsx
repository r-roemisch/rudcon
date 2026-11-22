import { useState } from "react";

import { type ApiError, asApiError } from "../api";
import {
  acceptLine,
  declineLine,
  type Lesson,
  lessonFeedback,
  type LessonsPage,
  type Proposal,
  readLessons,
  reviewFeedback,
  switchLesson,
} from "../lessons";
import { useLoad } from "../useLoad";
import { ConfirmButton } from "./ConfirmButton";
import { ErrorNotice } from "./ErrorNotice";

// Lessons in Settings (docs/SPEC.md, section 6.8): Feedback reviewed into short rules that
// apply only once switched on, and proposals for the Judge's sure/unsure line.

const KIND_NAMES: Record<string, string> = {
  thumb: "thumbs",
  edit: "edits to drafts",
  redraft_note: "redraft notes",
  suggestion: "decisions on Suggestions",
  correction: "corrections to Verdicts",
  drop: "reasons for dropping Ideas",
};

export function LessonsSection() {
  const loaded = useLoad(readLessons, []);
  const [page, setPage] = useState<LessonsPage | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const shown = page ?? (loaded.state.status === "ready" ? loaded.state.data : null);

  const run = async (work: () => Promise<LessonsPage>) => {
    setBusy(true);
    setError(null);
    try {
      setPage(await work());
    } catch (caught) {
      setError(asApiError(caught));
    } finally {
      setBusy(false);
    }
  };

  if (loaded.state.status === "failed") {
    return <ErrorNotice error={loaded.state.error} onRetry={loaded.reload} />;
  }
  if (!shown) {
    return null;
  }
  const since = Object.entries(KIND_NAMES)
    .map(([kind, name]) => [shown.since_review[kind] ?? 0, name] as const)
    .filter(([count]) => count > 0);
  const groups: [Lesson["status"], string][] = [
    ["proposed", "Proposed, not applied yet"],
    ["on", "Switched on"],
    ["off", "Switched off"],
  ];
  return (
    <section className="section" id="lessons" aria-labelledby="lessons-heading">
      <h2 id="lessons-heading" className="section-title">
        Lessons
      </h2>
      <p className="section-lead">
        Short rules learned from your Feedback. A Model proposes them; each applies only once you switch it on, and
        only in its place: one Channel's drafts, Suggestions, or the chat.
      </p>
      <div className="lessons-review">
        <p>
          {since.length
            ? `Since the last review: ${since.map(([count, name]) => `${count} ${name}`).join(", ")}.`
            : "No new Feedback since the last review."}
        </p>
        <button type="button" className="button" disabled={busy} onClick={() => void run(reviewFeedback)}>
          {busy ? "Reviewing…" : "Review feedback"}
        </button>
      </div>
      {error ? <ErrorNotice error={error} /> : null}
      {groups.map(([status, title]) => {
        const items = shown.lessons.filter((l) => l.status === status);
        return items.length ? (
          <div key={status} className="lessons-group">
            <h3 className="rules-title">{title}</h3>
            <ul className="lessons">
              {items.map((lesson) => (
                <LessonRow key={lesson.id} lesson={lesson} busy={busy} onSwitch={(to) => void run(() => switchLesson(lesson.id, to))} />
              ))}
            </ul>
          </div>
        ) : null;
      })}
      {shown.calibration.length ? (
        <div className="lessons-group">
          <h3 className="rules-title">The Judge's line between sure and unsure</h3>
          <ul className="lessons">
            {shown.calibration.map((p) => (
              <CalibrationRow key={`${p.model}-${p.kind}`} proposal={p} busy={busy} onAct={(work) => void run(work)} />
            ))}
          </ul>
        </div>
      ) : null}
    </section>
  );
}

function LessonRow({
  lesson,
  busy,
  onSwitch,
}: {
  lesson: Lesson;
  busy: boolean;
  onSwitch: (to: "on" | "off" | "discarded") => void;
}) {
  const [items, setItems] = useState<{ id: number; kind: string; what: string }[] | null>(null);
  return (
    <li className="lesson" data-status={lesson.status}>
      <p className="lesson-text">{lesson.text}</p>
      <p className="hint">For {lesson.place_name}</p>
      <details
        onToggle={(event) => {
          if ((event.target as HTMLDetailsElement).open && items === null) {
            void lessonFeedback(lesson.id).then(setItems, () => setItems([]));
          }
        }}
      >
        <summary className="hint">Rests on {lesson.rests_on.length} Feedback items</summary>
        <ul className="lesson-items">
          {(items ?? []).map((item) => (
            <li key={item.id}>{item.what}</li>
          ))}
        </ul>
      </details>
      <div className="form-actions">
        {lesson.status === "on" ? (
          <button type="button" className="button button-small button-quiet" disabled={busy} onClick={() => onSwitch("off")}>
            Switch off
          </button>
        ) : (
          <button type="button" className="button button-small" disabled={busy} onClick={() => onSwitch("on")}>
            Switch on
          </button>
        )}
        <ConfirmButton
          label="Delete"
          question="Delete this Lesson? It is not proposed again."
          confirm="Delete it"
          disabled={busy}
          onConfirm={() => onSwitch("discarded")}
        />
      </div>
    </li>
  );
}

function CalibrationRow({
  proposal,
  busy,
  onAct,
}: {
  proposal: Proposal;
  busy: boolean;
  onAct: (work: () => Promise<LessonsPage>) => void;
}) {
  const what =
    proposal.kind === "level"
      ? `count a level as sure from a confidence of ${proposal.proposed} (now ${proposal.current})`
      : `count a percentage as sure within ${Math.round(proposal.proposed * 100)} points of 0 or 100 (now ${Math.round(proposal.current * 100)})`;
  return (
    <li className="lesson">
      <p className="lesson-text">
        {proposal.model_name}: {what}.
      </p>
      <p className="hint">
        From your {proposal.corrections} corrections; it was right on {proposal.right} of them.
      </p>
      <div className="form-actions">
        <button type="button" className="button button-small" disabled={busy} onClick={() => onAct(() => acceptLine(proposal))}>
          Accept
        </button>
        <button type="button" className="button button-small button-quiet" disabled={busy} onClick={() => onAct(() => declineLine(proposal))}>
          Decline
        </button>
      </div>
    </li>
  );
}
