import { useEffect, useState } from "react";

import { type ApiError, asApiError } from "../api";
import { type DoneCheck, type DoneCheckPage, type Idea, type IdeaLink, MAX_LINKS, readDoneCheck, runDoneCheck } from "../ideas";
import { safeHref } from "../knowledge";
import { ErrorNotice } from "./ErrorNotice";
import { SearchConfirm } from "./SearchConfirm";

// Has it been done? on Deciding (docs/SPEC.md, section 4.2): a web search for what is already
// published on the Idea. The searches and their cost come first; then a few sentences on how
// much is out there and which angle seems missing, and the pages, each of which can be added
// to the Idea's links, where the Judge sees it. It sits in a fold named after it, which says
// when it last searched (`onAnswered`).

function day(iso: string): string {
  return new Date(iso).toLocaleDateString(undefined, { day: "numeric", month: "short" });
}

export function DoneCheckPanel({
  idea,
  onAdd,
  onAnswered,
}: {
  idea: Idea;
  onAdd: (link: IdeaLink) => Promise<void>;
  onAnswered?: (answer: DoneCheck) => void;
}) {
  const [page, setPage] = useState<DoneCheckPage | null>(null);
  const [asking, setAsking] = useState(false);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<ApiError | null>(null);

  useEffect(() => {
    readDoneCheck(idea.id).then(setPage, (caught: unknown) => setError(asApiError(caught)));
  }, [idea.id]);

  const search = async (searches: string[] | null) => {
    if (searches === null) {
      setAsking(false);
      return;
    }
    setBusy("search");
    setError(null);
    try {
      const answer = await runDoneCheck(idea.id, searches);
      setPage((before) => (before ? { ...before, answer } : before));
      setAsking(false);
      onAnswered?.(answer);
    } catch (caught) {
      setError(asApiError(caught));
    } finally {
      setBusy(null);
    }
  };

  const add = async (link: IdeaLink) => {
    setBusy(link.url);
    setError(null);
    try {
      await onAdd(link);
    } catch (caught) {
      setError(asApiError(caught));
    } finally {
      setBusy(null);
    }
  };

  const answer = page?.answer;
  const full = idea.links.length >= MAX_LINKS;
  return (
    <section className="done-check" aria-label="Has it been done?">
      {answer ? (
        <>
          <p className="done-check-summary">{answer.summary}</p>
          <p className="hint">
            Searched for {answer.searches.map((s) => `“${s}”`).join(", ")} on {day(answer.at)}.
          </p>
          {answer.links.length ? (
            <ul className="done-check-links">
              {answer.links.map((link) => {
                const href = safeHref(link.url);
                const added = idea.links.some((l) => l.url === link.url);
                return (
                  <li key={link.url}>
                    {href ? (
                      <a href={href} target="_blank" rel="noopener noreferrer">
                        {link.title || link.url}
                      </a>
                    ) : (
                      link.title || link.url
                    )}
                    {added ? (
                      <span className="hint">On the Idea</span>
                    ) : (
                      <button
                        type="button"
                        className="link-button"
                        disabled={busy !== null || full}
                        title={full ? `An Idea has at most ${MAX_LINKS} links.` : undefined}
                        onClick={() => void add(link)}
                      >
                        {busy === link.url ? "Adding…" : "Add to the Idea"}
                      </button>
                    )}
                  </li>
                );
              })}
            </ul>
          ) : null}
        </>
      ) : (
        <p className="hint">Rudcon searches the web, then a Model writes a few sentences on what it found.</p>
      )}
      {asking && page ? (
        <SearchConfirm
          lead="Rudcon will search the web for what is already published on this Idea."
          searches={answer?.searches ?? page.plan.searches}
          perSearch={page.plan.per_search_usd}
          extra={page.plan.summary_usd}
          busy={busy === "search"}
          skip="Not now"
          onSearch={(searches) => void search(searches)}
        />
      ) : page ? (
        <div className="form-actions">
          <button type="button" className="button button-small button-quiet" disabled={busy !== null} onClick={() => setAsking(true)}>
            {answer ? "Check again" : "Has it been done?"}
          </button>
        </div>
      ) : null}
      {error ? <ErrorNotice error={error} /> : null}
    </section>
  );
}
