import { useEffect, useState } from "react";

import { type ApiError, asApiError } from "../api";
import { acceptSuggestion, dismissSuggestion, readVariants, sharpenIdea, type Suggestion } from "../suggest";
import { ErrorNotice } from "./ErrorNotice";
import { Thumbs } from "./Thumbs";

// Sharpen on Deciding: up to three sharper variants of a vague Idea; using one rewrites the
// Idea and keeps the original underneath (docs/SPEC.md, section 4.2). It sits in a fold, which
// says how many variants wait (`onVariants`).
export function SharpenPanel({
  ideaId,
  onChanged,
  onVariants,
}: {
  ideaId: number;
  onChanged: () => void;
  onVariants?: (count: number) => void;
}) {
  const [variants, setVariants] = useState<Suggestion[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  useEffect(() => {
    readVariants(ideaId).then(setVariants, () => undefined);
  }, [ideaId]);
  useEffect(() => {
    onVariants?.(variants.length);
  }, [variants.length, onVariants]);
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
        <span className="hint">Using one rewrites this Idea and keeps the original underneath.</span>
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
