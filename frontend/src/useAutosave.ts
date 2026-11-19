import { useCallback, useEffect, useRef, useState } from "react";

import { asApiError } from "./api";
import { saveCoreText } from "./workshop";

// Saves the Core text as the Author types (docs/SPEC.md, section 9, rule 1).
//
// - A save runs a moment after typing stops, on Ctrl+S, and when the page is left.
// - Until the server confirms a save, the text is also kept in this browser, so a server
//   that is not answering, or a closed tab, loses nothing. The copy is offered back the next
//   time the Core text is opened.
// - Each save names the revision it was written on. If the text was changed in another
//   window, the server refuses, and the Author decides which version to keep.

const QUIET_MS = 900;
const RETRY_MS = 5000;

export type SaveState =
  | { kind: "saved" }
  | { kind: "unsaved" }
  | { kind: "saving" }
  | { kind: "failed"; message: string }
  | { kind: "conflict"; message: string };

interface Backup {
  text: string;
  base: number;
  at: number;
}

function backupKey(ideaId: number): string {
  return `rudcon-core-text-${ideaId}`;
}

export function readBackup(ideaId: number): Backup | null {
  try {
    const raw = localStorage.getItem(backupKey(ideaId));
    return raw ? (JSON.parse(raw) as Backup) : null;
  } catch {
    return null;
  }
}

export function clearBackup(ideaId: number): void {
  try {
    localStorage.removeItem(backupKey(ideaId));
  } catch {
    // Storage is blocked: there is nothing to clear.
  }
}

function writeBackup(ideaId: number, backup: Backup): void {
  try {
    localStorage.setItem(backupKey(ideaId), JSON.stringify(backup));
  } catch {
    // Storage is blocked or full: the server save still runs.
  }
}

export function useAutosave(ideaId: number, initialText: string, initialRevision: number) {
  const [text, setText] = useState(initialText);
  const [state, setState] = useState<SaveState>({ kind: "saved" });
  const [words, setWords] = useState(() => initialText.split(/\s+/).filter(Boolean).length);
  const revision = useRef(initialRevision);
  const saved = useRef(initialText);
  const latest = useRef(initialText);
  const timer = useRef<number | undefined>(undefined);
  const running = useRef(false);
  const again = useRef(false);

  // `force` saves even an unchanged text: used after choosing to keep this window's version.
  const save = useCallback(async (force = false): Promise<boolean> => {
    window.clearTimeout(timer.current);
    if (running.current) {
      again.current = true;
      return false;
    }
    const value = latest.current;
    if (!force && value === saved.current) {
      setState({ kind: "saved" });
      clearBackup(ideaId);
      return true;
    }
    running.current = true;
    setState({ kind: "saving" });
    try {
      const result = await saveCoreText(ideaId, value, revision.current);
      revision.current = result.revision;
      saved.current = value;
      setWords(result.words);
      if (latest.current === value) {
        setState({ kind: "saved" });
        clearBackup(ideaId);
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
  }, [ideaId]);

  const change = useCallback(
    (value: string) => {
      setText(value);
      latest.current = value;
      setState((current) => (current.kind === "conflict" ? current : { kind: "unsaved" }));
      writeBackup(ideaId, { text: value, base: revision.current, at: Date.now() });
      window.clearTimeout(timer.current);
      timer.current = window.setTimeout(() => void save(), QUIET_MS);
    },
    [ideaId, save],
  );

  // Write over the text saved in another window, after the Author chose to keep this one.
  const keepMine = useCallback(
    async (latestRevision: number) => {
      revision.current = latestRevision;
      setState({ kind: "unsaved" });
      return save(true);
    },
    [save],
  );

  useEffect(() => {
    // Leaving the page or the screen: send what is not saved yet. `keepalive` lets the
    // request finish after the page is gone; the copy in this browser stays until then.
    const flush = () => {
      if (latest.current !== saved.current) {
        void fetch(`/api/ideas/${ideaId}/core-text`, {
          method: "PUT",
          keepalive: true,
          headers: { "Content-Type": "application/json", Accept: "application/json" },
          body: JSON.stringify({ text: latest.current, base_revision: revision.current }),
        }).catch(() => undefined);
      }
    };
    window.addEventListener("pagehide", flush);
    return () => {
      window.removeEventListener("pagehide", flush);
      window.clearTimeout(timer.current);
      flush();
    };
  }, [ideaId]);

  return { text, change, state, words, save, keepMine };
}
