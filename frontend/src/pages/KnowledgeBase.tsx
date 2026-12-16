import { type FormEvent, useState } from "react";
import { Link, Navigate, NavLink, useParams } from "react-router";

import { ApiError, asApiError } from "../api";
import { ErrorNotice } from "../components/ErrorNotice";
import { ReloadFailed } from "../components/ReloadFailed";
import { ScreenTitle } from "../components/ScreenTitle";
import { Snippet } from "../components/Snippet";
import { WhoseText } from "../components/WhoseText";
import {
  type Added,
  addFile,
  addNote,
  addWebPage,
  addedOn,
  changeDocument,
  type DocumentSummary,
  type Hit,
  kindLabel,
  type KnowledgeStatus,
  knowledgeStatus,
  listDocuments,
  listSubjects,
  makeDocumentSearchable,
  makeSubjectSearchable,
  type Origin,
  removeDocument,
  type SearchAnswer,
  searchKnowledge,
  sourceLabel,
  type Subject,
  type Whose,
} from "../knowledge";
import { KNOWLEDGE } from "../screens";
import { useLoad } from "../useLoad";
import { Loading } from "../components/Loading";

// The Knowledge base: one per Subject. Search it, add to it, and look after what is in it.

export function KnowledgeBasePage() {
  const { subjectId } = useParams();
  const subjects = useLoad(listSubjects, []);
  const status = useLoad(knowledgeStatus, []);

  let body;
  if (subjects.state.status === "failed") {
    body = <ErrorNotice error={subjects.state.error} onRetry={subjects.reload} />;
  } else if (subjects.state.status === "loading") {
    body = <Loading />;
  } else {
    const list = subjects.state.data;
    const current = list.find((subject) => String(subject.id) === subjectId);
    if (list.length === 0) {
      body = (
        <p className="empty">
          There is no Subject yet, so there is no Knowledge base. <Link to="/settings">Add a Subject in Settings</Link>.
        </p>
      );
    } else if (!current) {
      return <Navigate to={`/knowledge/${list[0]!.id}`} replace />;
    } else {
      body = (
        <>
          <nav className="subject-tabs" aria-label="Subjects">
            {list.map((subject) => (
              <NavLink key={subject.id} to={`/knowledge/${subject.id}`} className="subject-tab">
                {subject.name}
                <span
                  className="tab-count"
                  aria-label={subject.documents === 1 ? "1 document" : `${subject.documents} documents`}
                >
                  {subject.documents}
                </span>
              </NavLink>
            ))}
          </nav>
          <SubjectKnowledge
            key={current.id}
            subject={current}
            status={status.state.status === "ready" ? status.state.data : undefined}
            onCountChanged={subjects.reload}
          />
        </>
      );
    }
  }

  return (
    <article className="page page-wide">
      <ScreenTitle screen={KNOWLEDGE} />
      <p className="purpose">{KNOWLEDGE.purpose}</p>
      {body}
    </article>
  );
}

function SubjectKnowledge({
  subject,
  status,
  onCountChanged,
}: {
  subject: Subject;
  status?: KnowledgeStatus;
  onCountChanged: () => void;
}) {
  const documents = useLoad(() => listDocuments(subject.id), [subject.id]);
  const [adding, setAdding] = useState<boolean | null>(null);
  const refresh = () => {
    documents.reload();
    onCountChanged();
  };
  const list = documents.state.status === "ready" ? documents.state.data : [];
  const empty = documents.state.status === "ready" && list.length === 0;
  const addOpen = adding ?? empty;
  const meaningAvailable = status?.meaning_search ?? false;

  return (
    <>
      {subject.description ? <p className="subject-description">{subject.description}</p> : null}
      {status && !status.meaning_search ? (
        <p className="quiet-note">Search works by words only. {status.words_only_because}</p>
      ) : null}

      {list.length > 0 ? <SearchPanel subject={subject} meaningAvailable={meaningAvailable} /> : null}

      <section className="section" aria-labelledby="documents-heading">
        <div className="section-head">
          <h2 id="documents-heading" className="section-title">
            Documents
          </h2>
          <button
            type="button"
            className="button button-quiet"
            aria-expanded={addOpen}
            aria-controls="add-panel"
            onClick={() => setAdding(!addOpen)}
          >
            {addOpen ? "Close" : "Add a document"}
          </button>
        </div>
        {addOpen ? <AddPanel subject={subject} onAdded={refresh} /> : null}
        {documents.state.status === "failed" ? (
          <ErrorNotice error={documents.state.error} onRetry={documents.reload} />
        ) : null}
        {documents.state.status === "ready" ? (
          <ReloadFailed error={documents.state.reloadError} onRetry={documents.reload} />
        ) : null}
        {documents.state.status === "ready" ? (
          <DocumentTable
            subject={subject}
            documents={list}
            meaningAvailable={meaningAvailable}
            onChanged={refresh}
          />
        ) : null}
      </section>
    </>
  );
}

// ── Search ────────────────────────────────────────────────────────────────────────────

function SearchPanel({ subject, meaningAvailable }: { subject: Subject; meaningAvailable: boolean }) {
  const [query, setQuery] = useState("");
  const [whose, setWhose] = useState<Whose>("all");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const [answer, setAnswer] = useState<{ query: string; result: SearchAnswer } | null>(null);

  const run = async () => {
    const asked = query.trim();
    if (!asked) {
      return;
    }
    setBusy(true);
    setError(null);
    try {
      setAnswer({ query: asked, result: await searchKnowledge(subject.id, asked, whose) });
    } catch (caught) {
      setError(asApiError(caught));
    } finally {
      setBusy(false);
    }
  };

  const submit = (event: FormEvent) => {
    event.preventDefault();
    void run();
  };

  return (
    <section className="section" aria-labelledby="search-heading">
      <h2 id="search-heading" className="section-title">
        Search
      </h2>
      <p className="section-lead">
        Finds what the Models will find: this Knowledge base, and everything you have published, in the Archive.
      </p>
      <form role="search" className="search-form" onSubmit={submit}>
        <label htmlFor="kb-query" className="visually-hidden">
          Search {subject.name}
        </label>
        <input
          id="kb-query"
          type="search"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          placeholder={`Search ${subject.name}`}
        />
        <label htmlFor="kb-whose" className="visually-hidden">
          Whose texts to search
        </label>
        <select id="kb-whose" value={whose} onChange={(event) => setWhose(event.target.value as Whose)}>
          <option value="all">All texts</option>
          <option value="mine">Mine</option>
          <option value="someone_else">Someone else's</option>
        </select>
        <button type="submit" className="button" disabled={busy || !query.trim()}>
          {busy ? "Searching…" : "Search"}
        </button>
      </form>
      {error ? <ErrorNotice error={error} onRetry={() => void run()} /> : null}
      {answer ? (
        <SearchResults
          query={answer.query}
          answer={answer.result}
          meaningAvailable={meaningAvailable}
          onClear={() => setAnswer(null)}
        />
      ) : null}
    </section>
  );
}

function foundBy(hit: Hit): string {
  if (hit.found_by.length === 2) {
    return "Found by words and meaning";
  }
  return hit.found_by[0] === "meaning" ? "Found by meaning" : "Found by words";
}

function SearchResults({
  query,
  answer,
  meaningAvailable,
  onClear,
}: {
  query: string;
  answer: SearchAnswer;
  meaningAvailable: boolean;
  onClear: () => void;
}) {
  const count = answer.hits.length;
  return (
    <div className="results" aria-live="polite">
      <div className="results-head">
        <p className="results-count">
          {count === 0 ? `Nothing found for “${query}”.` : count === 1 ? "1 passage found." : `${count} passages found.`}
          {meaningAvailable && answer.words_only_because ? (
            <span className="quiet"> Searched by words only. {answer.words_only_because}</span>
          ) : null}
        </p>
        <button type="button" className="button button-small button-quiet" onClick={onClear}>
          Clear results
        </button>
      </div>
      <ol className="hits">
        {answer.hits.map((hit) => (
          <li key={hit.passage_id}>
            <div className="hit-head">
              {hit.kind === "document" ? (
                <>
                  <Link to={`/knowledge/documents/${hit.document_id}`} className="hit-title">
                    {hit.title}
                  </Link>
                  <span className="hit-where">
                    {[hit.page ? `Page ${hit.page}` : "", hit.heading].filter(Boolean).join(", ")}
                  </span>
                </>
              ) : (
                <>
                  <Link to={`/archive#idea-${hit.idea_id}`} className="hit-title">
                    {hit.title}
                  </Link>
                  <span className="hit-where hit-archive">From your Archive: {hit.where}</span>
                </>
              )}
            </div>
            <p className="snippet">
              <Snippet text={hit.snippet} />
            </p>
            <p className="found-by">{foundBy(hit)}</p>
          </li>
        ))}
      </ol>
    </div>
  );
}

// ── Adding ────────────────────────────────────────────────────────────────────────────

type Mode = "web_page" | "file" | "note";

const MODES: { value: Mode; label: string; submit: string; busy: string }[] = [
  { value: "web_page", label: "Web page", submit: "Add web page", busy: "Reading the page…" },
  { value: "file", label: "File", submit: "Add file", busy: "Reading the file…" },
  { value: "note", label: "Note", submit: "Add note", busy: "Adding the note…" },
];

function AddPanel({ subject, onAdded }: { subject: Subject; onAdded: () => void }) {
  const [mode, setMode] = useState<Mode>("web_page");
  const [url, setUrl] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [fileInput, setFileInput] = useState(0);
  const [title, setTitle] = useState("");
  const [text, setText] = useState("");
  const [origin, setOrigin] = useState<Origin>("someone_else");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const [added, setAdded] = useState<Added | null>(null);
  const current = MODES.find((option) => option.value === mode)!;

  const choose = (next: Mode) => {
    setMode(next);
    setOrigin(next === "note" ? "mine" : "someone_else");
    setError(null);
  };

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setError(null);
    setAdded(null);
    try {
      let result: Added;
      if (mode === "web_page") {
        result = await addWebPage(subject.id, url, origin);
      } else if (mode === "file") {
        if (!file) {
          throw new ApiError("no_file", "Choose a file first.", false);
        }
        result = await addFile(subject.id, file, origin);
      } else {
        result = await addNote(subject.id, title, text, origin);
      }
      setAdded(result);
      setUrl("");
      setFile(null);
      setFileInput((n) => n + 1);
      setTitle("");
      setText("");
      onAdded();
    } catch (caught) {
      setError(asApiError(caught));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="add-panel" id="add-panel">
      <fieldset className="segmented">
        <legend className="visually-hidden">What to add to {subject.name}</legend>
        {MODES.map((option) => (
          <label key={option.value}>
            <input
              type="radio"
              name="add-mode"
              checked={mode === option.value}
              onChange={() => choose(option.value)}
            />
            <span>{option.label}</span>
          </label>
        ))}
      </fieldset>

      <form className="stack" onSubmit={(event) => void submit(event)}>
        {mode === "web_page" ? (
          <div className="field">
            <label htmlFor="add-url">Web address</label>
            <input
              id="add-url"
              inputMode="url"
              autoComplete="off"
              spellCheck={false}
              placeholder="https://"
              value={url}
              onChange={(event) => setUrl(event.target.value)}
              required
            />
            <p className="hint">A web page, or a PDF on the web. Rudcon reads its text once and keeps it.</p>
          </div>
        ) : null}
        {mode === "file" ? (
          <div className="field">
            <label htmlFor="add-file">File</label>
            <input
              key={fileInput}
              id="add-file"
              type="file"
              accept=".pdf,.md,.markdown,.txt"
              onChange={(event) => setFile(event.target.files?.[0] ?? null)}
              required
            />
            <p className="hint">PDF, Markdown or text, up to 25 MB. Scanned PDFs have no text to read.</p>
          </div>
        ) : null}
        {mode === "note" ? (
          <>
            <div className="field">
              <label htmlFor="add-title">Title</label>
              <input
                id="add-title"
                value={title}
                maxLength={300}
                onChange={(event) => setTitle(event.target.value)}
                placeholder="Optional: the first line is used otherwise"
              />
            </div>
            <div className="field">
              <label htmlFor="add-text">Note</label>
              <textarea
                id="add-text"
                rows={8}
                value={text}
                onChange={(event) => setText(event.target.value)}
                required
              />
            </div>
          </>
        ) : null}
        <WhoseText name="add-origin" value={origin} onChange={setOrigin} />
        <div className="form-actions">
          <button type="submit" className="button" disabled={busy}>
            {busy ? current.busy : current.submit}
          </button>
        </div>
      </form>

      {error ? <ErrorNotice error={error} /> : null}
      {added ? (
        <p className="notice notice-done" role="status">
          Added “{added.document.title}”.{" "}
          {added.meaning.ready
            ? "It can be found by its words and by its meaning."
            : `It can be found by its words. Search by meaning is not ready: ${added.meaning.reason}`}
        </p>
      ) : null}
    </div>
  );
}

// ── The documents ─────────────────────────────────────────────────────────────────────

function DocumentTable({
  subject,
  documents,
  meaningAvailable,
  onChanged,
}: {
  subject: Subject;
  documents: DocumentSummary[];
  meaningAvailable: boolean;
  onChanged: () => void;
}) {
  if (documents.length === 0) {
    return (
      <p className="empty">
        Nothing in the {subject.name} Knowledge base yet. Add a web page, a file or a note.
      </p>
    );
  }
  const missing = documents.filter((document) => !document.searchable_by_meaning).length;
  return (
    <>
      {missing > 0 && meaningAvailable ? (
        <MakeAllSearchable subject={subject} missing={missing} onDone={onChanged} />
      ) : null}
      <table className="documents">
        <caption className="visually-hidden">Documents in {subject.name}</caption>
        <thead>
          <tr>
            <th scope="col">Document</th>
            <th scope="col">Whose</th>
            <th scope="col">Kind</th>
            <th scope="col">Added</th>
            <th scope="col">Found by</th>
            <th scope="col">
              <span className="visually-hidden">Remove</span>
            </th>
          </tr>
        </thead>
        <tbody>
          {documents.map((document) => (
            <DocumentRow
              key={document.id}
              document={document}
              meaningAvailable={meaningAvailable}
              onChanged={onChanged}
            />
          ))}
        </tbody>
      </table>
    </>
  );
}

function MakeAllSearchable({
  subject,
  missing,
  onDone,
}: {
  subject: Subject;
  missing: number;
  onDone: () => void;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const run = async () => {
    setBusy(true);
    setError(null);
    try {
      const meaning = await makeSubjectSearchable(subject.id);
      if (!meaning.ready) {
        setError(new ApiError("meaning_failed", meaning.reason, true));
      }
      onDone();
    } catch (caught) {
      setError(asApiError(caught));
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="quiet-note action-note">
      <span>
        {missing === 1 ? "1 document" : `${missing} documents`} can only be found by words.
      </span>
      <button type="button" className="button button-small" onClick={() => void run()} disabled={busy}>
        {busy ? "Working…" : "Make searchable by meaning"}
      </button>
      {error ? <ErrorNotice error={error} onRetry={() => void run()} /> : null}
    </div>
  );
}

function DocumentRow({
  document,
  meaningAvailable,
  onChanged,
}: {
  document: DocumentSummary;
  meaningAvailable: boolean;
  onChanged: () => void;
}) {
  const [confirming, setConfirming] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);

  const act = async (work: () => Promise<unknown>) => {
    setBusy(true);
    setError(null);
    try {
      await work();
      onChanged();
    } catch (caught) {
      setError(asApiError(caught));
    } finally {
      setBusy(false);
    }
  };

  const retryMeaning = () =>
    act(async () => {
      const meaning = await makeDocumentSearchable(document.id);
      if (!meaning.ready) {
        throw new ApiError("meaning_failed", meaning.reason, true);
      }
    });

  return (
    <tr>
      <td data-label="Document">
        <Link to={`/knowledge/documents/${document.id}`} className="document-link">
          {document.title}
        </Link>
        <span className="source">{sourceLabel(document)}</span>
        {error ? (
          <p className="row-error" role="alert">
            {error.message}
          </p>
        ) : null}
      </td>
      <td data-label="Whose">
        <select
          aria-label={`Whose text is “${document.title}”?`}
          value={document.origin}
          disabled={busy}
          onChange={(event) =>
            void act(() => changeDocument(document.id, { origin: event.target.value as Origin }))
          }
        >
          <option value="someone_else">Someone else's</option>
          <option value="mine">Mine</option>
        </select>
      </td>
      <td data-label="Kind">{kindLabel(document)}</td>
      <td data-label="Added">{addedOn(document.created_at)}</td>
      <td data-label="Found by">
        {document.searchable_by_meaning ? (
          "Words and meaning"
        ) : (
          <span className="words-only">
            Words only
            {meaningAvailable ? (
              <button type="button" className="link-button" onClick={() => void retryMeaning()} disabled={busy}>
                Retry
              </button>
            ) : null}
            {meaningAvailable && document.meaning_error ? (
              <span className="row-reason">{document.meaning_error}</span>
            ) : null}
          </span>
        )}
      </td>
      <td className="row-actions">
        {confirming ? (
          <>
            <button
              type="button"
              className="button button-small button-danger"
              onClick={() => void act(() => removeDocument(document.id))}
              disabled={busy}
            >
              Remove
            </button>
            <button type="button" className="button button-small button-quiet" onClick={() => setConfirming(false)}>
              Keep
            </button>
          </>
        ) : (
          <button
            type="button"
            className="button button-small button-quiet"
            aria-label={`Remove “${document.title}”`}
            onClick={() => setConfirming(true)}
          >
            Remove
          </button>
        )}
      </td>
    </tr>
  );
}
