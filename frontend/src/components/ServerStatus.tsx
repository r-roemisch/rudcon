import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router";

import { api, asApiError, type ApiError } from "../api";
import { ErrorNotice } from "./ErrorNotice";

// Checks once that Rudcon's server answers, and says so plainly when it does not. While
// Demo mode is on, every screen says so (docs/SPEC.md, section 5).
export function ServerStatus() {
  const [problem, setProblem] = useState<ApiError | null>(null);
  const [demo, setDemo] = useState(false);

  const check = useCallback(async () => {
    try {
      const health = await api<{ status: string; demo?: boolean }>("/api/health");
      setDemo(Boolean(health.demo));
      setProblem(null);
    } catch (error) {
      setProblem(asApiError(error));
    }
  }, []);

  useEffect(() => {
    void check();
  }, [check]);

  if (problem) {
    return <ErrorNotice error={problem} onRetry={() => void check()} />;
  }
  return demo ? (
    <div className="demo-banner" role="status">
      <strong>Demo mode.</strong> Everything you see is sample data, kept apart from your own, which is untouched.{" "}
      <Link to="/settings#demo-mode">Switch it off in Settings</Link>
    </div>
  ) : null;
}
