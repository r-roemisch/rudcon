import { type DependencyList, useEffect, useRef, useState } from "react";

import { type ApiError, asApiError } from "./api";

// Loads data for a screen, and loads it again on `reload()` or when `deps` change. While a
// reload runs, the previous data stays on screen. A reload that fails keeps it there too,
// with the error beside it (ReloadFailed), so a server that stops answering for a moment
// never takes away a screen the Author is working on.

export type Loaded<T> =
  | { status: "loading" }
  | { status: "ready"; data: T; reloadError?: ApiError }
  | { status: "failed"; error: ApiError };

export function useLoad<T>(load: () => Promise<T>, deps: DependencyList) {
  const [version, setVersion] = useState(0);
  const [state, setState] = useState<Loaded<T>>({ status: "loading" });
  // Which `deps` the data on screen was loaded for: only a reload of the same data keeps it
  // when it fails, never another Channel's or Idea's.
  const asked = useRef(0);
  const shown = useRef<number | null>(null);
  useEffect(() => {
    asked.current += 1;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);

  useEffect(() => {
    let current = true;
    const loadingFor = asked.current;
    load().then(
      (data) => {
        if (current) {
          shown.current = loadingFor;
          setState({ status: "ready", data });
        }
      },
      (error: unknown) => {
        if (!current) {
          return;
        }
        const failed = asApiError(error);
        setState((before) =>
          before.status === "ready" && shown.current === loadingFor
            ? { status: "ready", data: before.data, reloadError: failed }
            : { status: "failed", error: failed },
        );
      },
    );
    return () => {
      current = false;
    };
    // `load` is a new function on every render; `deps` says when it really changes.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, version]);

  return { state, reload: () => setVersion((v) => v + 1) };
}
