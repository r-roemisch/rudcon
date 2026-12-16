import { useEffect, useState } from "react";
import { Link } from "react-router";

import { type ApiError, asApiError } from "../api";
import { ConfirmButton } from "../components/ConfirmButton";
import { DecideNow } from "../components/DecideNow";
import { ErrorNotice } from "../components/ErrorNotice";
import { Fold } from "../components/Fold";
import { KeepSource } from "../components/KeepSource";
import { More } from "../components/More";
import { ScreenTitle } from "../components/ScreenTitle";
import { SearchConfirm } from "../components/SearchConfirm";
import { Thumbs } from "../components/Thumbs";
import { listSubjects, safeHref, type Subject } from "../knowledge";
import { IDEAS, INSPIRATION } from "../screens";
import {
  acceptSuggestion,
  confirmRunSearch,
  discardRun,
  dismissSuggestion,
  groupByRun,
  readSuggestions,
  type RestsOn,
  resumeRun,
  setAsideRun,
  startRun,
  type Suggestion,
  type SuggestionGroup,
  type SuggestionsPage,
} from "../suggest";
import { useLoad } from "../useLoad";
import { usePoll } from "../usePoll";

// Inspiration (docs/SPEC.md, sections 4.2, 4.9 and 6.2): Suggestions for new Ideas, one row
// each, grouped by the run that found them. Its one main thing is the newest run's
// Suggestions. A row opens to show the note, what it rests on and the thumbs; Accept adds it
// to Ideas, and Decide on this now takes that Idea on to Deciding. Folded below: the older
// runs, each of which can be cleared unread, and Find Suggestions with its Subject and Tools,
// open by itself when nothing waits or a run is under way.

interface Accepted {
  title: string;
  ideaId: number;
}

function day(iso: string | null): string {
  return iso ? new Date(iso).toLocaleDateString(undefined, { day: "numeric", month: "short" }) : "";
}

export function InspirationPage() {
  const subjects = useLoad(listSubjects, []);
  const subjectList = subjects.state.status === "ready" ? subjects.state.data : [];
  const [page, setPage] = useState<SuggestionsPage | null>(null);
  const [subject, setSubject] = useState<number | "all">("all");
  const [tools, setTools] = useState<Set<string>>(new Set());
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const [accepted, setAccepted] = useState<Accepted[]>([]);

  useEffect(() => {
    readSuggestions().then(
      (loaded) => {
        setPage(loaded);
        setTools(new Set(loaded.tools.filter((t) => t.on).map((t) => t.key)));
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

  const toggle = (key: string) => {
    const next = new Set(tools);
    if (next.has(key)) {
      next.delete(key);
    } else {
      next.add(key);
    }
    setTools(next);
  };
  const state = page?.run?.status;
  const looking = (busy && state !== "waiting") || state === "working";
  const removeOne = (id: number) =>
    page && setPage({ ...page, suggestions: page.suggestions.filter((s) => s.id !== id) });
  const groups = page ? groupByRun(page.suggestions) : [];
  const ticked = page ? page.tools.filter((t) => tools.has(t.key)).map((t) => t.name) : [];
  const chosenSubject = subject === "all" ? "All Subjects" : subjectList.find((s) => s.id === subject)?.name;

  const [newest, ...older] = groups;
  const olderCount = older.reduce((sum, group) => sum + group.suggestions.length, 0);
  const lastAccepted = accepted.at(-1);
  const earlier = accepted.slice(0, -1);
  const runNeedsYou = state === "waiting" || state === "failed" || state === "interrupted";
  const group = (item: SuggestionGroup, clearable: boolean) => (
    <section key={item.runId ?? "none"} className="suggestion-group" aria-label={`Found ${day(item.at)}`}>
      <div className="suggestion-group-head">
        <h2 className="suggestion-group-title">
          {day(item.at) || "Earlier"}
          <span className="count">{item.suggestions.length}</span>
        </h2>
        {clearable && item.runId !== null ? (
          <ConfirmButton
            label="Clear these"
            question={`Clear these ${item.suggestions.length} without deciding on them?`}
            confirm="Clear them"
            disabled={busy}
            onConfirm={() => void run(() => setAsideRun(item.runId!))}
          />
        ) : null}
      </div>
      <ul className="suggestion-rows">
        {item.suggestions.map((suggestion) => (
          <SuggestionRow
            key={suggestion.id}
            item={suggestion}
            subjects={subjectList}
            onAccepted={(ideaId) => {
              removeOne(suggestion.id);
              setAccepted([...accepted, { title: suggestion.title, ideaId }]);
            }}
            onDismissed={() => removeOne(suggestion.id)}
          />
        ))}
      </ul>
    </section>
  );

  return (
    <article className="page page-wide">
      <ScreenTitle screen={INSPIRATION} />
      <p className="purpose">{INSPIRATION.purpose}</p>

      {looking ? (
        <p className="inspiration-looking" role="status">
          Looking for Suggestions… They appear here in about half a minute.
        </p>
      ) : null}
      {page?.run && state === "waiting" ? (
        <SearchConfirm
          lead="The run wants to search the web."
          searches={page.run.search_plan.searches ?? []}
          perSearch={(page.run.search_plan.estimated_usd ?? 0) / Math.max(1, page.run.search_plan.searches?.length ?? 1)}
          busy={busy}
          onSearch={(searches) => void run(() => confirmRunSearch(page.run!.id, searches))}
        />
      ) : null}
      {page?.run && (state === "failed" || state === "interrupted") ? (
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
      {lastAccepted ? (
        <DecideNow key={lastAccepted.ideaId} ideaId={lastAccepted.ideaId}>
          <p>
            Added to Ideas: “{lastAccepted.title}”.
            {earlier.length ? ` Before it: ${earlier.map((a) => `“${a.title}”`).join(", ")}.` : ""}{" "}
            <Link to={IDEAS.path}>Go to Ideas</Link>
          </p>
        </DecideNow>
      ) : null}

      {page && !groups.length && state !== "working" ? (
        <div className="empty inspiration-empty">
          <p>No Suggestions waiting.</p>
          <More>
            Find Suggestions, below: a Model looks at what you published, how it did, your Ideas and your Knowledge
            base, and proposes new Ideas.
          </More>
        </div>
      ) : null}

      {newest ? group(newest, false) : null}

      {page ? (
        <div className="inspiration-folds">
          {older.length ? (
            <Fold
              title="Older Suggestions"
              line={
                older.length === 1
                  ? `${olderCount} found on ${day(older[0]?.at ?? null) || "an earlier day"}`
                  : `${olderCount} from ${older.length} earlier runs`
              }
              className="inspiration-older"
            >
              {older.map((item) => group(item, true))}
            </Fold>
          ) : null}
          <Fold
            title="Find Suggestions"
            line={`${chosenSubject}; ${ticked.length ? ticked.join(", ") : "no Tools"}`}
            open={!groups.length || looking || runNeedsYou}
            className="inspiration-find"
          >
            <div className="form-actions">
              <button
                type="button"
                className="button"
                disabled={busy || state === "working" || state === "waiting"}
                onClick={() => void run(() => startRun(subject === "all" ? [] : [subject], [...tools]))}
              >
                {looking ? "Looking for Suggestions…" : "Find Suggestions"}
              </button>
            </div>
            <details className="inspiration-settings">
              <summary>Subject and Tools</summary>
              <div className="suggest-form">
                <label className="inline-select">
                  <span>For</span>
                  <select
                    value={subject}
                    onChange={(event) => setSubject(event.target.value === "all" ? "all" : Number(event.target.value))}
                  >
                    <option value="all">All Subjects</option>
                    {subjectList.map((s) => (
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
                <p className="hint">
                  Web search, if ticked, shows its searches and their cost and waits for you. The ticks you start
                  with are set in <Link to="/settings#tools">Settings</Link>.
                </p>
              </div>
            </details>
            {page.run && page.run.trail.length && (state === "done" || state === "waiting") ? (
              <details className="inspiration-settings">
                <summary>How the last run searched</summary>
                <ul className="chat-trail">
                  {page.run.trail.map((step, i) => (
                    <li key={i}>{step}</li>
                  ))}
                </ul>
              </details>
            ) : null}
          </Fold>
        </div>
      ) : null}
    </article>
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

function SuggestionRow({
  item,
  subjects,
  onAccepted,
  onDismissed,
}: {
  item: Suggestion;
  subjects: Subject[];
  onAccepted: (ideaId: number) => void;
  onDismissed: () => void;
}) {
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const act = async (work: () => Promise<void>) => {
    setBusy(true);
    setError(null);
    try {
      await work();
    } catch (caught) {
      setError(asApiError(caught));
      setBusy(false);
    }
  };
  const subject = subjects.find((s) => s.id === item.subject_id);
  return (
    <li className={`suggestion-row${open ? " suggestion-row-open" : ""}`}>
      <button type="button" className="suggestion-row-head" aria-expanded={open} onClick={() => setOpen(!open)}>
        <span className="suggestion-row-title">{item.title}</span>
        {item.reason ? <span className="suggestion-row-reason">{item.reason}</span> : null}
      </button>
      <span className="suggestion-row-subject">{subject?.name ?? ""}</span>
      <span className="suggestion-row-actions">
        <button
          type="button"
          className="button button-small button-quiet"
          disabled={busy}
          onClick={() => void act(async () => onAccepted((await acceptSuggestion(item.id)).idea_id))}
        >
          Accept
        </button>
        <button
          type="button"
          className="link-button"
          disabled={busy}
          onClick={() => void act(async () => {
            await dismissSuggestion(item.id);
            onDismissed();
          })}
        >
          Dismiss
        </button>
      </span>
      {open ? (
        <div className="suggestion-row-more">
          {item.note ? <p className="suggestion-note">{item.note}</p> : null}
          <RestsOnList items={item.rests_on} />
          <p className="hint suggestion-row-thumbs">
            Was this a good Suggestion? <Thumbs target="suggestion" targetId={item.id} initial={item.thumb} />
          </p>
        </div>
      ) : null}
      {error ? <ErrorNotice error={error} /> : null}
    </li>
  );
}
