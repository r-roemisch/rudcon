import { useState } from "react";

import { type ApiError, asApiError } from "../api";
import { askSecondOpinion, correctVerdict, type CriterionResult, MODEL_NAMES, type Verdict } from "../judge";
import { ErrorNotice } from "./ErrorNotice";

// A Verdict: per Criterion, its level on the written ladder (or a percentage), whether the
// Judge was sure, a Second opinion on request, and the Author's own level.

function when(iso: string): string {
  return new Date(iso).toLocaleString(undefined, { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
}

export function VerdictView({ verdict, onChanged }: { verdict: Verdict; onChanged: (verdict: Verdict) => void }) {
  const shown = verdict.shown;
  const evidence = [
    shown.past_core_texts?.length ? `${shown.past_core_texts.length} of your past Core texts` : "",
    shown.best_pieces?.length ? `your ${shown.best_pieces.length} best Pieces` : "",
    shown.web_sources?.length ? `${shown.web_sources.length} web sources` : "",
  ].filter(Boolean);
  return (
    <div className="verdict">
      <p className="verdict-meta">
        {MODEL_NAMES[verdict.model] ?? verdict.model}, {when(verdict.created_at)}
        {evidence.length ? `. Shown ${evidence.join(", ")}.` : "."}
      </p>
      <ul className="verdict-results">
        {verdict.results.map((result) => (
          <ResultRow key={result.key} verdictId={verdict.id} result={result} onChanged={onChanged} />
        ))}
      </ul>
    </div>
  );
}

function Ladder({ result }: { result: CriterionResult }) {
  // Five steps; each is filled as much as the Judge put on it.
  return (
    <span className="ladder" aria-hidden="true">
      {[1, 2, 3, 4, 5].map((step) => {
        const p = result.probabilities[String(step)] ?? 0;
        return <span key={step} className="ladder-step" style={{ opacity: 0.18 + 0.82 * p }} />;
      })}
    </span>
  );
}

function ResultRow({
  verdictId,
  result,
  onChanged,
}: {
  verdictId: number;
  result: CriterionResult;
  onChanged: (verdict: Verdict) => void;
}) {
  const [busy, setBusy] = useState<"opinion" | "correct" | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const run = async (kind: "opinion" | "correct", work: () => Promise<Verdict>) => {
    setBusy(kind);
    setError(null);
    try {
      onChanged(await work());
    } catch (caught) {
      setError(asApiError(caught));
    } finally {
      setBusy(null);
    }
  };

  const percent = result.kind === "percent";
  const nearest = result.level !== null ? Math.min(5, Math.max(1, Math.round(result.level))) : null;
  let value;
  if (result.refused) {
    value = <span className="verdict-refused">The Judge gave no answer on this one.</span>;
  } else if (percent) {
    value = (
      <span className="verdict-value">
        <strong>{result.percent}%</strong>
      </span>
    );
  } else {
    value = (
      <span className="verdict-value">
        <Ladder result={result} />
        <strong>{nearest}</strong>
        <span className="verdict-level-text">{result.levels[(nearest ?? 1) - 1]}</span>
      </span>
    );
  }
  const opinion = result.second_opinion;
  return (
    <li className="verdict-row">
      <div className="verdict-head">
        <span className="verdict-name">{result.name}</span>
        {result.sure === null || result.refused ? null : (
          <span className={result.sure ? "verdict-sure" : "verdict-unsure"}>{result.sure ? "sure" : "unsure"}</span>
        )}
      </div>
      {value}
      {opinion ? (
        <p className="verdict-opinion">
          <span className="verdict-opinion-value">
            Second opinion: {percent ? `${opinion.percent}%` : `level ${opinion.level}`}
          </span>{" "}
          {opinion.reason}
        </p>
      ) : null}
      <div className="verdict-actions">
        <button
          type="button"
          className="link-button"
          disabled={busy !== null}
          onClick={() => void run("opinion", () => askSecondOpinion(verdictId, result.key))}
        >
          {busy === "opinion" ? "Asking…" : opinion ? "Ask again" : "Second opinion"}
        </button>
        <label className="verdict-correct">
          <span>Your {percent ? "estimate" : "level"}</span>
          <select
            value={result.correction ?? ""}
            disabled={busy !== null}
            onChange={(event) =>
              void run("correct", () =>
                correctVerdict(verdictId, result.key, event.target.value === "" ? null : Number(event.target.value)),
              )
            }
          >
            <option value="">Not set</option>
            {(percent ? [0, 10, 20, 30, 40, 50, 60, 70, 80, 90, 100] : [1, 2, 3, 4, 5]).map((n) => (
              <option key={n} value={n}>
                {percent ? `${n}%` : `${n}: ${result.levels[n - 1]}`}
              </option>
            ))}
          </select>
        </label>
      </div>
      {error ? <ErrorNotice error={error} /> : null}
    </li>
  );
}
