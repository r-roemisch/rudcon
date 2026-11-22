import { useState } from "react";

import { MAX_SEARCHES } from "../suggest";

// Before any web search (docs/SPEC.md, section 2, rule 6): the searches planned and what
// they cost, to edit, add to, run or skip. `perSearch` is what one search costs, `extra` what
// comes on top whatever the number of searches, such as reading the pages afterwards.
export function SearchConfirm({
  lead,
  searches: planned,
  perSearch,
  extra = 0,
  busy,
  skip = "Skip searching",
  onSearch,
}: {
  lead: string;
  searches: string[];
  perSearch: number;
  extra?: number;
  busy: boolean;
  skip?: string;
  onSearch: (searches: string[] | null) => void;
}) {
  const [searches, setSearches] = useState(planned.length ? planned : [""]);
  const kept = searches.filter((s) => s.trim());
  const cost = perSearch * kept.length + (kept.length ? extra : 0);
  return (
    <div className="chat-search">
      <p>
        {lead} It costs about ${cost.toFixed(3)}. Edit the searches, or {skip.toLowerCase()}.
      </p>
      {searches.map((search, i) => (
        <input
          key={i}
          aria-label={`Search ${i + 1}`}
          value={search}
          maxLength={200}
          onChange={(event) => setSearches(searches.map((s, j) => (j === i ? event.target.value : s)))}
        />
      ))}
      <div className="notice-actions">
        <button type="button" className="button button-small" disabled={busy || !kept.length} onClick={() => onSearch(kept)}>
          {busy ? "Searching…" : "Search"}
        </button>
        {searches.length < MAX_SEARCHES ? (
          <button type="button" className="button button-small button-quiet" disabled={busy} onClick={() => setSearches([...searches, ""])}>
            Add a search
          </button>
        ) : null}
        <button type="button" className="button button-small button-quiet" disabled={busy} onClick={() => onSearch(null)}>
          {skip}
        </button>
      </div>
    </div>
  );
}
