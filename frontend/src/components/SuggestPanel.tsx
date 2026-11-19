import { useEffect, useState } from "react";
import { Link } from "react-router";

import { type ApiError, asApiError } from "../api";
import type { Subject } from "../knowledge";
import { safeHref } from "../knowledge";
import {
  acceptSuggestion,
  confirmRunSearch,
  dismissSuggestion,
  discardRun,
  judgeSuggestion,
  readSuggestions,
  readVariants,
  type RestsOn,
  resumeRun,
  sharpenIdea,
  startRun,
  type Suggestion,
  type SuggestionsPage,
} from "../suggest";
import { usePoll } from "../usePoll";
import { ErrorNotice } from "./ErrorNotice";
import { KeepSource } from "./KeepSource";
import { Thumbs } from "./Thumbs";
import { VerdictView } from "./VerdictView";

// Suggest on the Ideas screen (docs/SPEC.md, sections 4.2 and 6.2): pick one or all
// Subjects and the Tools; a Model looks around and proposes Ideas, each with a reason and
// what it rests on. A Suggestion becomes an Idea only when accepted.

export function SuggestPanel({ subjects, onAccepted }: { subjects: Subject[]; onAccepted: () => void }) {
  const [page, setPage] = useState<SuggestionsPage | null>(null);
  const [open, setOpen] = useState(false);
  const [subject, setSubject] = useState<number | "all">("all");
  const [tools, setTools] = useState<Set<string>>(new Set());
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);

  useEffect(() => {
    readSuggestions().then(
      (loaded) => {
        setPage(loaded);
        setTools(new Set(loaded.tools.filter((t) => t.on).map((t) => t.key)));
        if (loaded.suggestions.length || loaded.run?.status === "waiting" || loaded.run?.status === "working") {
          setOpen(true);
        }
      },
      (caught: unknown) => setError(asApiError(caught)),
    );
  }, []);

  // A run still looking that this screen is not waiting for, such as after a reload, is
  // looked at again until it has finished or waits for a confirmation.
  usePoll(page?.run?.status === "working" && !busy, () => {
    readSuggestions().then(setPage, () => undefined);
  });

  const run = async (work: () => Promise<SuggestionsPage>) => {
    setBusy(true);
    setError(null);
    try {
      setPage(await work());
    } catch (caught) {
      setError(asApiError(caught));
      readSuggestions().then(setPage, () => undefined);
    } finally {
      setBusy(false);
    }
  };

  if (!page) {
    return error ? <ErrorNotice error={error} /> : null;
  }
  const toggle = (key: string) => {
    const next = new Set(tools);
    if (next.has(key)) {
      next.delete(key);
    } else {
      next.add(key);
    }
    setTools(next);
  };
  const state = page.run?.status;
  const removeOne = (id: number) => setPage({ ...page, suggestions: page.suggestions.filter((s) => s.id !== id) });

  return (
    <section className="suggest" aria-labelledby="suggest-heading">
      <div className="section-head">
        <h2 id="suggest-heading" className="section-title">
          Suggestions
          {page.suggestions.length ? <span className="count">{page.suggestions.length}</span> : null}
        </h2>
        {open ? null : (
          <button type="button" className="button button-small" onClick={() => setOpen(true)}>
            Suggest
          </button>
        )}
      </div>
      {open ? (
        <div className="suggest-form">
          <label className="inline-select">
            <span>For</span>
            <select value={subject} onChange={(event) => setSubject(event.target.value === "all" ? "all" : Number(event.target.value))}>
              <option value="all">All Subjects</option>
              {subjects.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name}
                </option>
              ))}
            </select>
          </label>
          <fieldset className="chat-tools">
            <legend className="visually-hidden">Tools the run may use</legend>
            {page.tools.map((tool) => (
              <label key={tool.key} className="chip">
                <input type="checkbox" checked={tools.has(tool.key)} onChange={() => toggle(tool.key)} />
                <span>{tool.name}</span>
              </label>
            ))}
          </fieldset>
          <div className="form-actions">
            <button
              type="button"
              className="button"
              disabled={busy || state === "working" || state === "waiting"}
              onClick={() => void run(() => startRun(subject === "all" ? [] : [subject], [...tools]))}
            >
              {(busy && state !== "waiting") || state === "working" ? "Looking for Suggestions…" : "Find Suggestions"}
            </button>
            <span className="hint">Web search, if ticked, waits for you before it searches. Judge gives each a Verdict.</span>
          </div>
        </div>
      ) : null}

      {page.run && page.run.trail.length && (state === "done" || state === "waiting") ? (
        <ul className="chat-trail">
          {page.run.trail.map((step, i) => (
            <li key={i}>{step}</li>
          ))}
        </ul>
      ) : null}
      {page.run && state === "waiting" ? (
        <SearchConfirm
          searches={page.run.search_plan.searches ?? []}
          estimate={page.run.search_plan.estimated_usd ?? 0}
          busy={busy}
          onSearch={(searches) => void run(() => confirmRunSearch(page.run!.id, searches))}
        />
      ) : null}
      {page.run && (state === "failed" || state === "interrupted") ? (
        <div className="notice notice-warn">
          <p>{page.run.error}</p>
          <div className="notice-actions">
            <button type="button" className="button button-small" disabled={busy} onClick={() => void run(() => resumeRun(page.run!.id))}>
              {state === "failed" ? "Try again" : "Resume"}
            </button>
            <button type="button" className="button button-small button-quiet" disabled={busy} onClick={() => void run(() => discardRun(page.run!.id))}>
              Discard
            </button>
          </div>
        </div>
      ) : null}
      {error ? <ErrorNotice error={error} /> : null}

      {page.suggestions.length ? (
        <ul className="suggestions">
          {page.suggestions.map((item) => (
            <SuggestionCard
              key={item.id}
              item={item}
              subjects={subjects}
              onDecided={() => {
                removeOne(item.id);
                onAccepted();
              }}
            />
          ))}
        </ul>
      ) : null}
    </section>
  );
}

function SearchConfirm({
  searches: planned,
  estimate,
  busy,
  onSearch,
}: {
  searches: string[];
  estimate: number;
  busy: boolean;
  onSearch: (searches: string[] | null) => void;
}) {
  const [searches, setSearches] = useState(planned);
  const each = estimate / Math.max(1, planned.length);
  return (
    <div className="chat-search">
      <p>
        The run wants to search the web. It costs about ${(each * searches.filter((s) => s.trim()).length).toFixed(3)}.
        Edit the searches, or skip them.
      </p>
      {searches.map((search, i) => (
        <input
          key={i}
          aria-label={`Search ${i + 1}`}
          value={search}
          onChange={(event) => setSearches(searches.map((s, j) => (j === i ? event.target.value : s)))}
        />
      ))}
      <div className="notice-actions">
        <button type="button" className="button button-small" disabled={busy || !searches.some((s) => s.trim())} onClick={() => onSearch(searches.filter((s) => s.trim()))}>
          {busy ? "Searching…" : "Search"}
        </button>
        <button type="button" className="button button-small button-quiet" disabled={busy} onClick={() => onSearch(null)}>
          Skip searching
        </button>
      </div>
    </div>
  );
}

function RestsOnList({ items }: { items: RestsOn[] }) {
  if (!items.length) {
    return null;
  }
  return (
    <ul className="rests-on">
      {items.map((item, i) => {
        const href = safeHref(item.url);
        let link;
        if (item.kind === "web" && href) {
          link = (
            <>
              <a href={href} target="_blank" rel="noopener noreferrer">
                {item.title || item.url}
              </a>{" "}
              <KeepSource url={item.url} />
            </>
          );
        } else if (item.kind === "document" && item.document_id) {
          link = <Link to={`/knowledge/documents/${item.document_id}`}>{item.title}</Link>;
        } else if (item.idea_id) {
          link = <Link to={`/archive#idea-${item.idea_id}`}>{item.title || "A published Idea"}</Link>;
        } else {
          link = item.title;
        }
        return (
          <li key={i}>
            <span className="quiet">{item.kind === "web" ? "Web" : item.kind === "document" ? "Knowledge base" : "Archive"}:</span>{" "}
            {link}
          </li>
        );
      })}
    </ul>
  );
}

function SuggestionCard({
  item,
  subjects,
  onDecided,
}: {
  item: Suggestion;
  subjects: Subject[];
  onDecided: () => void;
}) {
  const [verdict, setVerdict] = useState(item.verdict);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const act = async (kind: string, work: () => Promise<unknown>, after?: () => void) => {
    setBusy(kind);
    setError(null);
    try {
      await work();
      after?.();
    } catch (caught) {
      setError(asApiError(caught));
    } finally {
      setBusy(null);
    }
  };
  const subject = subjects.find((s) => s.id === item.subject_id);
  return (
    <li className="suggestion">
      <p className="suggestion-title">
        {item.title}
        <Thumbs target="suggestion" targetId={item.id} initial={item.thumb} />
      </p>
      {subject ? <p className="hint">{subject.name}</p> : null}
      {item.note ? <p className="suggestion-note">{item.note}</p> : null}
      {item.reason ? (
        <p className="suggestion-reason">
          <span className="part-name">Why: </span>
          {item.reason}
        </p>
      ) : null}
      <RestsOnList items={item.rests_on} />
      {verdict ? <VerdictView verdict={verdict} onChanged={setVerdict} /> : null}
      <div className="form-actions">
        <button type="button" className="button button-small" disabled={busy !== null} onClick={() => void act("accept", () => acceptSuggestion(item.id), onDecided)}>
          Accept as an Idea
        </button>
        <button type="button" className="button button-small button-quiet" disabled={busy !== null} onClick={() => void act("dismiss", () => dismissSuggestion(item.id), onDecided)}>
          Dismiss
        </button>
        <button
          type="button"
          className="button button-small button-quiet"
          disabled={busy !== null}
          onClick={() => void act("judge", async () => setVerdict(await judgeSuggestion(item.id)))}
        >
          {busy === "judge" ? "Judging…" : verdict ? "Judge again" : "Judge"}
        </button>
      </div>
      {error ? <ErrorNotice error={error} /> : null}
    </li>
  );
}

// Sharpen under a vague Idea: up to three variants; using one rewrites the Idea and keeps
// the original underneath.
export function SharpenPanel({ ideaId, onChanged }: { ideaId: number; onChanged: () => void }) {
  const [variants, setVariants] = useState<Suggestion[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  useEffect(() => {
    readVariants(ideaId).then(setVariants, () => undefined);
  }, [ideaId]);
  const act = async (work: () => Promise<unknown>, after?: () => void) => {
    setBusy(true);
    setError(null);
    try {
      await work();
      after?.();
    } catch (caught) {
      setError(asApiError(caught));
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="sharpen">
      <div className="form-actions">
        <button type="button" className="button button-small button-quiet" disabled={busy} onClick={() => void act(async () => setVariants(await sharpenIdea(ideaId)))}>
          {busy && !variants.length ? "Sharpening…" : variants.length ? "Sharpen again" : "Sharpen"}
        </button>
        <span className="hint">For a vague Idea: up to three sharper variants.</span>
      </div>
      {variants.length ? (
        <ul className="suggestions">
          {variants.map((variant) => (
            <li key={variant.id} className="suggestion">
              <p className="suggestion-title">
                {variant.title}
                <Thumbs target="suggestion" targetId={variant.id} initial={variant.thumb} />
              </p>
              {variant.note ? <p className="suggestion-note">{variant.note}</p> : null}
              {variant.reason ? <p className="hint">{variant.reason}</p> : null}
              <div className="form-actions">
                <button type="button" className="button button-small" disabled={busy} onClick={() => void act(() => acceptSuggestion(variant.id), onChanged)}>
                  Use this
                </button>
                <button
                  type="button"
                  className="button button-small button-quiet"
                  disabled={busy}
                  onClick={() => void act(() => dismissSuggestion(variant.id), () => setVariants(variants.filter((v) => v.id !== variant.id)))}
                >
                  Not this
                </button>
              </div>
            </li>
          ))}
        </ul>
      ) : null}
      {error ? <ErrorNotice error={error} /> : null}
    </div>
  );
}
