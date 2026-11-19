import { useState } from "react";
import { Link } from "react-router";

import { type ApiError, asApiError } from "../api";
import { addWebPage, listSubjects, type Subject } from "../knowledge";
import { ErrorNotice } from "./ErrorNotice";

// Keep: a web source shown in a Suggestion or in the chat goes into a Subject's Knowledge
// base (docs/SPEC.md, section 6.7), read by the same safe fetcher as any web page.

export function KeepSource({ url }: { url: string }) {
  const [subjects, setSubjects] = useState<Subject[] | null>(null);
  const [kept, setKept] = useState<{ id: number; name: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);

  const keep = async (subject: Subject) => {
    setBusy(true);
    setError(null);
    try {
      const added = await addWebPage(subject.id, url, "someone_else");
      setKept({ id: added.document.id, name: subject.name });
    } catch (caught) {
      setError(asApiError(caught));
    } finally {
      setBusy(false);
    }
  };

  if (kept) {
    return (
      <span className="keep-done">
        Kept in <Link to={`/knowledge/documents/${kept.id}`}>{kept.name}</Link>
      </span>
    );
  }
  return (
    <span className="keep">
      {subjects === null ? (
        <button
          type="button"
          className="link-button"
          onClick={() => void listSubjects().then(setSubjects, (caught: unknown) => setError(asApiError(caught)))}
        >
          Keep
        </button>
      ) : (
        <>
          <span className="quiet">Keep in</span>
          {subjects.map((subject) => (
            <button key={subject.id} type="button" className="link-button" disabled={busy} onClick={() => void keep(subject)}>
              {subject.name}
            </button>
          ))}
        </>
      )}
      {error ? <ErrorNotice error={error} /> : null}
    </span>
  );
}
