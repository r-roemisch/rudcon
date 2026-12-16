import { type FormEvent, type ReactNode, useCallback, useEffect, useState } from "react";
import { Link, NavLink, useLocation, useNavigate, useParams } from "react-router";

import { type ApiError, asApiError } from "../api";
import { DoneCheckPanel } from "../components/DoneCheck";
import { ErrorNotice } from "../components/ErrorNotice";
import { Fold } from "../components/Fold";
import { IdeaFields, useIdeaEdits } from "../components/IdeaFields";
import { JudgePanel } from "../components/JudgePanel";
import { ReloadFailed } from "../components/ReloadFailed";
import { ScreenTitle } from "../components/ScreenTitle";
import { SharpenPanel } from "../components/SharpenPanel";
import { drop, type Idea, type IdeaLink, ideaToOpen, later, listIdeas, readIdea } from "../ideas";
import { ideaVerdicts, type Verdict } from "../judge";
import { listSubjects, type Subject } from "../knowledge";
import { DECIDING, IDEAS } from "../screens";
import { useLoad } from "../useLoad";
import { startCoreText } from "../workshop";
import { Loading } from "../components/Loading";

// Deciding (docs/SPEC.md, sections 4.2 and 4.9): the Ideas on the table at the left, the one
// opened at the right. Its one main thing is the decision on that Idea: its title and note,
// then Go (the Core text starts), Later (back to Ideas) or Drop (discarded, with an optional
// reason that teaches the Suggestion run). The helpers are folded under it, each fold saying
// how it stands: the Judge, one line per Criterion; Has it been done?; Sharpen; and the
// Idea's words, note, Subject and links, to change.

const LAST_KEY = "rudcon-deciding-last";

function lastOpened(): number | null {
  try {
    const value = localStorage.getItem(LAST_KEY);
    return value ? Number(value) : null;
  } catch {
    return null;
  }
}

function rememberOpened(id: number | null) {
  try {
    if (id === null) {
      localStorage.removeItem(LAST_KEY);
    } else {
      localStorage.setItem(LAST_KEY, String(id));
    }
  } catch {
    // Storage is blocked: Deciding opens the first Idea instead.
  }
}

function day(iso: string): string {
  return new Date(iso).toLocaleDateString(undefined, { day: "numeric", month: "short" });
}

// The Judge's latest Verdict in one line, for its fold: each Criterion with its level, as a
// row of small marks. An unsure one is marked so; one the Judge gave no answer on says that.
function VerdictLine({ verdict }: { verdict: Verdict }) {
  return (
    <span className="verdict-marks">
      {verdict.results.map((result) => {
        const none = result.refused || (result.kind === "level" && result.level === null);
        const value =
          result.kind === "percent" ? `${result.percent}%` : String(Math.min(5, Math.max(1, Math.round(result.level ?? 1))));
        return (
          <span key={result.key} className="verdict-mark" data-unsure={!none && result.sure === false ? "" : undefined}>
            {result.name} {none ? <span className="verdict-mark-none">no answer</span> : <strong>{value}</strong>}
            {!none && result.sure === false ? <span className="visually-hidden"> (unsure)</span> : null}
          </span>
        );
      })}
    </span>
  );
}

// What a move said ("… went back to Ideas."), carried with the address: a new address
// starts the screen afresh (Shell), and the notice has to outlive that.
interface Moved {
  notice?: string;
}

export function DecidingPage() {
  const { ideaId } = useParams();
  const asked = ideaId ? Number(ideaId) : null;
  const navigate = useNavigate();
  const location = useLocation();
  const notice = (location.state as Moved | null)?.notice ?? null;
  const subjects = useLoad(listSubjects, []);
  const onTable = useLoad(() => listIdeas("open", null, "deciding"), []);
  const subjectList = subjects.state.status === "ready" ? subjects.state.data : [];
  const ideas = onTable.state.status === "ready" ? onTable.state.data.ideas : null;

  // Without an Idea in the address: the one last worked on here, or else the first.
  useEffect(() => {
    if (ideas && asked === null) {
      const open = ideaToOpen(ideas, null, lastOpened());
      if (open !== null) {
        navigate(`${DECIDING.path}/${open}`, { replace: true, state: location.state });
      }
    }
  }, [ideas, asked, navigate, location.state]);

  const names = new Map(subjectList.map((s) => [s.id, s.name]));
  const moved = (said: string) => {
    rememberOpened(null);
    navigate(DECIDING.path, { state: { notice: said } satisfies Moved });
  };

  return (
    <article className="page page-wide">
      <ScreenTitle screen={DECIDING} />
      <p className="purpose">{DECIDING.purpose}</p>
      {notice ? (
        <p className="notice notice-done" role="status">
          {notice}
        </p>
      ) : null}
      {onTable.state.status === "failed" ? <ErrorNotice error={onTable.state.error} onRetry={onTable.reload} /> : null}
      {onTable.state.status === "ready" ? <ReloadFailed error={onTable.state.reloadError} onRetry={onTable.reload} /> : null}

      {ideas && ideas.length === 0 ? (
        <p className="empty">
          Nothing to decide on. On <Link to={IDEAS.path}>Ideas</Link>, open an Idea and press Decide on this.
        </p>
      ) : null}

      {ideas && ideas.length > 0 ? (
        <div className="deciding">
          <nav className="deciding-table" aria-labelledby="table-heading">
            <h2 id="table-heading" className="deciding-table-title">
              On the table <span className="count">{ideas.length}</span>
            </h2>
            <ul className="deciding-picks">
              {ideas.map((idea) => (
                <li key={idea.id}>
                  <NavLink to={`${DECIDING.path}/${idea.id}`} className="deciding-pick">
                    <span className="deciding-pick-title">{idea.title}</span>
                    <span className="deciding-pick-facts">
                      {[idea.subject_id === null ? "" : names.get(idea.subject_id), idea.judged ? "judged" : "not judged yet"]
                        .filter(Boolean)
                        .join(", ")}
                    </span>
                  </NavLink>
                </li>
              ))}
            </ul>
            <label className="deciding-picker">
              <span>Idea</span>
              <select value={asked ?? ""} onChange={(event) => navigate(`${DECIDING.path}/${event.target.value}`)}>
                {ideas.map((idea) => (
                  <option key={idea.id} value={idea.id}>
                    {idea.title}
                  </option>
                ))}
              </select>
            </label>
          </nav>
          <div className="deciding-main">
            {asked !== null && ideas.some((i) => i.id === asked) ? (
              <IdeaOnTable key={asked} ideaId={asked} subjects={subjectList} onMoved={moved} onJudged={onTable.reload} />
            ) : asked !== null ? (
              <p className="notice">
                This Idea is not on Deciding. It may be on <Link to={IDEAS.path}>Ideas</Link>, or in the Content
                Workshop.
              </p>
            ) : null}
          </div>
        </div>
      ) : null}
    </article>
  );
}

function IdeaOnTable({
  ideaId,
  subjects,
  onMoved,
  onJudged,
}: {
  ideaId: number;
  subjects: Subject[];
  onMoved: (said: string) => void;
  onJudged: () => void;
}) {
  const [idea, setIdea] = useState<Idea | null>(null);
  // Changes made elsewhere (a Sharpen variant used) start the form again from the Idea.
  const [formKey, setFormKey] = useState(0);
  const [error, setError] = useState<ApiError | null>(null);

  useEffect(() => {
    rememberOpened(ideaId);
    readIdea(ideaId).then(setIdea, (caught: unknown) => setError(asApiError(caught)));
  }, [ideaId]);

  const fromServer = () =>
    readIdea(ideaId).then(
      (fresh) => {
        setIdea(fresh);
        setFormKey((key) => key + 1);
      },
      (caught: unknown) => setError(asApiError(caught)),
    );

  if (error && !idea) {
    return <ErrorNotice error={error} />;
  }
  if (!idea) {
    return <Loading />;
  }
  return (
    <IdeaWork
      key={formKey}
      idea={idea}
      subjects={subjects}
      onSaved={setIdea}
      onSharpened={() => void fromServer()}
      onMoved={onMoved}
      onJudged={onJudged}
    />
  );
}

function IdeaWork({
  idea,
  subjects,
  onSaved,
  onSharpened,
  onMoved,
  onJudged,
}: {
  idea: Idea;
  subjects: Subject[];
  onSaved: (idea: Idea) => void;
  onSharpened: () => void;
  onMoved: (said: string) => void;
  onJudged: () => void;
}) {
  const edits = useIdeaEdits(idea);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [fieldError, setFieldError] = useState<ApiError | null>(null);
  const [dropping, setDropping] = useState(false);
  const [reason, setReason] = useState("");
  // The latest Verdict, for the Judge's fold line; undefined while it loads.
  const [verdict, setVerdict] = useState<Verdict | null | undefined>(undefined);
  const [variants, setVariants] = useState(0);
  const navigate = useNavigate();
  const title = edits.title.trim() || idea.title;

  const loadVerdict = useCallback(
    () => ideaVerdicts(idea.id).then((found) => setVerdict(found[0] ?? null), () => setVerdict(null)),
    [idea.id],
  );
  useEffect(() => {
    void loadVerdict();
  }, [loadVerdict]);

  const act = async (kind: string, work: () => Promise<void>) => {
    setBusy(kind);
    setError(null);
    try {
      await work();
    } catch (caught) {
      setError(asApiError(caught));
      setBusy(null);
    }
  };

  const save = (event: FormEvent) => {
    event.preventDefault();
    setFieldError(null);
    setBusy("save");
    edits.keep().then(
      (saved) => {
        if (saved) onSaved(saved);
        setBusy(null);
      },
      (caught: unknown) => {
        setFieldError(asApiError(caught));
        setBusy(null);
      },
    );
  };

  // A page found by Has it been done? joins the Idea's links, with what was typed, saved.
  const addLink = async (link: IdeaLink) => {
    const saved = await edits.keep([...edits.links, link]);
    if (saved) onSaved(saved);
  };

  // Each move saves what was typed first, so nothing written here is lost.
  const go = () =>
    act("go", async () => {
      await edits.keep();
      await startCoreText(idea.id);
      edits.release();
      navigate(`/workshop/${idea.id}`);
    });
  const putBack = () =>
    act("later", async () => {
      await edits.keep();
      await later(idea.id);
      edits.release();
      onMoved(`“${title}” went back to Ideas.`);
    });
  const dropIt = (event: FormEvent) => {
    event.preventDefault();
    void act("drop", async () => {
      await edits.keep();
      await drop(idea.id, reason);
      edits.release();
      onMoved(`“${title}” was dropped. To bring it back, restore it under Discarded Ideas on Ideas.`);
    });
  };

  const subject = idea.subject_id === null ? null : subjects.find((s) => s.id === idea.subject_id)?.name;
  const facts = [
    subject ?? "No Subject",
    idea.links.length === 1 ? "1 link" : `${idea.links.length} links`,
    idea.deciding_since ? `on Deciding since ${day(idea.deciding_since)}` : "",
  ].filter(Boolean);
  const note = edits.note.trim();
  const done = idea.done_check;

  let judgeLine: ReactNode = "Not judged yet";
  if (verdict === undefined) {
    judgeLine = "";
  } else if (verdict) {
    judgeLine = <VerdictLine verdict={verdict} />;
  }

  return (
    <div className="deciding-work">
      <p className="deciding-facts">{facts.join(", ")}</p>
      <h2 className="deciding-idea-title">{idea.title}</h2>
      {note ? <p className="deciding-note">{note}</p> : <p className="deciding-note deciding-note-empty">No note yet.</p>}

      <section className="deciding-decision" aria-labelledby="decision-heading">
        <h3 id="decision-heading" className="visually-hidden">
          Your decision
        </h3>
        <div className="form-actions">
          <button type="button" className="button" disabled={busy !== null || !edits.title.trim()} onClick={() => void go()}>
            {busy === "go" ? "Starting…" : "Go: write the Core text"}
          </button>
          <button type="button" className="button button-quiet" disabled={busy !== null} onClick={() => void putBack()}>
            Later
          </button>
          <button
            type="button"
            className="button button-quiet"
            disabled={busy !== null}
            aria-expanded={dropping}
            onClick={() => setDropping(!dropping)}
          >
            Drop
          </button>
        </div>
        {dropping ? (
          <form className="drop-form" onSubmit={dropIt}>
            <label htmlFor={`drop-reason-${idea.id}`}>
              Why drop it? <span className="hint">Optional. Your reason teaches the Suggestions what you don't want.</span>
            </label>
            <div className="add-link">
              <input
                id={`drop-reason-${idea.id}`}
                value={reason}
                maxLength={500}
                placeholder="Done to death, too technical, not my audience…"
                onChange={(event) => setReason(event.target.value)}
              />
              <button type="submit" className="button button-small button-danger" disabled={busy !== null}>
                Drop it
              </button>
              <button type="button" className="button button-small button-quiet" onClick={() => setDropping(false)}>
                Keep it
              </button>
            </div>
          </form>
        ) : null}
        {error ? <ErrorNotice error={error} /> : null}
      </section>

      <div className="deciding-folds">
        <Fold title="The Judge" line={judgeLine} className="deciding-judge" open={Boolean(verdict)}>
          <JudgePanel
            ideaId={idea.id}
            which="idea"
            hasSources={idea.links.length > 0}
            compact
            onJudged={() => {
              onJudged();
              void loadVerdict();
            }}
          />
        </Fold>
        <Fold
          title="Has it been done?"
          line={
            done
              ? `Searched on ${day(done.at)}, ${done.links.length === 1 ? "1 page" : `${done.links.length} pages`} found`
              : "A web search for what is already published on it"
          }
          className="deciding-done"
        >
          <DoneCheckPanel idea={idea} onAdd={addLink} onAnswered={(answer) => onSaved({ ...idea, done_check: answer })} />
        </Fold>
        <Fold
          title="Sharpen"
          line={
            variants
              ? `${variants === 1 ? "1 variant" : `${variants} variants`} to look at`
              : "For a vague Idea: up to three sharper variants"
          }
          className="deciding-sharpen"
        >
          <SharpenPanel ideaId={idea.id} onChanged={onSharpened} onVariants={setVariants} />
        </Fold>
        <Fold
          title="Change the Idea"
          line={edits.edited ? "Changed, not saved yet" : "Its words, note, Subject and links"}
          className="deciding-change"
        >
          <form className="stack" onSubmit={save}>
            <IdeaFields edits={edits} subjects={subjects} onError={setFieldError} />
            {edits.edited ? (
              <div className="form-actions">
                <button type="submit" className="button button-small" disabled={busy !== null || !edits.title.trim()}>
                  Save changes
                </button>
              </div>
            ) : null}
            {fieldError ? <ErrorNotice error={fieldError} /> : null}
          </form>
        </Fold>
      </div>
    </div>
  );
}
