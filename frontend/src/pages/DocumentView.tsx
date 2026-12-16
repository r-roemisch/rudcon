import { type FormEvent, useState } from "react";
import { Link, useParams } from "react-router";

import { type ApiError, asApiError } from "../api";
import { ErrorNotice } from "../components/ErrorNotice";
import {
  addedOn,
  changeDocument,
  type DocumentFull,
  instructionLikeLine,
  kindLabel,
  originLabel,
  safeHref,
} from "../knowledge";
import { getDocument } from "../knowledge";
import { useLoad } from "../useLoad";
import { Loading } from "../components/Loading";

// One Knowledge base document, as Rudcon read it. Showing the text lets the Author check
// what was actually taken from a page or a file.

const SHOWN_CHARS = 300_000;

export function DocumentView() {
  const { documentId } = useParams();
  const id = Number(documentId);
  const loaded = useLoad(() => getDocument(id), [id]);

  if (loaded.state.status === "failed") {
    return (
      <article className="page page-read">
        <title>Document – Rudcon</title>
        <p className="back">
          <Link to="/knowledge">Back to the Knowledge base</Link>
        </p>
        <ErrorNotice error={loaded.state.error} onRetry={loaded.reload} />
      </article>
    );
  }
  if (loaded.state.status === "loading") {
    return <Loading />;
  }
  return <Document document={loaded.state.data} onRenamed={loaded.reload} />;
}

function Document({ document, onRenamed }: { document: DocumentFull; onRenamed: () => void }) {
  const shown = document.text.slice(0, SHOWN_CHARS);
  const more = document.text.length - shown.length;
  const href = safeHref(document.url);

  return (
    <article className="page page-read document-view">
      <title>{`${document.title} – Rudcon`}</title>
      <p className="back">
        <Link to={`/knowledge/${document.subject_id}`}>Back to {document.subject_name}</Link>
      </p>
      <Title document={document} onRenamed={onRenamed} />
      <dl className="facts">
        <div>
          <dt>Whose</dt>
          <dd>{originLabel(document.origin)}</dd>
        </div>
        <div>
          <dt>Kind</dt>
          <dd>{kindLabel(document)}</dd>
        </div>
        <div>
          <dt>Added</dt>
          <dd>{addedOn(document.created_at)}</dd>
        </div>
        <div>
          <dt>Found by</dt>
          <dd>{document.searchable_by_meaning ? "Words and meaning" : "Words only"}</dd>
        </div>
        {document.url ? (
          <div className="fact-wide">
            <dt>Source</dt>
            <dd>
              {href ? (
                <a href={href} target="_blank" rel="noopener noreferrer">
                  {document.url}
                </a>
              ) : (
                document.url
              )}
            </dd>
          </div>
        ) : document.filename ? (
          <div className="fact-wide">
            <dt>File</dt>
            <dd>{document.filename}</dd>
          </div>
        ) : null}
        {document.instruction_like.places > 0 ? (
          <div className="fact-wide">
            <dt>Reads like instructions</dt>
            <dd>{instructionLikeLine(document.instruction_like)}</dd>
          </div>
        ) : null}
      </dl>
      <div className="document-text">{shown}</div>
      {more > 0 ? (
        <p className="note">
          Only the first {SHOWN_CHARS.toLocaleString()} characters are shown here. All{" "}
          {document.text.length.toLocaleString()} can be searched.
        </p>
      ) : null}
    </article>
  );
}

function Title({ document, onRenamed }: { document: DocumentFull; onRenamed: () => void }) {
  const [editing, setEditing] = useState(false);
  const [title, setTitle] = useState(document.title);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);

  const save = async (event: FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await changeDocument(document.id, { title });
      setEditing(false);
      onRenamed();
    } catch (caught) {
      setError(asApiError(caught));
    } finally {
      setBusy(false);
    }
  };

  if (!editing) {
    return (
      <div className="document-head">
        <h1 className="document-title">{document.title}</h1>
        <button type="button" className="button button-small button-quiet" onClick={() => setEditing(true)}>
          Rename
        </button>
      </div>
    );
  }
  return (
    <form className="rename-form" onSubmit={(event) => void save(event)}>
      <label htmlFor="document-title" className="visually-hidden">
        Title
      </label>
      <input
        id="document-title"
        value={title}
        maxLength={300}
        onChange={(event) => setTitle(event.target.value)}
        required
      />
      <button type="submit" className="button" disabled={busy || !title.trim()}>
        Save
      </button>
      <button
        type="button"
        className="button button-quiet"
        onClick={() => {
          setTitle(document.title);
          setEditing(false);
        }}
      >
        Cancel
      </button>
      {error ? <ErrorNotice error={error} /> : null}
    </form>
  );
}
