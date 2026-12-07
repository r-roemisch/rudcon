import { type FormEvent, type KeyboardEvent, useEffect, useRef, useState } from "react";

import { ApiError, asApiError } from "../../api";
import {
  approvePiece,
  draftPiece,
  type Fields,
  partOptions,
  pieceBackupKey,
  type PiecePageData,
  problems,
  savePiece,
  type SelectionHow,
  selectionOptions,
  showVersion,
} from "../../pieces";
import { readBackup, sendOnLeave, useAutosave } from "../../useAutosave";
import type { Selected } from "./SelectionBar";

// A draft's state and what is done to it: saved, redrafted, partly rewritten, brought back, approved.
export function useDraftWork(data: PiecePageData, onChanged: () => void) {
  const { piece, format } = data;
  const backupKey = pieceBackupKey(piece.id);
  const editor = useAutosave({
    backupKey,
    initial: piece.fields,
    revision: piece.revision,
    send: (fields: Fields, base: number) => savePiece(piece.id, fields, base),
    sendOnLeave: (fields: Fields, base: number) =>
      sendOnLeave(`/api/pieces/${piece.id}`, { fields, base_revision: base }),
  });
  const [backup, setBackup] = useState(() => {
    const found = readBackup<Fields>(backupKey);
    return found && JSON.stringify(found.value) !== JSON.stringify(piece.fields) ? found : null;
  });
  const [busy, setBusy] = useState<"redrafting" | "updating" | "rewriting" | "approving" | "bringing back" | null>(
    null,
  );
  const [noteOpen, setNoteOpen] = useState(false);
  const [note, setNote] = useState("");
  // The quick redraft running now, by its label.
  const [quickRunning, setQuickRunning] = useState<string | null>(null);
  // One part being rewritten: which, and its new versions once they are here.
  // With `words`, only words selected in the part are rewritten (docs/SPEC.md, 4.9).
  const [rewrite, setRewrite] = useState<{
    part: string;
    post: number | null;
    options: string[] | null;
    words?: Selected;
  } | null>(null);
  // Words selected in the Preview, which can be rewritten alone.
  const [selected, setSelected] = useState<Selected | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const found = problems(format, editor.value);

  const setPart = (key: string, value: string | string[]) => editor.change({ ...editor.value, [key]: value });

  // A redraft following a note, typed or quick; with `update`, the Core text's changes
  // are brought in instead. The draft as it stands is saved first, and kept to bring back.
  const redraftWith = async (text: string, how: { quick?: string; update?: boolean } = {}) => {
    setBusy(how.update ? "updating" : "redrafting");
    setQuickRunning(how.quick ?? null);
    setRewrite(null);
    setError(null);
    try {
      if (await editor.save()) {
        const redrafted = await draftPiece(piece.id, text, how.update ?? false);
        editor.replace(redrafted.fields, redrafted.revision);
        setNote("");
        setNoteOpen(false);
        onChanged();
      }
    } catch (caught) {
      setError(asApiError(caught));
    } finally {
      setBusy(null);
      setQuickRunning(null);
    }
  };

  const redraft = (event: FormEvent) => {
    event.preventDefault();
    void redraftWith(note);
  };

  const askRewrite = async (part: string, post: number | null) => {
    setBusy("rewriting");
    setRewrite({ part, post, options: null });
    setError(null);
    try {
      if (await editor.save()) {
        const { options } = await partOptions(piece.id, part, post);
        setRewrite({ part, post, options });
      } else {
        setRewrite(null);
      }
    } catch (caught) {
      setError(asApiError(caught));
      setRewrite(null);
    } finally {
      setBusy(null);
    }
  };

  const askSelection = async (how: SelectionHow, note = "") => {
    if (selected === null) {
      return;
    }
    const words = selected;
    setBusy("rewriting");
    setRewrite({ part: words.part, post: words.post, options: null, words });
    setError(null);
    try {
      if (await editor.save()) {
        const { options } = await selectionOptions(piece.id, words.part, words.post, words.start, words.end, how, note);
        setRewrite({ part: words.part, post: words.post, options, words });
        setSelected(null);
      } else {
        setRewrite(null);
      }
    } catch (caught) {
      setError(asApiError(caught));
      setRewrite(null);
    } finally {
      setBusy(null);
    }
  };

  const textOf = (key: string, post: number | null): string => {
    const value = editor.value[key];
    return post === null ? (typeof value === "string" ? value : "") : Array.isArray(value) ? (value[post] ?? "") : "";
  };

  // A part with a version in place: the whole part, or the selected words in it. Words the
  // Author changed meanwhile are found again where they moved; gone, nothing is replaced.
  const withVersion = (text: string): string | null => {
    if (rewrite === null) {
      return null;
    }
    const words = rewrite.words;
    if (!words) {
      return text;
    }
    const current = textOf(rewrite.part, rewrite.post);
    const at = current.slice(words.start, words.end) === words.text ? words.start : current.indexOf(words.text);
    return at < 0 ? null : current.slice(0, at) + text + current.slice(at + words.text.length);
  };

  // The chosen version takes the part's place, or the selected words', and is saved like
  // any edit.
  const pick = (text: string) => {
    if (rewrite === null) {
      return;
    }
    const next = withVersion(text);
    if (next === null) {
      setError(new ApiError("moved", "The selected words were changed meanwhile. Select them again.", false));
      setRewrite(null);
      return;
    }
    const current = editor.value[rewrite.part];
    if (rewrite.post !== null && Array.isArray(current)) {
      setPart(rewrite.part, current.map((post, index) => (index === rewrite.post ? next : post)));
    } else {
      setPart(rewrite.part, next);
    }
    setRewrite(null);
  };

  // Every version of the draft is kept, with the Author's edits; this brings one back,
  // and the others, newer ones included, stay kept.
  const bringBack = async (number: number) => {
    setBusy("bringing back");
    setError(null);
    try {
      if (await editor.save()) {
        const shownNow = await showVersion(piece.id, number);
        editor.replace(shownNow.fields, shownNow.revision);
        onChanged();
      }
    } catch (caught) {
      setError(asApiError(caught));
    } finally {
      setBusy(null);
    }
  };

  const approve = async () => {
    setBusy("approving");
    setError(null);
    try {
      if (await editor.save()) {
        await approvePiece(piece.id);
        onChanged();
      }
    } catch (caught) {
      setError(asApiError(caught));
    } finally {
      setBusy(null);
    }
  };

  const onKeyDown = (event: KeyboardEvent) => {
    if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "s") {
      event.preventDefault();
      void editor.save();
    }
  };

  // A redraft asked for on another screen: it replaces this draft when it arrives, unless
  // there are edits here still to save, which then meet the usual question of which to keep.
  const elsewhere = piece.drafting && busy !== "redrafting";
  const shown = useRef(piece.revision);
  useEffect(() => {
    if (piece.revision !== shown.current && !piece.drafting && busy === null && editor.state.kind === "saved") {
      editor.replace(piece.fields, piece.revision);
    }
    shown.current = piece.revision;
    // Only a new revision from the server matters here.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [piece.revision, piece.drafting]);

  // A redraft replaces the whole draft, so it holds every part. While one part is
  // rewritten only that part waits; the others can still be typed in (docs/SPEC.md, 4.9).
  const whole = (busy !== null && busy !== "rewriting") || elsewhere;
  const locked = whole || busy === "rewriting";
  const held = busy === "rewriting" && rewrite !== null ? { key: rewrite.part, post: rewrite.post } : null;
  const canApprove = !locked && found.length === 0;

  // Ctrl+Enter approves, when nothing must be fixed. In the redraft note it is left alone.
  const approveNow = useRef(() => {});
  approveNow.current = () => {
    if (canApprove) {
      void approve();
    }
  };
  useEffect(() => {
    const onKey = (event: globalThis.KeyboardEvent) => {
      if ((event.ctrlKey || event.metaKey) && event.key === "Enter") {
        if (event.target instanceof Element && event.target.closest(".redraft-form")) {
          return;
        }
        event.preventDefault();
        approveNow.current();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  return {
    editor,
    backupKey,
    backup,
    setBackup,
    busy,
    noteOpen,
    setNoteOpen,
    note,
    setNote,
    quickRunning,
    rewrite,
    setRewrite,
    selected,
    setSelected,
    error,
    found,
    setPart,
    redraftWith,
    redraft,
    askRewrite,
    askSelection,
    withVersion,
    pick,
    bringBack,
    approve,
    onKeyDown,
    elsewhere,
    whole,
    locked,
    held,
    canApprove,
  };
}
