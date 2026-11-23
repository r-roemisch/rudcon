import { type FormEvent, Fragment, type KeyboardEvent, type ReactNode, useEffect, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router";

import { ApiError, asApiError } from "../api";
import { CloseIdea } from "../components/CloseIdea";
import { ErrorNotice } from "../components/ErrorNotice";
import { NextPieceOffer, PieceQueueNav } from "../components/NextPiece";
import { EditablePreview, PartCounter, Preview, type PreviewEditing } from "../components/Preview";
import { ReloadFailed } from "../components/ReloadFailed";
import { SaveConflict, SaveStatus } from "../components/SaveStatus";
import { Thumbs } from "../components/Thumbs";
import { AI_WRITTEN_LIMITS, askSecondOpinion, opinionValue } from "../judge";
import {
  approvePiece,
  backToDraft,
  draftPiece,
  exportPiece,
  type Fields,
  type Format,
  judgePiece,
  type Part,
  partOptions,
  type Piece,
  pieceBackupKey,
  type PiecePageData,
  piecePath,
  type PieceQueue,
  versionLabel,
  planPiece,
  problems,
  publishPiece,
  readPiece,
  readPiecePage,
  savePiece,
  type SelectionHow,
  selectionOptions,
  showVersion,
  withdrawPiece,
  writeMyself,
} from "../pieces";
import type { Screen } from "../screens";
import { clearBackup, readBackup, sendOnLeave, useAutosave } from "../useAutosave";
import { useLoad } from "../useLoad";
import { usePoll } from "../usePoll";

// A Piece's own page (docs/SPEC.md, sections 4.4 and 4.9). The Preview is the main part,
// as wide as its platform shows it, and what the public sees is typed into it; Fields shows
// the same Piece as one field per part instead. The panel on the right stays in view: what
// must be fixed, the quick redrafts and Approve, the rest behind More; once approved, the
// Hand-off. Next Piece goes on to the next Piece waiting, on any Channel.

const isMac = typeof navigator !== "undefined" && /Mac|iPhone|iPad/.test(navigator.platform);

function inTextField(target: EventTarget | null): boolean {
  return target instanceof HTMLTextAreaElement || target instanceof HTMLInputElement;
}

export function PiecePage({ screen }: { screen: Screen }) {
  const id = Number(useParams().pieceId);
  const page = useLoad(() => readPiecePage(id), [id]);
  const navigate = useNavigate();
  const ready = page.state.status === "ready";
  // A draft asked for elsewhere, such as in the Content Workshop, shows up when it is ready.
  // So does the reading of a new draft for whether it sounds AI-written.
  usePoll(
    ready && page.state.status === "ready" && (page.state.data.piece.drafting || page.state.data.piece.ai_reading),
    page.reload,
  );

  // Alt+Right opens the next Piece waiting, Alt+Left the one before. On a Mac, Option with
  // an arrow moves by word inside a text, so there it is left to the text.
  const queue = page.state.status === "ready" ? page.state.data.queue : null;
  useEffect(() => {
    if (queue === null) {
      return undefined;
    }
    const onKey = (event: globalThis.KeyboardEvent) => {
      if (!event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) {
        return;
      }
      if (isMac && inTextField(event.target)) {
        return;
      }
      const to = event.key === "ArrowRight" ? queue.next : event.key === "ArrowLeft" ? queue.previous : null;
      if (to) {
        event.preventDefault();
        navigate(piecePath(to));
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [queue, navigate]);

  let body;
  if (page.state.status === "failed") {
    body = <ErrorNotice error={page.state.error} onRetry={page.reload} />;
  } else if (page.state.status === "loading") {
    body = <p className="quiet">Loading…</p>;
  } else {
    const data = page.state.data;
    const { piece, format } = data;
    const toChannel = () => navigate(screen.path);
    let work;
    if (piece.status === "published") {
      work = <Published data={data} onChanged={page.reload} />;
    } else if (!piece.drafted) {
      work = <PieceStart data={data} onChanged={page.reload} onWithdrawn={toChannel} />;
    } else if (piece.status === "draft") {
      work = <DraftWork data={data} onChanged={page.reload} onWithdrawn={toChannel} />;
    } else {
      work = <Handoff data={data} onChanged={page.reload} />;
    }
    body = (
      <>
        <ReloadFailed error={page.state.reloadError} onRetry={page.reload} />
        <title>{`${format.name}: ${piece.idea_title} – Rudcon`}</title>
        <header className="pp-head">
          <h1 className="pp-title">
            <span className="channel-dot" aria-hidden="true" /> {format.name} <span className="pp-title-from">from</span>{" "}
            <Link to={`/workshop/${piece.idea_id}`}>{piece.idea_title}</Link>
          </h1>
          <PieceQueueNav queue={data.queue} />
        </header>
        {/* Next Piece may open another Piece of the same Channel: its editor starts afresh. */}
        <Fragment key={piece.id}>{work}</Fragment>
      </>
    );
  }

  return (
    <article className="piece-page" data-channel={screen.channel}>
      <p className="back">
        <Link to={screen.path}>Back to {screen.name}</Link>
      </p>
      {body}
    </article>
  );
}

// The Piece on the left, the panel of what to do with it on the right, in view while the
// page scrolls. On a narrow screen the panel comes under the Piece.
function PieceLayout({ main, panel }: { main: ReactNode; panel: ReactNode }) {
  return (
    <div className="pp-layout">
      <section className="pp-main" aria-label="The Piece">
        {main}
      </section>
      <aside className="pp-panel" aria-label="What you can do">
        {panel}
      </aside>
    </div>
  );
}

// The Preview, as wide as the platform shows it.
function PreviewFrame({ format, children }: { format: Format; children: ReactNode }) {
  return (
    <div className="pp-preview" data-format={format.key}>
      {children}
    </div>
  );
}

const HINTS: Record<string, string> = {
  x_post: "This is how X will show it. Click into the post to change it.",
  x_thread: "This is how X will show the thread. Click into a post to change it.",
  linkedin_post: "This is how LinkedIn will show it. Click into the post to change it.",
  short: "The Short as YouTube shows it. Click into the hook, the title, the description or the script.",
  livestream: "How YouTube will list the stream. Click into the title or the description; the run-of-show and the time are in the panel.",
  blog_post: "The link card and the page. Click into the title or the summary to change them.",
};

// Parts nobody sees once it is posted: fields in the panel, not in the Preview.
const PRIVATE: Record<string, string[]> = { livestream: ["run_of_show", "scheduled_at"] };

const PUBLISHED_HINT: Record<string, string> = {
  website: "https://your-site.example/blog/…",
  x: "https://x.com/you/status/…",
  youtube: "https://youtube.com/shorts/…",
  linkedin: "https://www.linkedin.com/posts/…",
};

function when(iso: string | null): string {
  return iso ? new Date(iso).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" }) : "";
}

// ── Not drafted yet ──────────────────────────────────────────────────────────────────

function PieceStart({
  data,
  onChanged,
  onWithdrawn,
}: {
  data: PiecePageData;
  onChanged: () => void;
  onWithdrawn: () => void;
}) {
  const { piece, format } = data;
  const [starting, setStarting] = useState<"draft" | "write" | null>(null);
  const [error, setError] = useState<ApiError | null>(null);

  const start = async (how: "draft" | "write") => {
    setStarting(how);
    setError(null);
    try {
      await (how === "draft" ? draftPiece : writeMyself)(piece.id);
      onChanged();
    } catch (caught) {
      setError(asApiError(caught));
    } finally {
      setStarting(null);
    }
  };

  const busy = starting !== null || piece.drafting;
  return (
    <PieceLayout
      main={
        <PreviewFrame format={format}>
          <p className="pv-empty pp-empty">The Preview shows here once the Piece is drafted or written.</p>
        </PreviewFrame>
      }
      panel={
        <div className="pp-panel-stack" aria-busy={busy}>
          <p className="pp-state">{piece.drafting || starting === "draft" ? "A Model is drafting it…" : "Not drafted yet"}</p>
          {piece.draft_error && !busy ? (
            <p className="pp-draft-failed" role="status">
              Its draft failed: {piece.draft_error}
            </p>
          ) : null}
          {data.voice_guide_set ? null : (
            <p className="hint">
              No Voice guide yet, so a draft is written plainly. <Link to="/settings#voice-guide">Write one</Link>
            </p>
          )}
          <button type="button" className="button pp-wide pp-primary" disabled={busy} onClick={() => void start("draft")}>
            Draft it
          </button>
          <button type="button" className="button button-quiet pp-wide" disabled={busy} onClick={() => void start("write")}>
            Write it myself
          </button>
          <Withdraw piece={piece} disabled={busy} onWithdrawn={onWithdrawn} />
          {error ? <ErrorNotice error={error} /> : null}
        </div>
      }
    />
  );
}

// ── A draft: typed into, redrafted, approved ─────────────────────────────────────────

function DraftWork({
  data,
  onChanged,
  onWithdrawn,
}: {
  data: PiecePageData;
  onChanged: () => void;
  onWithdrawn: () => void;
}) {
  const { piece, format, preview_name: name } = data;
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
  const [view, setView] = useState<"preview" | "fields">("preview");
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

  // Rewrite this part, in the Preview: under each part a Model writes, beside its counter.
  const tools = (part: Part, post: number | null) => {
    if (!part.by_model || part.kind === "datetime") {
      return null;
    }
    const value = editor.value[part.key];
    const current = post === null ? (typeof value === "string" ? value : "") : Array.isArray(value) ? (value[post] ?? "") : "";
    const asked = rewrite !== null && rewrite.part === part.key && rewrite.post === post;
    return (
      <>
        <button
          type="button"
          className="link-button"
          disabled={locked || !current.trim()}
          onClick={() => void askRewrite(part.key, post)}
        >
          {post === null ? "Rewrite this part" : "Rewrite this post"}
        </button>
        {asked && rewrite.options === null ? (
          <span className="hint pv-rewriting" role="status">
            Writing three versions…
          </span>
        ) : null}
        {asked && rewrite.options !== null ? (
          <RewriteChoices
            part={part}
            options={rewrite.options}
            words={rewrite.words?.text}
            measure={(option) => withVersion(option) ?? option}
            onPick={pick}
            onKeep={() => setRewrite(null)}
          />
        ) : null}
      </>
    );
  };
  const onSelectWords = (part: Part, post: number | null, start: number, end: number, value: string) => {
    const text = value.slice(start, end);
    setSelected(part.by_model && text.trim() ? { part: part.key, post, start, end, text, name: part.name } : null);
  };
  const editing: PreviewEditing = {
    idBase: `pv-${piece.id}`,
    readOnly: whole,
    held,
    set: setPart,
    tools,
    onKeyDown,
    onSelectWords,
  };

  const editorFor = (part: Part) => (
    <PartEditor
      key={part.key}
      pieceId={piece.id}
      part={part}
      format={format}
      value={editor.value[part.key]}
      readOnly={whole || held?.key === part.key}
      onChange={(value) => setPart(part.key, value)}
      rewrite={rewrite?.part === part.key ? rewrite : null}
      onRewrite={(post) => void askRewrite(part.key, post)}
      onPick={pick}
      onKeep={() => setRewrite(null)}
    />
  );
  const hidden = PRIVATE[format.key] ?? [];
  const hiddenParts = format.parts.filter((part) => hidden.includes(part.key));

  const main = (
    <div className="pp-work" aria-busy={busy === "redrafting" || elsewhere}>
      <div className="pp-toolbar">
        <fieldset className="segmented pp-view-switch">
          <legend className="visually-hidden">Show the Piece as</legend>
          {(["preview", "fields"] as const).map((value) => (
            <label key={value}>
              <input type="radio" name={`piece-view-${piece.id}`} checked={view === value} onChange={() => setView(value)} />
              <span>{value === "preview" ? "Preview" : "Fields"}</span>
            </label>
          ))}
        </fieldset>
        <p className="pp-hint">{view === "preview" ? HINTS[format.key] : "Every part as a field, with its counter."}</p>
      </div>

      {elsewhere ? (
        <p className="piece-older-note" role="status">
          A Model is redrafting it, asked from another screen. The new draft appears here when it is ready.
        </p>
      ) : null}

      {piece.older_than_core_text ? (
        <div className="piece-older-note piece-core-changed">
          <p>The Core text changed since this draft.</p>
          <button
            type="button"
            className="button button-small"
            disabled={locked}
            onClick={() => void redraftWith("", { update: true })}
          >
            {busy === "updating" ? "Bringing the changes in…" : "Bring the changes in"}
          </button>
          <span className="hint">Your version is kept, and you can bring it back.</span>
        </div>
      ) : null}

      {backup ? (
        <div className="notice notice-warn" role="alert">
          <p>
            This browser kept edits to this Piece that were not saved, from {new Date(backup.at).toLocaleString()}.
          </p>
          <div className="notice-actions">
            <button
              type="button"
              className="button button-small"
              onClick={() => {
                editor.change(backup.value);
                setBackup(null);
              }}
            >
              Restore them
            </button>
            <button
              type="button"
              className="button button-small button-quiet"
              onClick={() => {
                clearBackup(backupKey);
                setBackup(null);
              }}
            >
              Discard them
            </button>
          </div>
        </div>
      ) : null}

      {editor.state.kind === "conflict" ? (
        <SaveConflict
          message={editor.state.message}
          keep={async () => editor.keepMine((await readPiece(piece.id)).revision)}
          loadLatest={async () => {
            const latest = await readPiece(piece.id);
            editor.replace(latest.fields, latest.revision);
            onChanged();
          }}
        />
      ) : null}

      {view === "preview" ? (
        <PreviewFrame format={format}>
          <SelectionBar selected={selected} disabled={locked} onAsk={(how, note) => void askSelection(how, note)} />
          <EditablePreview format={format} fields={editor.value} name={name} edit={editing} />
        </PreviewFrame>
      ) : (
        <div className="piece-card pp-fields">
          <div className="piece-parts" onKeyDown={onKeyDown}>
            {format.parts.map(editorFor)}
          </div>
        </div>
      )}

      <p className="pp-status">
        <span>{piece.drafted_by ? `Drafted by ${piece.drafted_by_name}` : "Written by you"}</span>
        {piece.redraft_notes.length > 0 ? (
          <span>{piece.redraft_notes.length === 1 ? "Redrafted once" : `Redrafted ${piece.redraft_notes.length} times`}</span>
        ) : null}
        <SaveStatus state={editor.state} />
        {piece.ai_reading ? <span className="pp-pending">Reading whether it sounds AI-written…</span> : null}
      </p>
      <Versions versions={piece.versions} disabled={locked} onShow={(number) => void bringBack(number)} />
    </div>
  );

  const panel = (
    <div className="pp-panel-stack">
      {found.length > 0 ? (
        <div className="piece-problems pp-fix" role="status">
          <p>Before it can be approved:</p>
          <ul>
            {found.map((problem) => (
              <li key={problem}>{problem}</li>
            ))}
          </ul>
        </div>
      ) : null}

      {format.quick.length > 0 ? (
        <div className="pp-quick" role="group" aria-labelledby={`quick-${piece.id}`}>
          <h2 id={`quick-${piece.id}`} className="pp-label">
            Quick redraft
          </h2>
          <div className="pp-chips">
            {format.quick.map((quick) => (
              <button
                key={quick.label}
                type="button"
                className="pp-chip"
                title={quick.note}
                disabled={locked}
                onClick={() => void redraftWith(quick.note, { quick: quick.label })}
              >
                {quickRunning === quick.label ? "Redrafting…" : quick.label}
              </button>
            ))}
          </div>
        </div>
      ) : null}

      <div className="pp-approve">
        <button type="button" className="button pp-wide pp-primary" disabled={!canApprove} onClick={() => void approve()}>
          {busy === "approving" ? "Approving…" : "Approve"}
        </button>
        <span className="hint">or Ctrl+Enter</span>
      </div>

      {view === "preview" && hiddenParts.length > 0 ? (
        <details
          className="pp-fold pp-private"
          open={found.some((problem) => hiddenParts.some((part) => problem.startsWith(part.name))) || undefined}
        >
          <summary>Not shown to viewers: {hiddenParts.map((part) => part.name.toLowerCase()).join(", ")}</summary>
          <div className="pp-fold-body">{hiddenParts.map(editorFor)}</div>
        </details>
      ) : null}
      {view === "preview" && format.key === "blog_post" ? (
        <FileHeader fields={editor.value} plannedFor={piece.planned_for} subject={data.idea.subject} />
      ) : null}

      <details className="pp-fold pp-more">
        <summary>More</summary>
        <div className="pp-fold-body">
          {noteOpen ? (
            <form className="redraft-form" onSubmit={redraft}>
              <label htmlFor={`note-${piece.id}`}>What should the redraft change?</label>
              <textarea
                id={`note-${piece.id}`}
                rows={2}
                maxLength={4000}
                value={note}
                disabled={locked}
                placeholder="For example: open with the surprising part. Leave the note empty for a fresh attempt."
                onChange={(event) => setNote(event.target.value)}
              />
              <div className="form-actions">
                <button type="submit" className="button" disabled={locked}>
                  {busy === "redrafting" && quickRunning === null ? "Redrafting…" : "Redraft"}
                </button>
                <button type="button" className="button button-quiet" disabled={locked} onClick={() => setNoteOpen(false)}>
                  Cancel
                </button>
              </div>
              <p className="hint">Your version is kept, and you can bring it back.</p>
            </form>
          ) : (
            <button type="button" className="button button-quiet pp-wide" disabled={locked} onClick={() => setNoteOpen(true)}>
              Redraft with a note
            </button>
          )}
          <PlannedDay piece={piece} onChanged={onChanged} />
          <AiWritten piece={piece} onChanged={onChanged} />
          <ModelWasTold data={data} />
          {piece.drafted_by ? (
            <div className="pp-thumbs">
              <span>Was this draft good?</span>
              <Thumbs target="piece" targetId={piece.id} initial={piece.thumb} />
            </div>
          ) : null}
          <div className="pp-withdraw">
            <Withdraw piece={piece} disabled={locked} onWithdrawn={onWithdrawn} />
          </div>
        </div>
      </details>
      {error ? <ErrorNotice error={error} /> : null}
    </div>
  );

  return <PieceLayout main={main} panel={panel} />;
}

// Words selected in one part of the Preview.
interface Selected {
  part: string;
  post: number | null;
  start: number;
  end: number;
  text: string;
  name: string;
}

const SELECTION_ASKS: { how: SelectionHow; label: string }[] = [
  { how: "shorter", label: "Shorter" },
  { how: "sharper", label: "Sharper" },
  { how: "concrete", label: "More concrete" },
];

// Above the Preview: select words in it to rewrite only those (docs/SPEC.md, 4.9).
function SelectionBar({
  selected,
  disabled,
  onAsk,
}: {
  selected: Selected | null;
  disabled: boolean;
  onAsk: (how: SelectionHow, note: string) => void;
}) {
  const [noting, setNoting] = useState(false);
  const [note, setNote] = useState("");
  useEffect(() => {
    if (selected === null) {
      setNoting(false);
    }
  }, [selected]);
  if (selected === null) {
    return <p className="pp-select-bar pp-select-hint">Select words in the Preview to rewrite only those.</p>;
  }
  // A button press keeps the selection: the words stay chosen while the choice is made.
  const keep = (event: React.MouseEvent) => event.preventDefault();
  return (
    <div className="pp-select-bar" role="group" aria-label="Rewrite the selected words">
      <span className="pp-select-label">Rewrite the selected words:</span>
      {SELECTION_ASKS.map((ask) => (
        <button
          key={ask.how}
          type="button"
          className="pp-chip"
          disabled={disabled}
          onMouseDown={keep}
          onClick={() => onAsk(ask.how, "")}
        >
          {ask.label}
        </button>
      ))}
      {noting ? (
        <form
          className="pp-select-note"
          onSubmit={(event) => {
            event.preventDefault();
            if (note.trim()) {
              onAsk("note", note);
              setNote("");
            }
          }}
        >
          <label htmlFor="selection-note" className="visually-hidden">
            What should change in the selected words?
          </label>
          <input
            id="selection-note"
            value={note}
            maxLength={1000}
            placeholder="What should change?"
            onChange={(event) => setNote(event.target.value)}
          />
          <button type="submit" className="button button-small" disabled={disabled || !note.trim()}>
            Ask
          </button>
        </form>
      ) : (
        <button type="button" className="pp-chip" disabled={disabled} onMouseDown={keep} onClick={() => setNoting(true)}>
          With a note
        </button>
      )}
    </div>
  );
}

// Earlier and Later under the Preview: every version of the draft is kept, and the one
// shown is brought back with the Author's edits to it.
function Versions({
  versions,
  disabled,
  onShow,
}: {
  versions: Piece["versions"];
  disabled: boolean;
  onShow: (number: number) => void;
}) {
  const at = versions.list.findIndex((version) => version.number === versions.shown);
  if (versions.list.length < 2 || at < 0) {
    return null;
  }
  const earlier = versions.list[at - 1];
  const later = versions.list[at + 1];
  return (
    <div className="pp-versions" role="group" aria-label="Versions of the draft">
      <button type="button" className="pp-quiet-button" disabled={disabled || !earlier} onClick={() => earlier && onShow(earlier.number)}>
        Earlier
      </button>
      <span className="pp-version-now">
        Version {at + 1} of {versions.list.length}
      </span>
      <button type="button" className="pp-quiet-button" disabled={disabled || !later} onClick={() => later && onShow(later.number)}>
        Later
      </button>
      <span className="pp-version-what">{versionLabel(versions.list[at]!)}</span>
    </div>
  );
}

// A Blog post's file header: what Write the Markdown file puts above the text, for the
// website to read. Nobody sees it, so it is here and not in the Preview.
function FileHeader({ fields, plannedFor, subject }: { fields: Fields; plannedFor: string | null; subject: string }) {
  const text = (key: string) => (typeof fields[key] === "string" ? (fields[key] as string) : "");
  const today = new Date();
  const day =
    plannedFor ??
    `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, "0")}-${String(today.getDate()).padStart(2, "0")}`;
  const header = [
    "---",
    `title: ${JSON.stringify(text("title"))}`,
    `description: ${JSON.stringify(text("summary"))}`,
    `pubDate: ${day}`,
    `tags: [${subject ? JSON.stringify(subject) : ""}]`,
    "---",
  ].join("\n");
  return (
    <details className="pp-fold pp-private">
      <summary>Not shown to readers: the file header</summary>
      <div className="pp-fold-body">
        <pre className="pp-header">{header}</pre>
        <p className="hint">
          Made from the title, the summary, the planned day (or the day the file is written) and the Subject.
        </p>
      </div>
    </details>
  );
}

// What the Model was told when it drafted, each with where to change it.
function ModelWasTold({ data }: { data: PiecePageData }) {
  const { told, format, channel } = data;
  return (
    <details className="pp-told">
      <summary>What the Model was told</summary>
      <div className="pp-told-body">
        <section>
          <h3 className="pp-told-title">The Adaptation rules for the {format.name}</h3>
          <p className="pp-told-text">{told.rules}</p>
          <Link to={`/channels/${channel.key}`}>Change them on the {channel.name} page</Link>
        </section>
        <section>
          <h3 className="pp-told-title">Your Voice guide</h3>
          {told.voice_guide.trim() ? (
            <p className="pp-told-text">{told.voice_guide}</p>
          ) : (
            <p className="hint">None yet, so drafts are written plainly.</p>
          )}
          <Link to="/settings#voice-guide">Change it in Settings</Link>
        </section>
        <section>
          <h3 className="pp-told-title">Lessons switched on for {channel.name}</h3>
          {told.lessons.length > 0 ? (
            <ul className="pp-told-list">
              {told.lessons.map((lesson) => (
                <li key={lesson}>{lesson}</li>
              ))}
            </ul>
          ) : (
            <p className="hint">None switched on.</p>
          )}
          <Link to="/settings#lessons">Change them in Settings</Link>
        </section>
        <p className="hint">With the Core text and earlier Pieces you approved, as they are now.</p>
      </div>
    </details>
  );
}

// ── Approved: Hand-off ───────────────────────────────────────────────────────────────

function Handoff({ data, onChanged }: { data: PiecePageData; onChanged: () => void }) {
  const { piece, format, preview_name: name, blog_folder: blogFolder } = data;
  const [url, setUrl] = useState("");
  const [busy, setBusy] = useState<"writing" | "publishing" | "back" | null>(null);
  const [written, setWritten] = useState<string | null>(piece.exported_to);
  const [error, setError] = useState<ApiError | null>(null);
  const isBlog = piece.format === "blog_post";

  const run = async (kind: "writing" | "publishing" | "back", work: () => Promise<void>) => {
    setBusy(kind);
    setError(null);
    try {
      await work();
    } catch (caught) {
      setError(asApiError(caught));
    } finally {
      setBusy(null);
    }
  };

  const publish = (event: FormEvent) => {
    event.preventDefault();
    void run("publishing", async () => {
      await publishPiece(piece.id, url);
      onChanged();
    });
  };

  // Each part to copy, a thread's posts one by one; a time is shown, not copied.
  const copies: { label: string; text: string; copy: boolean }[] = [];
  for (const part of format.parts) {
    const value = piece.fields[part.key];
    if (part.kind === "posts") {
      (Array.isArray(value) ? value : [])
        .filter((post) => post.trim())
        .forEach((post, index) => copies.push({ label: `Post ${index + 1}`, text: post, copy: true }));
    } else if (typeof value === "string" && value.trim()) {
      const isTime = part.kind === "datetime";
      copies.push({ label: part.name, text: isTime ? formatWhen(value) : value.trim(), copy: !isTime });
    }
  }
  const single = copies.length === 1 && copies[0]!.copy;

  const main = (
    <div className="pp-work">
      <p className="pp-hint">This is how it will look once posted.</p>
      <PreviewFrame format={format}>
        <div className="pp-preview-shown">
          <Preview format={format} fields={piece.fields} name={name} />
        </div>
      </PreviewFrame>
      <p className="pp-status">
        <span>Approved {when(piece.approved_at)}</span>
      </p>
    </div>
  );

  const panel = (
    <div className="pp-panel-stack">
      <p className="pp-done" role="status">
        Approved. {isBlog ? "Write the file, publish the site" : "Post it yourself"}, then say where it is.
      </p>
      {isBlog ? (
        <div className="pp-file">
          {blogFolder ? null : (
            <p className="hint">
              Choose the Blog post folder in <Link to="/settings#blog-folder">Settings</Link> first.
            </p>
          )}
          <button
            type="button"
            className="button pp-wide pp-primary"
            disabled={busy !== null}
            onClick={() =>
              void run("writing", async () => {
                const result = await exportPiece(piece.id);
                setWritten(result.path);
              })
            }
          >
            {written ? "Write the Markdown file again" : "Write the Markdown file"}
          </button>
          {written ? (
            <p className="save-state save-saved" role="status">
              Written to <code>{written}</code>
            </p>
          ) : null}
        </div>
      ) : single ? (
        <CopyButton
          text={copies[0]!.text}
          label={`Copy the ${format.parts[0]!.name.toLowerCase()}`}
          className="button pp-wide pp-primary"
          idle={`Copy the ${format.parts[0]!.name.toLowerCase()}`}
        />
      ) : (
        <ul className="pp-copies">
          {copies.map((item) => (
            <li key={item.label}>
              <span className="pp-copy-name">{item.label}</span>
              {item.copy ? (
                <CopyButton text={item.text} label={`Copy ${item.label.startsWith("Post") ? item.label.toLowerCase() : `the ${item.label.toLowerCase()}`}`} />
              ) : (
                <span className="hint">{item.text}</span>
              )}
            </li>
          ))}
        </ul>
      )}

      <form className="publish-form pp-publish" onSubmit={publish}>
        <label htmlFor={`url-${piece.id}`}>Where it is published</label>
        <input
          id={`url-${piece.id}`}
          type="url"
          inputMode="url"
          value={url}
          spellCheck={false}
          placeholder={PUBLISHED_HINT[piece.channel]}
          onChange={(event) => setUrl(event.target.value)}
          required
        />
        <button type="submit" className="button button-quiet pp-wide" disabled={busy !== null || !url.trim()}>
          Mark published
        </button>
        <p className="hint">Once it is live. The Piece then moves to the Archive.</p>
      </form>

      <button
        type="button"
        className="pp-quiet-button"
        disabled={busy !== null}
        onClick={() =>
          void run("back", async () => {
            await backToDraft(piece.id);
            onChanged();
          })
        }
      >
        Back to draft
      </button>
      <PlannedDay piece={piece} onChanged={onChanged} />
      <NextPieceLink queue={data.queue} />
      {error ? <ErrorNotice error={error} /> : null}
    </div>
  );

  return <PieceLayout main={main} panel={panel} />;
}

// Next Piece, in the Hand-off panel: one click on, without posting this one first.
function NextPieceLink({ queue }: { queue: PieceQueue }) {
  if (queue.next === null) {
    return null;
  }
  return (
    <Link className="pp-next-link" to={piecePath(queue.next)}>
      Next Piece: {queue.next.format_name}
    </Link>
  );
}

// ── Published ────────────────────────────────────────────────────────────────────────

function Published({ data, onChanged }: { data: PiecePageData; onChanged: () => void }) {
  const { piece, format, preview_name: name, queue, idea } = data;
  return (
    <PieceLayout
      main={
        <div className="pp-work">
          <PreviewFrame format={format}>
            <div className="pp-preview-shown">
              <Preview format={format} fields={piece.fields} name={name} />
            </div>
          </PreviewFrame>
          {piece.url ? (
            <p className="pp-status">
              <span>
                At{" "}
                <a href={piece.url} target="_blank" rel="noopener noreferrer">
                  {piece.url}
                </a>
              </span>
            </p>
          ) : null}
        </div>
      }
      panel={
        <div className="pp-panel-stack">
          <div className="notice notice-done pp-notice" role="status">
            <p>
              Published {when(piece.published_at)}. It is in the{" "}
              <Link to={`/archive#idea-${piece.idea_id}`}>Archive</Link>, with its numbers.
            </p>
          </div>
          <NextPieceOffer queue={queue} />
          {idea.status === "open" && idea.pieces_left === 0 ? (
            <div className="last-piece">
              <p>That was the last Piece of this Idea. If nothing more will come of it:</p>
              <CloseIdea ideaId={piece.idea_id} className="button button-quiet" onClosed={onChanged} />
            </div>
          ) : null}
        </div>
      }
    />
  );
}

// ── Shared parts ─────────────────────────────────────────────────────────────────────

function PartEditor({
  pieceId,
  part,
  format,
  value,
  readOnly,
  onChange,
  rewrite,
  onRewrite,
  onPick,
  onKeep,
}: {
  pieceId: number;
  part: Part;
  format: Format;
  value: string | string[] | undefined;
  readOnly: boolean;
  onChange: (value: string | string[]) => void;
  // This part's rewrite, when one was asked for: null while its versions are being written.
  rewrite: { post: number | null; options: string[] | null } | null;
  onRewrite: (post: number | null) => void;
  onPick: (text: string) => void;
  onKeep: () => void;
}) {
  const id = `piece-${pieceId}-${part.key}`;
  const text = typeof value === "string" ? value : "";
  // Parts a Model writes can be rewritten; a Blog post's text and a time cannot.
  const rewritable = part.by_model && part.kind !== "datetime";
  const rewriteFor = (post: number | null) =>
    rewrite !== null && rewrite.post === post ? (
      rewrite.options === null ? (
        <p className="hint" role="status">
          Writing three versions…
        </p>
      ) : (
        <RewriteChoices part={part} options={rewrite.options} onPick={onPick} onKeep={onKeep} />
      )
    ) : null;

  if (!part.by_model && part.kind === "text") {
    // A Blog post's text is the Core text itself; it is changed in the Content Workshop.
    const words = text.split(/\s+/).filter(Boolean).length;
    return (
      <details className="part part-fixed">
        <summary>
          <span className="part-name">{part.name}</span>{" "}
          <span className="hint">
            Your Core text, {words.toLocaleString()} words. Change it in the Content Workshop.
          </span>
        </summary>
        <div className="writing-block">{text}</div>
      </details>
    );
  }

  if (part.kind === "posts") {
    const posts = Array.isArray(value) ? value : [];
    const setPost = (index: number, post: string) => onChange(posts.map((p, i) => (i === index ? post : p)));
    const canAdd = !format.max_posts || posts.length < format.max_posts;
    return (
      <fieldset className="part part-posts">
        <legend className="part-name">{part.name}</legend>
        <ol className="posts">
          {posts.map((post, index) => {
            const postId = `${id}-${index}`;
            return (
              <li key={index} className="post">
                <div className="part-label">
                  <label htmlFor={postId}>Post {index + 1}</label>
                  <PartCounter part={part} value={post} id={`${postId}-count`} />
                </div>
                <textarea
                  id={postId}
                  className="writing-field"
                  rows={3}
                  value={post}
                  readOnly={readOnly}
                  aria-describedby={`${postId}-count`}
                  onChange={(event) => setPost(index, event.target.value)}
                />
                <div className="post-actions">
                  <button
                    type="button"
                    className="link-button"
                    disabled={readOnly || !post.trim()}
                    onClick={() => onRewrite(index)}
                  >
                    Rewrite this post
                  </button>
                  <button
                    type="button"
                    className="link-button"
                    disabled={readOnly}
                    onClick={() => onChange([...posts.slice(0, index + 1), "", ...posts.slice(index + 1)])}
                  >
                    Add a post after this one
                  </button>
                  {posts.length > 1 ? (
                    <button
                      type="button"
                      className="link-button"
                      disabled={readOnly}
                      onClick={() => onChange(posts.filter((_, i) => i !== index))}
                    >
                      Remove post {index + 1}
                    </button>
                  ) : null}
                </div>
                {rewriteFor(index)}
              </li>
            );
          })}
        </ol>
        {posts.length === 0 && canAdd ? (
          <button type="button" className="button button-small button-quiet" onClick={() => onChange([""])}>
            Add a post
          </button>
        ) : null}
      </fieldset>
    );
  }

  if (part.kind === "datetime") {
    return (
      <div className="part">
        <div className="part-label">
          <label htmlFor={id} className="part-name">
            {part.name}
          </label>
          <span className="hint">{part.required ? "" : "Optional"}</span>
        </div>
        <input
          id={id}
          type="datetime-local"
          className="part-when"
          value={text}
          readOnly={readOnly}
          onChange={(event) => onChange(event.target.value)}
        />
      </div>
    );
  }

  return (
    <div className="part">
      <div className="part-label">
        <label htmlFor={id} className="part-name">
          {part.name}
        </label>
        <PartCounter part={part} value={text} id={`${id}-count`} />
      </div>
      {part.kind === "line" ? (
        <input
          id={id}
          className="writing-field"
          value={text}
          readOnly={readOnly}
          aria-describedby={part.limit === null ? undefined : `${id}-count`}
          onChange={(event) => onChange(event.target.value)}
        />
      ) : (
        <textarea
          id={id}
          className="writing-field"
          rows={4}
          value={text}
          readOnly={readOnly}
          aria-describedby={part.limit === null ? undefined : `${id}-count`}
          onChange={(event) => onChange(event.target.value)}
        />
      )}
      {rewritable ? (
        <div className="post-actions">
          <button type="button" className="link-button" disabled={readOnly} onClick={() => onRewrite(null)}>
            Rewrite this part
          </button>
        </div>
      ) : null}
      {rewriteFor(null)}
    </div>
  );
}


// Three new versions of one part: one replaces the Author's when chosen, or none does.
function RewriteChoices({
  part,
  options,
  words,
  measure = (option) => option,
  onPick,
  onKeep,
}: {
  part: Part;
  options: string[];
  // For selected words: the words the versions replace.
  words?: string;
  // The part as it would be with a version in place, for its counter.
  measure?: (option: string) => string;
  onPick: (text: string) => void;
  onKeep: () => void;
}) {
  const label = words ? "New versions of the selected words" : `New versions of the ${part.name.toLowerCase()}`;
  return (
    <div className="rewrite-choices" role="group" aria-label={label}>
      <p className="hint">
        {words ? (
          <>
            For <q>{words.length > 80 ? `${words.slice(0, 80).trimEnd()}…` : words}</q>: pick one to put in their place,
            or keep yours.
          </>
        ) : (
          "Pick one to replace yours, or keep yours. You can still edit it afterwards."
        )}
      </p>
      <ol>
        {options.map((option, index) => (
          <li key={index} className="rewrite-option">
            <p>{option}</p>
            <div className="rewrite-option-foot">
              <PartCounter part={part} value={measure(option)} id={`option-${part.key}-${index}`} />
              <button type="button" className="button button-small" onClick={() => onPick(option)}>
                Use this
              </button>
            </div>
          </li>
        ))}
      </ol>
      <button type="button" className="button button-small button-quiet" onClick={onKeep}>
        Keep mine
      </button>
    </div>
  );
}


function Withdraw({ piece, disabled, onWithdrawn }: { piece: Piece; disabled: boolean; onWithdrawn: () => void }) {
  const [asking, setAsking] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  if (!asking) {
    return (
      <button type="button" className="button button-quiet" disabled={disabled} onClick={() => setAsking(true)}>
        Withdraw
      </button>
    );
  }
  const withdraw = async () => {
    setBusy(true);
    setError(null);
    try {
      await withdrawPiece(piece.id);
      clearBackup(pieceBackupKey(piece.id));
      onWithdrawn();
    } catch (caught) {
      setError(asApiError(caught));
      setBusy(false);
    }
  };
  return (
    <span className="confirm-inline" role="group" aria-label="Withdraw this Piece?">
      <span>Withdraw it? The draft is deleted.</span>
      <button type="button" className="button button-small button-danger" disabled={busy} onClick={() => void withdraw()}>
        Withdraw it
      </button>
      <button type="button" className="button button-small button-quiet" disabled={busy} onClick={() => setAsking(false)}>
        Keep it
      </button>
      {error ? <span className="row-error">{error.message}</span> : null}
    </span>
  );
}


function CopyButton({
  text,
  label,
  idle = "Copy",
  className = "button button-small button-quiet copy-button",
}: {
  text: string;
  label: string;
  idle?: string;
  className?: string;
}) {
  const [state, setState] = useState<"idle" | "copied" | "failed">("idle");
  useEffect(() => {
    if (state === "idle") {
      return undefined;
    }
    const timer = window.setTimeout(() => setState("idle"), 2500);
    return () => window.clearTimeout(timer);
  }, [state]);
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text);
      setState("copied");
    } catch {
      setState("failed");
    }
  };
  return (
    <button type="button" className={className} onClick={() => void copy()} aria-label={label}>
      {state === "copied" ? "Copied" : state === "failed" ? "Select and copy by hand" : idle}
    </button>
  );
}


function formatWhen(value: string): string {
  const moment = new Date(value);
  return Number.isNaN(moment.getTime())
    ? value
    : moment.toLocaleString(undefined, { dateStyle: "full", timeStyle: "short" });
}


// Whether the draft reads as AI-written (docs/SPEC.md, section 6.3): read by the Judge
// after every draft, and again on request after the Author's edits.
function AiWritten({ piece, onChanged }: { piece: Piece; onChanged: () => void }) {
  const [busy, setBusy] = useState<"judge" | "opinion" | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const reading = piece.ai_written;
  const run = async (kind: "judge" | "opinion", work: () => Promise<unknown>) => {
    setBusy(kind);
    setError(null);
    try {
      await work();
      onChanged();
    } catch (caught) {
      setError(asApiError(caught));
    } finally {
      setBusy(null);
    }
  };
  const readAgain = (
    <button type="button" className="link-button" disabled={busy !== null} onClick={() => void run("judge", () => judgePiece(piece.id))}>
      {busy === "judge" ? "Reading…" : reading ? "Read it again" : "Read it now"}
    </button>
  );
  if (piece.ai_reading && busy === null) {
    return (
      <div className="ai-written">
        <p>
          Reads as AI-written: <span className="pp-pending">being read…</span>
        </p>
        <p className="hint">{AI_WRITTEN_LIMITS}</p>
      </div>
    );
  }
  return (
    <div className="ai-written">
      {reading && !reading.refused ? (
        <p>
          Reads as AI-written: <strong>{reading.percent}%</strong>{" "}
          <span className={reading.sure ? "verdict-sure" : "verdict-unsure"}>{reading.sure ? "sure" : "unsure"}</span>
          {reading.outdated ? <span className="hint"> Read before your edits.</span> : null} {readAgain}
          <button
            type="button"
            className="link-button"
            disabled={busy !== null}
            onClick={() => void run("opinion", () => askSecondOpinion(reading.verdict_id, "ai_written"))}
          >
            {busy === "opinion" ? "Asking…" : "Second opinion"}
          </button>
        </p>
      ) : (
        <p>
          Not read yet for whether it sounds AI-written. {readAgain}
        </p>
      )}
      {reading?.second_opinion ? (
        <p className="verdict-opinion">
          <span className="verdict-opinion-value">
            Second opinion: {opinionValue(reading.second_opinion, true)}
          </span>{" "}
          {reading.second_opinion.reason}
        </p>
      ) : null}
      <p className="hint">{AI_WRITTEN_LIMITS}</p>
      {error ? <ErrorNotice error={error} /> : null}
    </div>
  );
}


function PlannedDay({ piece, onChanged }: { piece: Piece; onChanged: () => void }) {
  const [day, setDay] = useState(piece.planned_for ?? "");
  const [error, setError] = useState<ApiError | null>(null);
  const change = async (value: string) => {
    setDay(value);
    setError(null);
    try {
      await planPiece(piece.id, value || null);
      onChanged();
    } catch (caught) {
      setError(asApiError(caught));
    }
  };
  const id = `planned-${piece.id}`;
  return (
    <span className="planned-day">
      <label htmlFor={id}>Planned for</label>
      <input id={id} type="date" value={day} onChange={(event) => void change(event.target.value)} />
      {error ? <span className="row-error">{error.message}</span> : null}
    </span>
  );
}
