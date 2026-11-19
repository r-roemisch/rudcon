import { type FormEvent, useState } from "react";
import { Link } from "react-router";

import { type ApiError, asApiError } from "../api";
import { ErrorNotice } from "../components/ErrorNotice";
import { PlannedSteps } from "../components/PlannedSteps";
import { ScreenTitle } from "../components/ScreenTitle";
import { addSubject, changeSubject, listSubjects, removeSubject, type Subject } from "../knowledge";
import { SETTINGS } from "../screens";
import { useLoad } from "../useLoad";

export function SettingsPage() {
  const subjects = useLoad(listSubjects, []);

  return (
    <article>
      <ScreenTitle screen={SETTINGS} />
      <p className="purpose">{SETTINGS.purpose}</p>

      <section className="section" aria-labelledby="subjects-heading">
        <h2 id="subjects-heading" className="section-title">
          Subjects
        </h2>
        <p className="section-lead">The fields you make content about. Each has its own Knowledge base.</p>
        {subjects.state.status === "failed" ? (
          <ErrorNotice error={subjects.state.error} onRetry={subjects.reload} />
        ) : null}
        {subjects.state.status === "ready" ? (
          <ul className="subject-list">
            {subjects.state.data.map((subject) => (
              <SubjectRow key={subject.id} subject={subject} onChanged={subjects.reload} />
            ))}
          </ul>
        ) : null}
        <AddSubject onAdded={subjects.reload} />
      </section>

      <PlannedSteps steps={SETTINGS.steps} />
    </article>
  );
}

function documentsLabel(count: number): string {
  if (count === 0) {
    return "Knowledge base is empty";
  }
  return count === 1 ? "1 document" : `${count} documents`;
}

function SubjectRow({ subject, onChanged }: { subject: Subject; onChanged: () => void }) {
  const [editing, setEditing] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [name, setName] = useState(subject.name);
  const [description, setDescription] = useState(subject.description);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);

  const act = async (work: () => Promise<unknown>, after?: () => void) => {
    setBusy(true);
    setError(null);
    try {
      await work();
      after?.();
      onChanged();
    } catch (caught) {
      setError(asApiError(caught));
    } finally {
      setBusy(false);
    }
  };

  const save = (event: FormEvent) => {
    event.preventDefault();
    void act(() => changeSubject(subject.id, { name, description }), () => setEditing(false));
  };

  if (editing) {
    return (
      <li className="subject-row">
        <form className="stack" onSubmit={save}>
          <div className="field">
            <label htmlFor={`subject-name-${subject.id}`}>Name</label>
            <input
              id={`subject-name-${subject.id}`}
              value={name}
              maxLength={120}
              onChange={(event) => setName(event.target.value)}
              required
            />
          </div>
          <div className="field">
            <label htmlFor={`subject-description-${subject.id}`}>What it covers</label>
            <textarea
              id={`subject-description-${subject.id}`}
              rows={3}
              value={description}
              maxLength={1000}
              onChange={(event) => setDescription(event.target.value)}
            />
          </div>
          <div className="form-actions">
            <button type="submit" className="button" disabled={busy}>
              Save
            </button>
            <button
              type="button"
              className="button button-quiet"
              onClick={() => {
                setName(subject.name);
                setDescription(subject.description);
                setEditing(false);
                setError(null);
              }}
            >
              Cancel
            </button>
          </div>
          {error ? <ErrorNotice error={error} /> : null}
        </form>
      </li>
    );
  }

  return (
    <li className="subject-row">
      <div className="subject-main">
        <h3 className="subject-name">{subject.name}</h3>
        {subject.description ? <p className="subject-text">{subject.description}</p> : null}
        <Link to={`/knowledge/${subject.id}`} className="subject-link">
          {documentsLabel(subject.documents)}
        </Link>
      </div>
      <div className="row-actions">
        {confirming ? (
          <>
            <button
              type="button"
              className="button button-small button-danger"
              disabled={busy}
              onClick={() => void act(() => removeSubject(subject.id))}
            >
              Remove
            </button>
            <button type="button" className="button button-small button-quiet" onClick={() => setConfirming(false)}>
              Keep
            </button>
          </>
        ) : (
          <>
            <button type="button" className="button button-small button-quiet" onClick={() => setEditing(true)}>
              Edit
            </button>
            <button
              type="button"
              className="button button-small button-quiet"
              aria-label={`Remove ${subject.name}`}
              onClick={() => setConfirming(true)}
            >
              Remove
            </button>
          </>
        )}
      </div>
      {error ? <ErrorNotice error={error} /> : null}
    </li>
  );
}

function AddSubject({ onAdded }: { onAdded: () => void }) {
  const [open, setOpen] = useState(false);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await addSubject(name, description);
      setName("");
      setDescription("");
      setOpen(false);
      onAdded();
    } catch (caught) {
      setError(asApiError(caught));
    } finally {
      setBusy(false);
    }
  };

  if (!open) {
    return (
      <p>
        <button type="button" className="button button-quiet" onClick={() => setOpen(true)}>
          Add a Subject
        </button>
      </p>
    );
  }
  return (
    <form className="stack add-panel" onSubmit={(event) => void submit(event)}>
      <div className="field">
        <label htmlFor="new-subject-name">Name</label>
        <input
          id="new-subject-name"
          value={name}
          maxLength={120}
          onChange={(event) => setName(event.target.value)}
          required
        />
      </div>
      <div className="field">
        <label htmlFor="new-subject-description">What it covers</label>
        <textarea
          id="new-subject-description"
          rows={3}
          value={description}
          maxLength={1000}
          onChange={(event) => setDescription(event.target.value)}
        />
      </div>
      <div className="form-actions">
        <button type="submit" className="button" disabled={busy}>
          Add Subject
        </button>
        <button type="button" className="button button-quiet" onClick={() => setOpen(false)}>
          Cancel
        </button>
      </div>
      {error ? <ErrorNotice error={error} /> : null}
    </form>
  );
}
