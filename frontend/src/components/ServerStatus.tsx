import { useCallback, useEffect, useState } from "react";

import { api, asApiError, type ApiError } from "../api";
import { ErrorNotice } from "./ErrorNotice";

// Checks once that Rudcon's server answers, and says so plainly when it does not.
export function ServerStatus() {
  const [problem, setProblem] = useState<ApiError | null>(null);

  const check = useCallback(async () => {
    try {
      await api<{ status: string }>("/api/health");
      setProblem(null);
    } catch (error) {
      setProblem(asApiError(error));
    }
  }, []);

  useEffect(() => {
    void check();
  }, [check]);

  return problem ? <ErrorNotice error={problem} onRetry={() => void check()} /> : null;
}
