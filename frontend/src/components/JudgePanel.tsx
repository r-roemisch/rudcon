import { useEffect, useRef, useState } from "react";
import { Link } from "react-router";

import { type ApiError, asApiError } from "../api";
import {
  coreTextVerdicts,
  type CriteriaPage,
  ideaVerdicts,
  judgeCoreText,
  judgeIdea,
  JUDGE_LIMITS,
  readCriteria,
  type Verdict,
} from "../judge";
import { ErrorNotice } from "./ErrorNotice";
import { More } from "./More";
import { VerdictView } from "./VerdictView";

// The Judge on an Idea or a finished Core text (docs/SPEC.md, section 6.3): the Criteria to
// tick (what was ticked last time comes ticked), the button, and the latest Verdict. On a
// Core text it runs by itself right after Finish. `compact`, on Deciding, shows one line per
// Criterion; its five levels, a Second opinion and the Author's own level open on a click.

export function JudgePanel({
  ideaId,
  which,
  hasSources = true,
  judgeNow = false,
  compact = false,
  foldCriteria = false,
  onJudged,
}: {
  ideaId: number;
  which: "idea" | "text";
  hasSources?: boolean;
  judgeNow?: boolean;
  compact?: boolean;
  // In the Core text's Judge tab: the Verdict first, the Criteria to tick folded under it.
  foldCriteria?: boolean;
  onJudged?: () => void;
}) {
  const [criteria, setCriteria] = useState<CriteriaPage | null>(null);
  const [ticked, setTicked] = useState<Set<string>>(new Set());
  const [verdict, setVerdict] = useState<Verdict | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const started = useRef(false);

  const run = async (keys: string[]) => {
    setBusy(true);
    setError(null);
    try {
      setVerdict(await (which === "idea" ? judgeIdea(ideaId, keys) : judgeCoreText(ideaId, keys)));
      onJudged?.();
    } catch (caught) {
      setError(asApiError(caught));
    } finally {
      setBusy(false);
    }
  };

  useEffect(() => {
    let current = true;
    Promise.all([readCriteria(), which === "idea" ? ideaVerdicts(ideaId) : coreTextVerdicts(ideaId)]).then(
      ([page, verdicts]) => {
        if (!current) {
          return;
        }
        setCriteria(page);
        setTicked(new Set(page.ticked[which]));
        setVerdict(verdicts[0] ?? null);
        if (judgeNow && !started.current) {
          started.current = true;
          void run(page.ticked[which]);
        }
      },
      (caught: unknown) => current && setError(asApiError(caught)),
    );
    return () => {
      current = false;
    };
    // `run` is the same work on every render; the Judge loads once per Idea.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ideaId, which, judgeNow]);

  if (!criteria) {
    return error ? <ErrorNotice error={error} /> : null;
  }
  const list = criteria[which];
  const toggle = (key: string) => {
    const next = new Set(ticked);
    if (next.has(key)) {
      next.delete(key);
    } else {
      next.add(key);
    }
    setTicked(next);
  };
  const keys = list.filter((c) => ticked.has(c.key)).map((c) => c.key);
  const usable = list.filter((c) => ticked.has(c.key) && (hasSources || !c.needs_sources));

  const choose = (
    <fieldset className="judge-criteria">
      <legend className="visually-hidden">Criteria to judge on</legend>
      {list.map((criterion) => {
        const greyed = criterion.needs_sources && !hasSources;
        return (
          <label key={criterion.key} title={criterion.question} data-greyed={greyed ? "" : undefined}>
            <input type="checkbox" checked={ticked.has(criterion.key)} onChange={() => toggle(criterion.key)} />
            {criterion.name}
            {greyed ? <span className="hint"> (needs web sources on the Idea)</span> : null}
          </label>
        );
      })}
    </fieldset>
  );
  const actions = (
    <div className="form-actions">
      <button type="button" className="button button-small" disabled={busy || usable.length === 0} onClick={() => void run(keys)}>
        {busy ? "Judging…" : verdict ? "Judge again" : "Judge"}
      </button>
      <Link className="hint judge-settings" to="/settings#criteria">
        Criteria and your own
      </Link>
    </div>
  );
  if (foldCriteria) {
    return (
      <section className="judge-panel judge-panel-compact judge-panel-folded" aria-label="The Judge">
        <h3 className="judge-title visually-hidden">The Judge</h3>
        {busy ? (
          <p className="judge-busy" role="status">
            The Judge is reading the text…
          </p>
        ) : null}
        {verdict ? (
          <VerdictView verdict={verdict} onChanged={setVerdict} compact />
        ) : busy ? null : (
          <p className="hint">No Verdict yet.</p>
        )}
        {error ? <ErrorNotice error={error} /> : null}
        <details className="judge-fold" open={!verdict && !busy ? true : undefined}>
          <summary>
            {verdict ? "Judge again" : "Judge"}
            <span className="judge-fold-count">
              {keys.length === 1 ? "1 Criterion ticked" : `${keys.length} Criteria ticked`}
            </span>
          </summary>
          {choose}
          {actions}
        </details>
        <div className="hint judge-limits">
          A Verdict advises and never blocks anything.
          <More>{JUDGE_LIMITS}</More>
        </div>
      </section>
    );
  }

  return (
    <section className={`judge-panel${compact ? " judge-panel-compact" : ""}`} aria-label="The Judge">
      <h3 className="judge-title">The Judge</h3>
      {choose}
      {actions}
      {error ? <ErrorNotice error={error} /> : null}
      {verdict ? <VerdictView verdict={verdict} onChanged={setVerdict} compact={compact} /> : null}
      {compact ? (
        <div className="hint judge-limits">
          A Verdict advises and never blocks anything.
          <More>{JUDGE_LIMITS}</More>
        </div>
      ) : (
        <p className="hint judge-limits">{JUDGE_LIMITS}</p>
      )}
    </section>
  );
}
