import type { ApiError } from "../api";
import { ErrorNotice } from "./ErrorNotice";

// A reload that failed, shown above the data it could not bring up to date (useLoad).
export function ReloadFailed({ error, onRetry }: { error?: ApiError; onRetry: () => void }) {
  if (!error) {
    return null;
  }
  return (
    <div className="reload-failed">
      <p className="quiet">What is shown here may be out of date:</p>
      <ErrorNotice error={error} onRetry={onRetry} />
    </div>
  );
}
