import { Link } from "react-router";

import type { ApiError } from "../api";

// How a failure looks on every screen: what went wrong in plain words, and the way out —
// trying again where that can help, or the screen that fixes it.
export function ErrorNotice({ error, onRetry }: { error: ApiError; onRetry?: () => void }) {
  return (
    <div className="notice notice-error" role="alert">
      <p>{error.message}</p>
      {(error.retry && onRetry) || error.action ? (
        <div className="notice-actions">
          {error.retry && onRetry ? (
            <button type="button" className="button" onClick={onRetry}>
              Try again
            </button>
          ) : null}
          {error.action ? (
            <Link className="button button-quiet" to={error.action.to}>
              {error.action.label}
            </Link>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}
