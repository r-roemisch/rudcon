import { type FormEvent, useRef, useState } from "react";
import { Link, useNavigate } from "react-router";

import { ApiError, asApiError } from "../api";
import { ErrorNotice } from "../components/ErrorNotice";
import { ReloadFailed } from "../components/ReloadFailed";
import { JudgePanel } from "../components/JudgePanel";
import { SharpenPanel, SuggestPanel } from "../components/SuggestPanel";
import { PlannedSteps } from "../components/PlannedSteps";
import { ScreenTitle } from "../components/ScreenTitle";
import {
  captureIdea,
  changeIdea,
  deleteIdea,
  type Idea,
  type IdeaLink,
  listIdeas,
  STATUS_LABELS,
  type IdeaStatus,
} from "../ideas";
import { addedOn, listSubjects, safeHref, sourceLabel, type Subject } from "../knowledge";
import { IDEAS } from "../screens";
import { mayDropUnsaved, useLeaveGuard } from "../useLeaveGuard";
import { useLoad } from "../useLoad";
import { startCoreText } from "../workshop";

// Ideas: capture one in a line, then keep, close or discard it (docs/SPEC.md, section 4.2).

const SUBJECT_KEY = "rudcon-capture-subject";

function rememberedSubject(): number | null {
  try {
    const value = localStorage.getItem(SUBJECT_KEY);
    return value ? Number(value) : null;
  } catch {
    return null;
  }
}

function remember(subjectId: number | null) {
  try {
    if (subjectId === null) {
      localStorage.removeItem(SUBJECT_KEY);
    } else {
      localStorage.setItem(SUBJECT_KEY, String(subjectId));
    }
  } catch {
    // Storage is blocked: the choice lasts until the page is reloaded.
  }
}

export function IdeasPage() {
  const subjects = useLoad(listSubjects, []);
  const [status, setStatus] = useState<IdeaStatus>("open");
  const [filter, setFilter] = useState<number | null>(null);
  const ideas = useLoad(() => listIdeas(status, filter), [status, filter]);
  const subjectList = subjects.state.status === "ready" ? subjects.state.data : [];
  const counts = ideas.state.status === "ready" ? ideas.state.data.counts : null;

  return (
    <article>
      <ScreenTitle screen={IDEAS} />
      <p className="purpose">{IDEAS.purpose}</p>

      <Capture
        subjects={subjectList}
        onCaptured={() => {
          setStatus("open");
          ideas.reload();
        }}
      />

      <SuggestPanel subjects={subjectList} onAccepted={ideas.reload} />

      <section className="section" aria-labelledby="ideas-heading">
        <h2 id="ideas-heading" className="visually-hidden">
          Your Ideas
        </h2>
        <div className="idea-filters">
          <fieldset className="segmented">
            <legend className="visually-hidden">Which Ideas to show</legend>
            {(["open", "closed", "discarded"] as const).map((value) => (
              <label key={value}>
                <input
                  type="radio"
                  name="idea-status"
                  checked={status === value}
                  onChange={() => setStatus(value)}
                />
                <span>
                  {STATUS_LABELS[value]}
                  {counts ? <span className="tab-count">{counts[value]}</span> : null}
                </span>
              </label>
            ))}
          </fieldset>
          {subjectList.length > 0 ? (
            <label className="inline-select">
              <span>Subject</span>
              <select
                value={filter ?? ""}
                onChange={(event) => setFilter(event.target.value ? Number(event.target.value) : null)}
              >
                <option value="">All Subjects</option>
                {subjectList.map((subject) => (
                  <option key={subject.id} value={subject.id}>
                    {subject.name}
                  </option>
                ))}
              </select>
            </label>
          ) : null}
        </div>

        {ideas.state.status === "failed" ? <ErrorNotice error={ideas.state.error} onRetry={ideas.reload} /> : null}
        {ideas.state.status === "ready" ? <ReloadFailed error={ideas.state.reloadError} onRetry={ideas.reload} /> : null}
        {ideas.state.status === "ready" ? (
          <IdeaList
            ideas={ideas.state.data.ideas}
            status={status}
            filtered={filter !== null}
            subjects={subjectList}
            onChanged={ideas.reload}
          />
        ) : null}
      </section>

      <PlannedSteps steps={IDEAS.steps} />
    </article>
  );
}

// ── Capturing ─────────────────────────────────────────────────────────────────────────

function Capture({ subjects, onCaptured }: { subjects: Subject[]; onCaptured: () => void }) {
  const [text, setText] = useState("");
  const [subjectId, setSubjectId] = useState<number | null>(rememberedSubject);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const [captured, setCaptured] = useState("");
  const input = useRef<HTMLInputElement>(null);
  // A remembered Subject that has since been removed counts as none.
  const chosen = subjects.some((subject) => subject.id === subjectId) ? subjectId : null;

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    if (!text.trim()) {
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const idea = await captureIdea(text, chosen);
      setText("");
      setCaptured(idea.title);
      onCaptured();
    } catch (caught) {
      setError(asApiError(caught));
    } finally {
      setBusy(false);
      input.current?.focus();
    }
  };

  return (
    <form className="capture" onSubmit={(event) => void submit(event)}>
      <label htmlFor="capture-text" className="visually-hidden">
        A new Idea
      </label>
      <div className="capture-row">
        <input
          id="capture-text"
          ref={input}
          className="capture-input"
          value={text}
          maxLength={2000}
          autoComplete="off"
          placeholder="Capture an Idea"
          onChange={(event) => {
            setText(event.target.value);
            setCaptured("");
          }}
        />
        {subjects.length > 0 ? (
          <select
            aria-label="Subject of the new Idea"
            value={chosen ?? ""}
            onChange={(event) => {
              const value = event.target.value ? Number(event.target.value) : null;
              setSubjectId(value);
              remember(value);
            }}
          >
            <option value="">No Subject</option>
            {subjects.map((subject) => (
              <option key={subject.id} value={subject.id}>
                {subject.name}
              </option>
            ))}
          </select>
        ) : null}
        <button type="submit" className="button" disabled={busy || !text.trim()}>
          Capture
        </button>
      </div>
      <p className="hint" aria-live="polite">
        {captured
          ? `Captured “${captured}”.`
          : "Press Enter to capture. A web address in the line is kept as a link."}
      </p>
      {error ? <ErrorNotice error={error} /> : null}
    </form>
  );
}

// ── The list ──────────────────────────────────────────────────────────────────────────

const EMPTY: Record<IdeaStatus, string> = {
  open: "No open Ideas. Capture one above: a sentence is enough.",
  closed: "No closed Ideas. An Idea is closed when nothing more will come of it.",
  discarded: "Nothing discarded.",
};

function IdeaList({
  ideas,
  status,
  filtered,
  subjects,
  onChanged,
}: {
  ideas: Idea[];
  status: IdeaStatus;
  filtered: boolean;
  subjects: Subject[];
  onChanged: () => void;
}) {
  const [openId, setOpenId] = useState<number | null>(null);
  if (ideas.length === 0) {
    return <p className="empty">{filtered ? "No Ideas here for this Subject." : EMPTY[status]}</p>;
  }
  const names = new Map(subjects.map((subject) => [subject.id, subject.name]));
  return (
    <ul className="idea-list">
      {ideas.map((idea) => (
        <IdeaItem
          key={idea.id}
          idea={idea}
          subjects={subjects}
          subjectName={idea.subject_id === null ? "" : names.get(idea.subject_id) ?? ""}
          open={openId === idea.id}
          onToggle={() => mayDropUnsaved() && setOpenId(openId === idea.id ? null : idea.id)}
          onChanged={() => {
            setOpenId(null);
            onChanged();
          }}
        />
      ))}
    </ul>
  );
}

function IdeaItem({
  idea,
  subjects,
  subjectName,
  open,
  onToggle,
  onChanged,
}: {
  idea: Idea;
  subjects: Subject[];
  subjectName: string;
  open: boolean;
  onToggle: () => void;
  onChanged: () => void;
}) {
  const facts = [
    subjectName || "No Subject",
    idea.core_text === "in_work" ? "Core text in work" : idea.core_text === "finished" ? "Core text finished" : "",
    idea.links.length === 1 ? "1 link" : idea.links.length > 1 ? `${idea.links.length} links` : "",
    `captured ${addedOn(idea.created_at)}`,
  ].filter(Boolean);

  return (
    <li className={`idea${open ? " idea-open" : ""}`}>
      <button type="button" className="idea-head" aria-expanded={open} onClick={onToggle}>
        <span className="idea-title">{idea.title}</span>
        <span className="idea-facts">{facts.join(", ")}</span>
        {!open && idea.note ? <span className="idea-note">{idea.note}</span> : null}
      </button>
      {open ? <IdeaEditor idea={idea} subjects={subjects} onChanged={onChanged} onCancel={onToggle} /> : null}
    </li>
  );
}

function IdeaEditor({
  idea,
  subjects,
  onChanged,
  onCancel,
}: {
  idea: Idea;
  subjects: Subject[];
  onChanged: () => void;
  onCancel: () => void;
}) {
  const [title, setTitle] = useState(idea.title);
  const [note, setNote] = useState(idea.note);
  const [subjectId, setSubjectId] = useState<number | null>(idea.subject_id);
  const [links, setLinks] = useState<IdeaLink[]>(idea.links);
  const [newLink, setNewLink] = useState("");
  const [confirming, setConfirming] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const navigate = useNavigate();
  const edited =
    title !== idea.title ||
    note !== idea.note ||
    subjectId !== idea.subject_id ||
    JSON.stringify(links) !== JSON.stringify(idea.links);
  const release = useLeaveGuard(edited || newLink.trim() !== "");
  // Moving the Idea on (to the Workshop, closed, discarded) keeps what was typed here first.
  const keepEdits = async () => {
    if (edited) {
      await changeIdea(idea.id, { title, note, subject_id: subjectId, links });
    }
  };

  const act = async (work: () => Promise<unknown>) => {
    setBusy(true);
    setError(null);
    try {
      await work();
      onChanged();
    } catch (caught) {
      setError(asApiError(caught));
      setBusy(false);
    }
  };

  const write = async () => {
    setBusy(true);
    setError(null);
    try {
      await keepEdits();
      await startCoreText(idea.id);
      release();
      navigate(`/workshop/${idea.id}`);
    } catch (caught) {
      setError(asApiError(caught));
      setBusy(false);
    }
  };

  const addLink = () => {
    const url = newLink.trim();
    if (!url) {
      return;
    }
    if (!/^https?:\/\//i.test(url)) {
      setError(new ApiError("invalid_input", "A link starts with http:// or https://.", false));
      return;
    }
    setLinks([...links, { url, title: "" }]);
    setNewLink("");
    setError(null);
  };

  const save = (event: FormEvent) => {
    event.preventDefault();
    void act(() => changeIdea(idea.id, { title, note, subject_id: subjectId, links }));
  };

  const move = (status: IdeaStatus) =>
    act(async () => {
      await keepEdits();
      await changeIdea(idea.id, { status });
    });

  return (
    <div className="idea-editor">
      <form className="stack" onSubmit={save}>
        <div className="field">
          <label htmlFor={`idea-title-${idea.id}`}>Idea</label>
          <input
            id={`idea-title-${idea.id}`}
            value={title}
            maxLength={300}
            onChange={(event) => setTitle(event.target.value)}
            required
          />
        </div>
        <div className="field">
          <label htmlFor={`idea-note-${idea.id}`}>Note</label>
          <textarea
            id={`idea-note-${idea.id}`}
            rows={5}
            value={note}
            placeholder="What you have in mind, who it is for, where it came from."
            onChange={(event) => setNote(event.target.value)}
          />
        </div>
        <div className="field">
          <label htmlFor={`idea-subject-${idea.id}`}>Subject</label>
          <select
            id={`idea-subject-${idea.id}`}
            value={subjectId ?? ""}
            onChange={(event) => setSubjectId(event.target.value ? Number(event.target.value) : null)}
          >
            <option value="">No Subject</option>
            {subjects.map((subject) => (
              <option key={subject.id} value={subject.id}>
                {subject.name}
              </option>
            ))}
          </select>
        </div>
        <div className="field">
          <span className="field-label" id={`idea-links-${idea.id}`}>
            Links
          </span>
          {links.length > 0 ? (
            <ul className="link-list" aria-labelledby={`idea-links-${idea.id}`}>
              {links.map((link, index) => {
                const href = safeHref(link.url);
                return (
                  <li key={`${link.url}-${index}`}>
                    {href ? (
                      <a href={href} target="_blank" rel="noopener noreferrer">
                        {link.title || sourceLabel({ url: link.url, filename: "" })}
                      </a>
                    ) : (
                      link.url
                    )}
                    <span className="source">{link.url}</span>
                    <button
                      type="button"
                      className="link-button"
                      onClick={() => setLinks(links.filter((_, i) => i !== index))}
                    >
                      Remove
                    </button>
                  </li>
                );
              })}
            </ul>
          ) : null}
          <div className="add-link">
            <input
              aria-label="Add a link"
              inputMode="url"
              placeholder="https://"
              value={newLink}
              onChange={(event) => setNewLink(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter") {
                  event.preventDefault();
                  addLink();
                }
              }}
            />
            <button type="button" className="button button-small button-quiet" onClick={addLink}>
              Add link
            </button>
          </div>
        </div>
        <div className="form-actions">
          <button type="submit" className="button" disabled={busy || !title.trim()}>
            Save changes
          </button>
          <button type="button" className="button button-quiet" onClick={onCancel}>
            Cancel
          </button>
        </div>
      </form>

      <div className="idea-moves">
        {idea.status === "open" ? (
          <>
            {idea.core_text === null ? (
              <button type="button" className="button button-small" disabled={busy} onClick={() => void write()}>
                Write the Core text
              </button>
            ) : (
              <Link className="button button-small" to={`/workshop/${idea.id}`}>
                Open in the Workshop
              </Link>
            )}
            <button type="button" className="button button-small button-quiet" disabled={busy} onClick={() => void move("closed")}>
              Close the Idea
            </button>
            {idea.core_text === null ? (
              <button type="button" className="button button-small button-quiet" disabled={busy} onClick={() => void move("discarded")}>
                Discard
              </button>
            ) : null}
          </>
        ) : null}
        {idea.status === "closed" ? (
          <button type="button" className="button button-small button-quiet" disabled={busy} onClick={() => void move("open")}>
            Reopen
          </button>
        ) : null}
        {idea.status === "discarded" ? (
          <>
            <button type="button" className="button button-small button-quiet" disabled={busy} onClick={() => void move("open")}>
              Restore
            </button>
            {confirming ? (
              <>
                <span className="quiet small-print">Delete it for good? This cannot be undone.</span>
                <button
                  type="button"
                  className="button button-small button-danger"
                  disabled={busy}
                  onClick={() => void act(() => deleteIdea(idea.id))}
                >
                  Delete for good
                </button>
                <button type="button" className="button button-small button-quiet" onClick={() => setConfirming(false)}>
                  Keep it
                </button>
              </>
            ) : (
              <button type="button" className="button button-small button-quiet" onClick={() => setConfirming(true)}>
                Delete for good
              </button>
            )}
          </>
        ) : null}
      </div>
      {error ? <ErrorNotice error={error} /> : null}
      {idea.status === "open" ? <SharpenPanel ideaId={idea.id} onChanged={onChanged} /> : null}
      {idea.status === "open" ? <JudgePanel ideaId={idea.id} which="idea" hasSources={idea.links.length > 0} /> : null}
    </div>
  );
}
