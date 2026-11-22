import { type FormEvent, useEffect, useState } from "react";
import { Link, NavLink, useLocation, useNavigate, useParams } from "react-router";

import { type ApiError, asApiError } from "../api";
import { DoneCheckPanel } from "../components/DoneCheck";
import { ErrorNotice } from "../components/ErrorNotice";
import { IdeaFields, useIdeaEdits } from "../components/IdeaFields";
import { JudgePanel } from "../components/JudgePanel";
import { ReloadFailed } from "../components/ReloadFailed";
import { ScreenTitle } from "../components/ScreenTitle";
import { SharpenPanel } from "../components/SharpenPanel";
import { drop, type Idea, type IdeaLink, ideaToOpen, later, listIdeas, readIdea } from "../ideas";
import { listSubjects, type Subject } from "../knowledge";
import { DECIDING, IDEAS } from "../screens";
import { useLoad } from "../useLoad";
import { startCoreText } from "../workshop";

// Deciding (docs/SPEC.md, section 4.2): the Ideas on the table at the left, the one opened at
// the right, worked on until the Author knows. Its words, note and links; Sharpen; the Judge,
// one line per Criterion; Has it been done?. It ends in Go (the Core text starts), Later (back
// to Ideas) or Drop (discarded, with an optional reason that teaches the Suggestion run).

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
    <article>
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
    return <p className="quiet">Loading…</p>;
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
  const [dropping, setDropping] = useState(false);
  const [reason, setReason] = useState("");
  const navigate = useNavigate();
  const title = edits.title.trim() || idea.title;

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
    void act("save", async () => {
      const saved = await edits.keep();
      if (saved) onSaved(saved);
      setBusy(null);
    });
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
      onMoved(`“${title}” was dropped. To bring it back, restore it under Discarded on Ideas.`);
    });
  };

  return (
    <div className="deciding-work">
      <h2 className="deciding-idea-title">{idea.title}</h2>
      <div className="deciding-columns">
        <section className="deciding-idea" aria-labelledby="the-idea-heading">
          <h3 id="the-idea-heading" className="judge-title">
            The Idea
          </h3>
          <form className="stack" onSubmit={save}>
            <IdeaFields edits={edits} subjects={subjects} onError={setError} />
            {edits.edited ? (
              <div className="form-actions">
                <button type="submit" className="button button-small" disabled={busy !== null || !edits.title.trim()}>
                  Save changes
                </button>
              </div>
            ) : null}
          </form>
          <SharpenPanel ideaId={idea.id} onChanged={onSharpened} />
        </section>
        <section className="deciding-worth" aria-labelledby="worth-heading">
          <h3 id="worth-heading" className="deciding-worth-title">
            Is it worth your time?
          </h3>
          <JudgePanel ideaId={idea.id} which="idea" hasSources={idea.links.length > 0} compact onJudged={onJudged} />
          <DoneCheckPanel idea={idea} onAdd={addLink} />
        </section>
      </div>

      <section className="deciding-decision" aria-labelledby="decision-heading">
        <h3 id="decision-heading" className="deciding-worth-title">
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
    </div>
  );
}
