import { type FormEvent, useEffect, useRef, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router";

import { type ApiError, asApiError } from "../api";
import { DecideNow } from "../components/DecideNow";
import { ErrorNotice } from "../components/ErrorNotice";
import { Fold } from "../components/Fold";
import { IdeaFields, useIdeaEdits } from "../components/IdeaFields";
import { ReloadFailed } from "../components/ReloadFailed";
import { ScreenTitle } from "../components/ScreenTitle";
import {
  captureIdea,
  changeIdea,
  decideOn,
  deleteIdea,
  type Idea,
  listIdeas,
  type IdeaStatus,
} from "../ideas";
import { addedOn, listSubjects, type Subject } from "../knowledge";
import { DECIDING, IDEAS, INSPIRATION } from "../screens";
import { mayDropUnsaved } from "../useLeaveGuard";
import { useLoad } from "../useLoad";
import { Loading } from "../components/Loading";

// Ideas (docs/SPEC.md, sections 4.2 and 4.9): capture one in a line, then Decide on this now
// takes it on to Deciding. Its one main thing is the open Ideas waiting here, one line each,
// opened in place for quick changes; **Decide on this** moves one to Deciding. The closed and
// the discarded Ideas are folded below. Suggestions are on Inspiration, the Judge and Sharpen
// on Deciding.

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
  const [filter, setFilter] = useState<number | null>(null);
  // Bumped when an Idea moves, so the folded lists load again too.
  const [moved, setMoved] = useState(0);
  // The open Ideas here are those not yet being decided on and without a Core text.
  const ideas = useLoad(() => listIdeas("open", filter, "new"), [filter]);
  const subjectList = subjects.state.status === "ready" ? subjects.state.data : [];
  const counts = ideas.state.status === "ready" ? ideas.state.data.counts : null;
  const changed = () => {
    ideas.reload();
    setMoved((n) => n + 1);
  };
  const many = (n: number) => (n === 1 ? "1 Idea" : `${n} Ideas`);

  return (
    <article className="page page-read">
      <ScreenTitle screen={IDEAS} />
      <p className="purpose">{IDEAS.purpose}</p>

      <Capture subjects={subjectList} onCaptured={ideas.reload} />

      <section className="section ideas-open" aria-labelledby="ideas-heading">
        <div className="ideas-head">
          <h2 id="ideas-heading" className="ideas-title">
            Open Ideas {counts ? <span className="count">{counts.new}</span> : null}
          </h2>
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
          {counts && counts.deciding > 0 ? (
            <Link className="hint" to={DECIDING.path}>
              {counts.deciding} on Deciding
            </Link>
          ) : null}
        </div>

        {ideas.state.status === "failed" ? <ErrorNotice error={ideas.state.error} onRetry={ideas.reload} /> : null}
        {ideas.state.status === "ready" ? <ReloadFailed error={ideas.state.reloadError} onRetry={ideas.reload} /> : null}
        {ideas.state.status === "ready" ? (
          <IdeaList
            ideas={ideas.state.data.ideas}
            status="open"
            filtered={filter !== null}
            subjects={subjectList}
            onChanged={changed}
          />
        ) : null}
      </section>

      <div className="ideas-folds">
        <Fold
          title="Closed Ideas"
          line={counts ? `${many(counts.closed)}, closed in the Content Workshop` : ""}
          className="ideas-closed"
          lazy
        >
          <FoldedIdeas status="closed" filter={filter} moved={moved} subjects={subjectList} onChanged={changed} />
        </Fold>
        <Fold
          title="Discarded Ideas"
          line={counts ? `${many(counts.discarded)}, discarded here or dropped on Deciding` : ""}
          className="ideas-discarded"
          lazy
        >
          <FoldedIdeas status="discarded" filter={filter} moved={moved} subjects={subjectList} onChanged={changed} />
        </Fold>
      </div>
    </article>
  );
}

// The closed or the discarded Ideas, loaded once their fold is first opened.
function FoldedIdeas({
  status,
  filter,
  moved,
  subjects,
  onChanged,
}: {
  status: "closed" | "discarded";
  filter: number | null;
  moved: number;
  subjects: Subject[];
  onChanged: () => void;
}) {
  const ideas = useLoad(() => listIdeas(status, filter), [status, filter]);
  // An Idea moved: load again, keeping the list on screen if that fails (useLoad).
  const seen = useRef(moved);
  const { reload } = ideas;
  useEffect(() => {
    if (seen.current !== moved) {
      seen.current = moved;
      reload();
    }
  }, [moved, reload]);
  if (ideas.state.status === "failed") {
    return <ErrorNotice error={ideas.state.error} onRetry={ideas.reload} />;
  }
  if (ideas.state.status !== "ready") {
    return <Loading />;
  }
  return (
    <>
      <ReloadFailed error={ideas.state.reloadError} onRetry={ideas.reload} />
      <IdeaList
        ideas={ideas.state.data.ideas}
        status={status}
        filtered={filter !== null}
        subjects={subjects}
        onChanged={onChanged}
      />
    </>
  );
}

// ── Capturing ─────────────────────────────────────────────────────────────────────────

function Capture({ subjects, onCaptured }: { subjects: Subject[]; onCaptured: () => void }) {
  const [text, setText] = useState("");
  const [subjectId, setSubjectId] = useState<number | null>(rememberedSubject);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const [captured, setCaptured] = useState<{ id: number; title: string } | null>(null);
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
      setCaptured({ id: idea.id, title: idea.title });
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
            setCaptured(null);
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
      {captured ? (
        <DecideNow key={captured.id} ideaId={captured.id}>
          <p>Captured “{captured.title}”. It waits under Open Ideas.</p>
        </DecideNow>
      ) : (
        <p className="hint">Press Enter to capture. A web address in the line is kept as a link.</p>
      )}
      {error ? <ErrorNotice error={error} /> : null}
    </form>
  );
}

// ── The list ──────────────────────────────────────────────────────────────────────────

function EmptyOpen() {
  return (
    <p className="empty">
      No Ideas waiting. Capture one above, a sentence is enough, or find some on{" "}
      <Link to={INSPIRATION.path}>Inspiration</Link>.
    </p>
  );
}

const EMPTY: Record<Exclude<IdeaStatus, "open">, string> = {
  closed: "No closed Ideas. An Idea is closed in the Content Workshop when nothing more will come of it.",
  discarded: "Nothing discarded or dropped.",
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
  // An address ending in #idea-12, as the start page's Continue gives, opens that Idea.
  const { hash } = useLocation();
  const [openId, setOpenId] = useState<number | null>(() => {
    const asked = /^#idea-(\d+)$/.exec(hash);
    return asked ? Number(asked[1]) : null;
  });
  if (ideas.length === 0) {
    if (filtered) return <p className="empty">No Ideas here for this Subject.</p>;
    return status === "open" ? <EmptyOpen /> : <p className="empty">{EMPTY[status]}</p>;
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
    idea.judged ? "judged" : "",
    idea.links.length === 1 ? "1 link" : idea.links.length > 1 ? `${idea.links.length} links` : "",
    `captured ${addedOn(idea.created_at)}`,
  ].filter(Boolean);

  return (
    <li className={`idea${open ? " idea-open" : ""}`}>
      <button type="button" className="idea-head" aria-expanded={open} onClick={onToggle}>
        <span className="idea-title">{idea.title}</span>
        <span className="idea-facts">{facts.join(", ")}</span>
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
  const edits = useIdeaEdits(idea);
  const [confirming, setConfirming] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const navigate = useNavigate();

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

  // Decide on this: what was typed is saved first, then the Idea opens on Deciding.
  const decide = async () => {
    setBusy(true);
    setError(null);
    try {
      await edits.keep();
      await decideOn(idea.id);
      edits.release();
      navigate(`${DECIDING.path}/${idea.id}`);
    } catch (caught) {
      setError(asApiError(caught));
      setBusy(false);
    }
  };

  const save = (event: FormEvent) => {
    event.preventDefault();
    void act(() => edits.keep());
  };

  // Moving the Idea on (discarded, reopened, restored) keeps what was typed here first.
  const move = (status: IdeaStatus) =>
    act(async () => {
      await edits.keep();
      await changeIdea(idea.id, { status });
    });

  return (
    <div className="idea-editor">
      <form className="stack" onSubmit={save}>
        <IdeaFields edits={edits} subjects={subjects} onError={setError} />
        <div className="form-actions">
          <button type="submit" className="button button-quiet" disabled={busy || !edits.title.trim() || !edits.edited}>
            Save changes
          </button>
          <button type="button" className="button button-quiet" onClick={onCancel}>
            Cancel
          </button>
        </div>
      </form>

      <div className="idea-moves">
        {idea.status === "open" && idea.core_text === null ? (
          <>
            <button type="button" className="button button-small" disabled={busy || !edits.title.trim()} onClick={() => void decide()}>
              Decide on this
            </button>
            <button type="button" className="button button-small button-quiet" disabled={busy} onClick={() => void move("discarded")}>
              Discard
            </button>
          </>
        ) : null}
        {idea.status === "closed" ? (
          <>
            <button type="button" className="button button-small button-quiet" disabled={busy} onClick={() => void move("open")}>
              Reopen
            </button>
            <span className="hint">It goes back to the Content Workshop, with its Core text.</span>
          </>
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
    </div>
  );
}
