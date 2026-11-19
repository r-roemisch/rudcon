import { type DependencyList, useEffect, useState } from "react";

import { type ApiError, asApiError } from "./api";

// Loads data for a screen, and loads it again on `reload()` or when `deps` change. While a
// reload runs, the previous data stays on screen.

export type Loaded<T> =
  | { status: "loading" }
  | { status: "ready"; data: T }
  | { status: "failed"; error: ApiError };

export function useLoad<T>(load: () => Promise<T>, deps: DependencyList) {
  const [version, setVersion] = useState(0);
  const [state, setState] = useState<Loaded<T>>({ status: "loading" });

  useEffect(() => {
    let current = true;
    load().then(
      (data) => current && setState({ status: "ready", data }),
      (error: unknown) => current && setState({ status: "failed", error: asApiError(error) }),
    );
    return () => {
      current = false;
    };
    // `load` is a new function on every render; `deps` says when it really changes.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, version]);

  return { state, reload: () => setVersion((v) => v + 1) };
}
