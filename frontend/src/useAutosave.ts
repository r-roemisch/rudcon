import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";

import { asApiError } from "./api";

// Saves what the Author writes as they type (docs/SPEC.md, section 9, rule 1): the Core text
// in the Content Workshop, and a Piece's parts on a Channel page.
//
// - A save runs a moment after typing stops, on Ctrl+S, and when the page is left.
// - Until the server confirms a save, the value is also kept in this browser, so a server
//   that is not answering, or a closed tab, loses nothing. The copy is offered back the next
//   time the same thing is opened.
// - Each save names the revision it was written on. If it was changed in another window, or
//   redrafted, the server refuses, and the Author decides which version to keep.

const QUIET_MS = 900;
const RETRY_MS = 5000;

export type SaveState =
  | { kind: "saved" }
  | { kind: "unsaved" }
  | { kind: "saving" }
  | { kind: "failed"; message: string }
  | { kind: "conflict"; message: string };

export interface Backup<T> {
  value: T;
  base: number;
  at: number;
}

export function readBackup<T>(key: string): Backup<T> | null {
  try {
    const raw = localStorage.getItem(key);
    if (!raw) {
      return null;
    }
    const parsed = JSON.parse(raw) as Partial<Backup<T>>;
    if (parsed.value === undefined || typeof parsed.base !== "number" || typeof parsed.at !== "number") {
      return null;
    }
    return { value: parsed.value, base: parsed.base, at: parsed.at };
  } catch {
    return null;
  }
}

export function clearBackup(key: string): void {
  try {
    localStorage.removeItem(key);
  } catch {
    // Storage is blocked: there is nothing to clear.
  }
}

function writeBackup<T>(key: string, backup: Backup<T>): void {
  try {
    localStorage.setItem(key, JSON.stringify(backup));
  } catch {
    // Storage is blocked or full: the server save still runs.
  }
}

export interface AutosaveOptions<T, R extends { revision: number }> {
  // Where this browser keeps the unsaved copy.
  backupKey: string;
  initial: T;
  revision: number;
  send: (value: T, baseRevision: number) => Promise<R>;
  // The same save as a request that outlives the page, for when the page is left.
  sendOnLeave: (value: T, baseRevision: number) => void;
  onSaved?: (result: R) => void;
}

const same = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b);

export function useAutosave<T, R extends { revision: number }>(options: AutosaveOptions<T, R>) {
  const { backupKey } = options;
  const [value, setValue] = useState<T>(options.initial);
  const [state, setState] = useState<SaveState>({ kind: "saved" });
  const revision = useRef(options.revision);
  const saved = useRef<T>(options.initial);
  const latest = useRef<T>(options.initial);
  const timer = useRef<number | undefined>(undefined);
  const running = useRef(false);
  const again = useRef(false);
  // The callers' functions change on every render; the latest ones are used.
  const calls = useRef(options);
  useLayoutEffect(() => {
    calls.current = options;
  });

  // `force` saves even an unchanged value: used after choosing to keep this window's version.
  const save = useCallback(
    async (force = false): Promise<boolean> => {
      window.clearTimeout(timer.current);
      if (running.current) {
        again.current = true;
        return false;
      }
      const sending = latest.current;
      if (!force && same(sending, saved.current)) {
        setState({ kind: "saved" });
        clearBackup(backupKey);
        return true;
      }
      running.current = true;
      setState({ kind: "saving" });
      try {
        const result = await calls.current.send(sending, revision.current);
        revision.current = result.revision;
        saved.current = sending;
        calls.current.onSaved?.(result);
        if (same(latest.current, sending)) {
          setState({ kind: "saved" });
          clearBackup(backupKey);
        } else {
          again.current = true;
        }
        return true;
      } catch (caught) {
        const error = asApiError(caught);
        if (error.code === "conflict") {
          setState({ kind: "conflict", message: error.message });
        } else {
          setState({ kind: "failed", message: error.message });
          if (error.retry) {
            timer.current = window.setTimeout(() => void save(), RETRY_MS);
          }
        }
        return false;
      } finally {
        running.current = false;
        if (again.current) {
          again.current = false;
          timer.current = window.setTimeout(() => void save(), QUIET_MS);
        }
      }
    },
    [backupKey],
  );

  const change = useCallback(
    (next: T) => {
      setValue(next);
      latest.current = next;
      setState((current) => (current.kind === "conflict" ? current : { kind: "unsaved" }));
      writeBackup(backupKey, { value: next, base: revision.current, at: Date.now() });
      window.clearTimeout(timer.current);
      timer.current = window.setTimeout(() => void save(), QUIET_MS);
    },
    [backupKey, save],
  );

  // Write over the version saved in another window, after the Author chose to keep this one.
  const keepMine = useCallback(
    async (latestRevision: number) => {
      revision.current = latestRevision;
      setState({ kind: "unsaved" });
      return save(true);
    },
    [save],
  );

  // Take the version on the server instead: after loading the latest, or after a redraft.
  const replace = useCallback(
    (next: T, nextRevision: number) => {
      window.clearTimeout(timer.current);
      revision.current = nextRevision;
      saved.current = next;
      latest.current = next;
      setValue(next);
      setState({ kind: "saved" });
      clearBackup(backupKey);
    },
    [backupKey],
  );

  useEffect(() => {
    // Leaving the page or the screen: send what is not saved yet. The copy in this browser
    // stays until a save is confirmed.
    const flush = () => {
      if (!same(latest.current, saved.current)) {
        calls.current.sendOnLeave(latest.current, revision.current);
      }
    };
    window.addEventListener("pagehide", flush);
    return () => {
      window.removeEventListener("pagehide", flush);
      window.clearTimeout(timer.current);
      flush();
    };
  }, [backupKey]);

  return { value, change, state, save, keepMine, replace };
}

// A PUT that finishes after the page is gone. Failures are ignored: the copy in this
// browser is still there.
export function sendOnLeave(path: string, body: unknown): void {
  void fetch(path, {
    method: "PUT",
    keepalive: true,
    headers: { "Content-Type": "application/json", Accept: "application/json" },
    body: JSON.stringify(body),
  }).catch(() => undefined);
}
