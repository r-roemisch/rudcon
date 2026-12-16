import { type FormEvent, useState } from "react";
import { Link } from "react-router";

import { type ApiError, asApiError } from "../api";
import { ConfirmButton } from "../components/ConfirmButton";
import { ErrorNotice } from "../components/ErrorNotice";
import { LessonsSection } from "../components/LessonsSection";
import { PageNav } from "../components/PageNav";
import { ScreenTitle } from "../components/ScreenTitle";
import { addSubject, changeSubject, listSubjects, removeSubject, type Subject } from "../knowledge";
import { readToolDefaults, saveToolDefaults } from "../chat";
import { addCriterion, readCriteria, removeCriterion } from "../judge";
import { SETTINGS } from "../screens";
import {
  backUpNow,
  readBackups,
  readSettings,
  saveBlogFolder,
  savePreviewName,
  saveVoiceGuide,
  type Settings,
  switchDemoMode,
} from "../settings";
import { useLeaveGuard } from "../useLeaveGuard";
import { useLoad } from "../useLoad";

export function SettingsPage() {
  const subjects = useLoad(listSubjects, []);
  const settings = useLoad(readSettings, []);

  return (
    <article className="page page-read">
      <ScreenTitle screen={SETTINGS} />
      <p className="purpose">{SETTINGS.purpose}</p>
      <PageNav
        parts={[
          ["subjects", "Subjects"],
          ["voice-guide", "Voice guide"],
          ["preview-name", "Name in previews"],
          ["blog-folder", "Blog post folder"],
          ["criteria", "Criteria"],
          ["tools", "Tools"],
          ["lessons", "Lessons"],
          ["demo-mode", "Demo mode"],
          ["backups", "Backups"],
          ["tracing", "Tracing"],
        ]}
      />

      <section className="section" id="subjects" aria-labelledby="subjects-heading">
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

      {settings.state.status === "failed" ? (
        <section className="section">
          <ErrorNotice error={settings.state.error} onRetry={settings.reload} />
        </section>
      ) : null}
      {settings.state.status === "ready" ? (
        <>
          <VoiceGuide initial={settings.state.data.voice_guide} />
          <PreviewName initial={settings.state.data.preview_name} />
          <BlogFolder initial={settings.state.data.blog_folder} />
          <CriteriaSection />
          <ToolsSection />
          <LessonsSection />
          <DemoMode on={settings.state.data.demo} />
          <BackupsSection />
          <section className="section" id="tracing" aria-labelledby="tracing-heading">
            <h2 id="tracing-heading" className="section-title">
              Tracing
            </h2>
            <p className="section-lead">
              {settings.state.data.tracing.on
                ? `On: the chat, the Council and Suggestion runs send traces to Langfuse at ${settings.state.data.tracing.host}. Traces contain your texts.`
                : `Off. ${settings.state.data.tracing.reason} With both Langfuse keys in .env, the chat, the Council and Suggestion runs send traces there. Traces contain your texts, so it is your choice.`}
            </p>
          </section>
        </>
      ) : null}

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

function VoiceGuide({ initial }: { initial: string }) {
  const [text, setText] = useState(initial);
  const [saved, setSaved] = useState(initial);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const changed = text.trim() !== saved;
  useLeaveGuard(changed);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const result = await saveVoiceGuide(text);
      setSaved(result.voice_guide);
      setText(result.voice_guide);
    } catch (caught) {
      setError(asApiError(caught));
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="section" id="voice-guide" aria-labelledby="voice-heading">
      <h2 id="voice-heading" className="section-title">
        Voice guide
      </h2>
      <p className="section-lead">
        How your writing should sound. Every Piece a Model drafts follows it, on every Channel.
      </p>
      <form className="stack" onSubmit={(event) => void submit(event)}>
        <div className="field field-wide">
          <label htmlFor="voice-guide-text" className="visually-hidden">
            Voice guide
          </label>
          <textarea
            id="voice-guide-text"
            className="writing-field"
            rows={8}
            maxLength={20000}
            value={text}
            placeholder="For example: Short sentences. Plain words, no jargon; when a term is needed, explain it once. I speak to the reader as 'you'. No hype, no exclamation marks. Concrete examples before general rules."
            onChange={(event) => setText(event.target.value)}
          />
        </div>
        <div className="form-actions">
          <button type="submit" className="button" disabled={busy || !changed}>
            Save the Voice guide
          </button>
          <span className={`save-state ${changed ? "save-unsaved" : "save-saved"}`} role="status">
            {changed ? "Not saved yet" : saved ? "Saved" : ""}
          </span>
        </div>
        {error ? <ErrorNotice error={error} /> : null}
      </form>
    </section>
  );
}

// The name each Piece's Preview shows it under, with its initials as the picture.
function PreviewName({ initial }: { initial: string }) {
  const [name, setName] = useState(initial);
  const [saved, setSaved] = useState(initial);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const changed = name.trim() !== saved;

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const result = await savePreviewName(name);
      setSaved(result.preview_name);
      setName(result.preview_name);
    } catch (caught) {
      setError(asApiError(caught));
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="section" id="preview-name" aria-labelledby="preview-name-heading">
      <h2 id="preview-name-heading" className="section-title">
        Name in previews
      </h2>
      <p className="section-lead">The name each Piece's Preview shows, with its initials as the picture.</p>
      <form className="stack" onSubmit={(event) => void submit(event)}>
        <div className="field">
          <label htmlFor="preview-name-text">Name</label>
          <input
            id="preview-name-text"
            value={name}
            maxLength={60}
            placeholder="You"
            onChange={(event) => setName(event.target.value)}
          />
        </div>
        <div className="form-actions">
          <button type="submit" className="button" disabled={busy || !changed}>
            Save the name
          </button>
          <span className="save-state" role="status">
            {changed ? "Not saved yet" : saved ? `Previews show ${saved}` : "Previews show You"}
          </span>
        </div>
        {error ? <ErrorNotice error={error} /> : null}
      </form>
    </section>
  );
}

function BlogFolder({ initial }: { initial: string }) {
  const [path, setPath] = useState(initial);
  const [saved, setSaved] = useState(initial);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const result: Settings = await saveBlogFolder(path);
      setSaved(result.blog_folder);
      setPath(result.blog_folder);
    } catch (caught) {
      setError(asApiError(caught));
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="section" id="blog-folder" aria-labelledby="folder-heading">
      <h2 id="folder-heading" className="section-title">
        Blog post folder
      </h2>
      <p className="section-lead">
        Where Rudcon writes each approved Blog post as a Markdown file, for your website to publish. Usually
        the folder of posts inside your website's project.
      </p>
      <form className="stack" onSubmit={(event) => void submit(event)}>
        <div className="field">
          <label htmlFor="blog-folder-path">Folder</label>
          <input
            id="blog-folder-path"
            value={path}
            maxLength={1000}
            spellCheck={false}
            placeholder="/home/you/website/src/content/blog"
            aria-describedby="blog-folder-hint"
            onChange={(event) => setPath(event.target.value)}
          />
          <p id="blog-folder-hint" className="hint">
            The folder must exist. A path that does not start with / starts in Rudcon's own folder. Leave it
            empty to stop writing files.
          </p>
        </div>
        <div className="form-actions">
          <button type="submit" className="button" disabled={busy || path.trim() === saved}>
            Save the folder
          </button>
          {saved ? (
            <span className="save-state save-saved" role="status">
              Blog posts go to {saved}
            </span>
          ) : (
            <span className="save-state" role="status">
              No folder chosen
            </span>
          )}
        </div>
        {error ? <ErrorNotice error={error} /> : null}
      </form>
    </section>
  );
}

function DemoMode({ on }: { on: boolean }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const flip = async () => {
    setBusy(true);
    setError(null);
    try {
      await switchDemoMode(!on);
      // Every screen shows the other data now: start again from the start page.
      window.location.assign("/");
    } catch (caught) {
      setError(asApiError(caught));
      setBusy(false);
    }
  };
  return (
    <section className="section" id="demo-mode" aria-labelledby="demo-heading">
      <h2 id="demo-heading" className="section-title">
        Demo mode
      </h2>
      <p className="section-lead">
        {on
          ? "On. Every screen shows sample data about AI security, kept in a database of its own. Your own data is untouched and comes back when you switch Demo mode off."
          : "Off. For a demonstration, Demo mode fills every screen with clearly labelled sample data about AI security, kept in a database of its own. Your own data stays untouched and comes back when you switch it off. Models you call in Demo mode still count toward your monthly cap."}
      </p>
      <div className="form-actions">
        <button type="button" className={on ? "button" : "button button-quiet"} disabled={busy} onClick={() => void flip()}>
          {busy ? "Switching…" : on ? "Switch Demo mode off" : "Switch Demo mode on"}
        </button>
      </div>
      {error ? <ErrorNotice error={error} /> : null}
    </section>
  );
}

function BackupsSection() {
  const backups = useLoad(readBackups, []);
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const now = async () => {
    setBusy(true);
    setDone(false);
    setError(null);
    try {
      await backUpNow();
      setDone(true);
      backups.reload();
    } catch (caught) {
      setError(asApiError(caught));
    } finally {
      setBusy(false);
    }
  };
  const data = backups.state.status === "ready" ? backups.state.data : null;
  return (
    <section className="section" id="backups" aria-labelledby="backups-heading">
      <h2 id="backups-heading" className="section-title">
        Backups
      </h2>
      {backups.state.status === "failed" ? <ErrorNotice error={backups.state.error} onRetry={backups.reload} /> : null}
      {data ? (
        <>
          <p className="section-lead">
            Rudcon backs up your own data once a day when it starts: the database and the files in your Knowledge
            bases, never Demo mode&rsquo;s samples. It keeps the newest {data.keep}, in <code>{data.folder}</code>. The
            user guide says how to put one back.
          </p>
          <p>
            {data.latest
              ? `Last backup: ${new Date(data.latest.made_at).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" })}, ${(data.latest.size / 1_000_000).toFixed(1)} MB.`
              : "No backup yet."}
          </p>
        </>
      ) : null}
      <div className="form-actions">
        <button type="button" className="button button-quiet" disabled={busy} onClick={() => void now()}>
          {busy ? "Backing up…" : "Back up now"}
        </button>
        {done ? <span className="save-state save-saved">Backed up</span> : null}
      </div>
      {error ? <ErrorNotice error={error} /> : null}
    </section>
  );
}

function CriteriaSection() {
  const page = useLoad(readCriteria, []);
  const [which, setWhich] = useState<"idea" | "text">("idea");
  const [name, setName] = useState("");
  const [sentence, setSentence] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);

  const run = async (work: () => Promise<unknown>, after?: () => void) => {
    setBusy(true);
    setError(null);
    try {
      await work();
      after?.();
      page.reload();
    } catch (caught) {
      setError(asApiError(caught));
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="section" id="criteria" aria-labelledby="criteria-heading">
      <h2 id="criteria-heading" className="section-title">
        Criteria
      </h2>
      <p className="section-lead">
        What the Judge asks about. Each Criterion is a ladder of five written levels; you tick which ones to use each
        time you judge, and what you ticked last comes ticked next time.
      </p>
      {page.state.status === "failed" ? <ErrorNotice error={page.state.error} onRetry={page.reload} /> : null}
      {page.state.status === "ready" ? (
        <div className="criteria-sets">
          {(["idea", "text"] as const).map((set) => (
            <div key={set} className="criteria-set">
              <h3 className="rules-title">{set === "idea" ? "For Ideas" : "For finished Core texts"}</h3>
              <ul className="criteria-list">
                {page.state.status === "ready"
                  ? page.state.data[set].map((criterion) => (
                      <li key={criterion.key}>
                        <details>
                          <summary>
                            <span className="part-name">{criterion.name}</span>
                            {criterion.own ? <span className="hint"> yours</span> : null}
                          </summary>
                          <p className="criterion-question">{criterion.question}</p>
                          <ol className="criterion-ladder">
                            {criterion.levels.map((level) => (
                              <li key={level}>{level}</li>
                            ))}
                          </ol>
                          {criterion.own ? (
                            <ConfirmButton
                              label={`Remove ${criterion.name}`}
                              question={`Remove ${criterion.name}? Rudcon stops judging by it.`}
                              confirm="Remove it"
                              disabled={busy}
                              onConfirm={() => void run(() => removeCriterion(criterion.key))}
                            />
                          ) : null}
                        </details>
                      </li>
                    ))
                  : null}
              </ul>
            </div>
          ))}
          <p className="hint">
            Every Piece draft is also read on one more Criterion, Reads as AI-written, given as a percentage. It is a
            reading of style, not proof of authorship.
          </p>
        </div>
      ) : null}
      <form
        className="stack add-panel criteria-add"
        onSubmit={(event) => {
          event.preventDefault();
          void run(() => addCriterion(which, name, sentence), () => {
            setName("");
            setSentence("");
          });
        }}
      >
        <h3 className="rules-title">Add your own</h3>
        <div className="field">
          <label htmlFor="criterion-set">For</label>
          <select id="criterion-set" value={which} onChange={(event) => setWhich(event.target.value as "idea" | "text")}>
            <option value="idea">Ideas</option>
            <option value="text">Finished Core texts</option>
          </select>
        </div>
        <div className="field">
          <label htmlFor="criterion-name">Name</label>
          <input id="criterion-name" value={name} maxLength={60} onChange={(event) => setName(event.target.value)} required />
        </div>
        <div className="field">
          <label htmlFor="criterion-sentence">The question, in one sentence</label>
          <input
            id="criterion-sentence"
            value={sentence}
            maxLength={300}
            placeholder="For example: Does it fit the book I am writing?"
            onChange={(event) => setSentence(event.target.value)}
            required
          />
          <p className="hint">It is answered on the ladder from "not at all" to "fully".</p>
        </div>
        <div className="form-actions">
          <button type="submit" className="button" disabled={busy || !name.trim() || !sentence.trim()}>
            Add the Criterion
          </button>
        </div>
        {error ? <ErrorNotice error={error} /> : null}
      </form>
    </section>
  );
}

const TOOL_NAMES: Record<string, [string, string]> = {
  knowledge_base: ["Knowledge base", "Searches the Subject's Knowledge base and your published texts."],
  archive: ["Archive", "Lists and reads what you have published."],
  statistics: ["Channel statistics", "Reads the stored numbers and your best Pieces."],
  ideas: ["Ideas", "Reads your existing Ideas, so nothing is suggested twice."],
  web_search: ["Web search", "Searches the live web, after showing you the searches and their cost."],
};

function ToolsSection() {
  const loaded = useLoad(readToolDefaults, []);
  const [error, setError] = useState<ApiError | null>(null);
  const [defaults, setDefaults] = useState<Record<string, boolean> | null>(null);
  const shown = defaults ?? (loaded.state.status === "ready" ? loaded.state.data.defaults : null);
  const flip = async (key: string) => {
    if (!shown) {
      return;
    }
    setError(null);
    try {
      setDefaults((await saveToolDefaults({ [key]: !shown[key] })).defaults);
    } catch (caught) {
      setError(asApiError(caught));
    }
  };
  return (
    <section className="section" id="tools" aria-labelledby="tools-heading">
      <h2 id="tools-heading" className="section-title">
        Tools
      </h2>
      <p className="section-lead">
        What the chat and Suggestion runs may use, switched on by default. You switch each one on or off before
        every message or run too.
      </p>
      {loaded.state.status === "failed" ? <ErrorNotice error={loaded.state.error} onRetry={loaded.reload} /> : null}
      {shown ? (
        <ul className="tool-defaults">
          {Object.entries(TOOL_NAMES).map(([key, [name, what]]) => (
            <li key={key}>
              <label>
                <input type="checkbox" checked={Boolean(shown[key])} onChange={() => void flip(key)} />
                <span className="part-name">{name}</span>
              </label>
              <span className="hint">{what}</span>
            </li>
          ))}
        </ul>
      ) : null}
      {error ? <ErrorNotice error={error} /> : null}
    </section>
  );
}
