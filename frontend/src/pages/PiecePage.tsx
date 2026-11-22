import { type FormEvent, Fragment, type KeyboardEvent, type ReactNode, useEffect, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router";

import { type ApiError, asApiError } from "../api";
import { CloseIdea } from "../components/CloseIdea";
import { ErrorNotice } from "../components/ErrorNotice";
import { More } from "../components/More";
import { NextPieceOffer, PieceQueueNav } from "../components/NextPiece";
import { Preview } from "../components/Preview";
import { ReloadFailed } from "../components/ReloadFailed";
import { SaveConflict, SaveStatus } from "../components/SaveStatus";
import { Thumbs } from "../components/Thumbs";
import { AI_WRITTEN_LIMITS, askSecondOpinion, opinionValue } from "../judge";
import {
  approvePiece,
  backToDraft,
  bringBackOtherVersion,
  count,
  draftPiece,
  exportPiece,
  type Fields,
  type Format,
  judgePiece,
  type Part,
  partOptions,
  type Piece,
  pieceBackupKey,
  planPiece,
  problems,
  publishPiece,
  readPiece,
  readPiecePage,
  savePiece,
  withdrawPiece,
  writeMyself,
} from "../pieces";
import type { Screen } from "../screens";
import { clearBackup, readBackup, sendOnLeave, useAutosave } from "../useAutosave";
import { useLoad } from "../useLoad";
import { usePoll } from "../usePoll";

// A Piece's own page (docs/SPEC.md, section 4.4): its parts on the left, to work on,
// approve and hand off; its Preview on the right, in view while the page scrolls. On a
// narrow screen a switch shows one or the other.

export function PiecePage({ screen }: { screen: Screen }) {
  const id = Number(useParams().pieceId);
  const page = useLoad(() => readPiecePage(id), [id]);
  const navigate = useNavigate();
  const ready = page.state.status === "ready";
  // A draft asked for elsewhere, such as in the Content Workshop, shows up when it is ready.
  usePoll(ready && page.state.status === "ready" && page.state.data.piece.drafting, page.reload);

  let body;
  if (page.state.status === "failed") {
    body = <ErrorNotice error={page.state.error} onRetry={page.reload} />;
  } else if (page.state.status === "loading") {
    body = <p className="quiet">Loading…</p>;
  } else {
    const { piece, format, channel, preview_name: name, blog_folder: blogFolder, queue, idea } = page.state.data;
    const toChannel = () => navigate(screen.path);
    let work;
    if (piece.status === "published") {
      work = (
        <PieceColumns
          main={
            <div className="published-panel">
              <div className="notice notice-done" role="status">
                <p>
                  Published {when(piece.published_at)}. It is in the{" "}
                  <Link to={`/archive#idea-${piece.idea_id}`}>Archive</Link>, with its numbers.
                </p>
              </div>
              <NextPieceOffer queue={queue} />
              {idea.status === "open" && idea.pieces_left === 0 ? (
                <div className="last-piece">
                  <p>That was the last Piece of this Idea. If nothing more will come of it:</p>
                  <CloseIdea ideaId={piece.idea_id} className="button button-quiet" onClosed={page.reload} />
                </div>
              ) : null}
            </div>
          }
          side={<Preview format={format} fields={piece.fields} name={name} />}
        />
      );
    } else if (!piece.drafted) {
      work = (
        <PieceStart
          piece={piece}
          voiceGuideSet={page.state.data.voice_guide_set}
          onChanged={page.reload}
          onWithdrawn={toChannel}
        />
      );
    } else if (piece.status === "draft") {
      work = (
        <DraftEditor piece={piece} format={format} name={name} onChanged={page.reload} onWithdrawn={toChannel} />
      );
    } else {
      work = <Handoff piece={piece} format={format} name={name} blogFolder={blogFolder} onChanged={page.reload} />;
    }
    body = (
      <>
        <ReloadFailed error={page.state.reloadError} onRetry={page.reload} />
        <title>{`${format.name}: ${piece.idea_title} – Rudcon`}</title>
        <header className="piece-page-head">
          <h1 className="document-title piece-page-title">
            <span className="channel-dot" aria-hidden="true" /> {format.name}
          </h1>
          <p className="piece-page-from">
            {channel.name}, from <Link to={`/workshop/${piece.idea_id}`}>{piece.idea_title}</Link>
          </p>
          <PieceQueueNav queue={queue} />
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

// The two columns: the work on the left, the Preview on the right. On a narrow screen a
// switch shows one at a time.
function PieceColumns({ main, side }: { main: ReactNode; side: ReactNode }) {
  const [view, setView] = useState<"edit" | "preview">("edit");
  return (
    <div className="piece-columns" data-view={view}>
      <fieldset className="segmented piece-view-switch">
        <legend className="visually-hidden">Show</legend>
        {(["edit", "preview"] as const).map((value) => (
          <label key={value}>
            <input type="radio" name="piece-view" checked={view === value} onChange={() => setView(value)} />
            <span>{value === "edit" ? "Edit" : "Preview"}</span>
          </label>
        ))}
      </fieldset>
      <div className="piece-main">{main}</div>
      <aside className="piece-side" aria-labelledby="preview-heading">
        <h2 id="preview-heading" className="piece-side-title">
          Preview
        </h2>
        {side}
      </aside>
    </div>
  );
}

const PUBLISHED_HINT: Record<string, string> = {
  website: "https://your-site.example/blog/…",
  x: "https://x.com/you/status/…",
  youtube: "https://youtube.com/shorts/…",
  linkedin: "https://www.linkedin.com/posts/…",
};

// ── Shared parts ──────────────────────────────────────────────────────────────────────

function when(iso: string | null): string {
  return iso ? new Date(iso).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" }) : "";
}

// Who wrote it, how often it was redrafted, whether it is saved, and the planned day.
function Facts({ children }: { children: ReactNode }) {
  return <p className="piece-card-facts">{children}</p>;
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

function Counter({ part, value, id }: { part: Part; value: string; id: string }) {
  if (part.limit === null) {
    return null;
  }
  const used = count(value, part.unit);
  const over = used > part.limit;
  const unit = part.unit === "words" ? " words" : "";
  return (
    <span id={id} className={`counter${over ? " counter-over" : ""}`}>
      {used.toLocaleString()} / {part.limit.toLocaleString()}
      {unit}
      {over ? <span className="visually-hidden"> — over the limit</span> : null}
    </span>
  );
}

// ── A draft: edited here, redrafted, approved ────────────────────────────────────────


function PieceStart({
  piece,
  voiceGuideSet,
  onChanged,
  onWithdrawn,
}: {
  piece: Piece;
  voiceGuideSet: boolean;
  onChanged: () => void;
  onWithdrawn: () => void;
}) {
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
    <PieceColumns
      main={
        <div className="piece-card" aria-busy={busy}>
          <Facts>
            <span>{piece.drafting || starting === "draft" ? "A Model is drafting it…" : "Not drafted yet"}</span>
          </Facts>
          {voiceGuideSet ? null : (
            <p className="quiet-note">
              No Voice guide yet, so a draft is written plainly. <Link to="/settings#voice-guide">Write one</Link>
            </p>
          )}
          <div className="form-actions">
            <button type="button" className="button" disabled={busy} onClick={() => void start("draft")}>
              Draft it
            </button>
            <button type="button" className="button button-quiet" disabled={busy} onClick={() => void start("write")}>
              Write it myself
            </button>
            <Withdraw piece={piece} disabled={busy} onWithdrawn={onWithdrawn} />
          </div>
          {error ? <ErrorNotice error={error} /> : null}
        </div>
      }
      side={<p className="pv-empty">The Preview shows here once the Piece is drafted or written.</p>}
    />
  );
}

function DraftEditor({
  piece,
  format,
  name,
  onChanged,
  onWithdrawn,
}: {
  piece: Piece;
  format: Format;
  name: string;
  onChanged: () => void;
  onWithdrawn: () => void;
}) {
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
  const [rewrite, setRewrite] = useState<{ part: string; post: number | null; options: string[] | null } | null>(
    null,
  );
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

  // The chosen version takes the part's place, and is saved like any edit.
  const pick = (text: string) => {
    if (rewrite === null) {
      return;
    }
    const current = editor.value[rewrite.part];
    if (rewrite.post !== null && Array.isArray(current)) {
      setPart(rewrite.part, current.map((post, index) => (index === rewrite.post ? text : post)));
    } else {
      setPart(rewrite.part, text);
    }
    setRewrite(null);
  };

  // The version a redraft replaced is kept; this swaps it back in, and the redraft is kept.
  const bringBack = async () => {
    setBusy("bringing back");
    setError(null);
    try {
      if (await editor.save()) {
        const swapped = await bringBackOtherVersion(piece.id);
        editor.replace(swapped.fields, swapped.revision);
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

  const locked = busy !== null || elsewhere;
  const main = (
    <div className="piece-card" aria-busy={busy === "redrafting" || elsewhere}>
      <Facts>
        {piece.drafted_by ? (
          <>
            <span>Drafted by {piece.drafted_by_name}</span>
            <Thumbs target="piece" targetId={piece.id} initial={piece.thumb} />
          </>
        ) : (
          <span>Written by you</span>
        )}
        {piece.redraft_notes.length > 0 ? (
          <span>{piece.redraft_notes.length === 1 ? "Redrafted once" : `Redrafted ${piece.redraft_notes.length} times`}</span>
        ) : null}
        <SaveStatus state={editor.state} />
        <PlannedDay piece={piece} onChanged={onChanged} />
      </Facts>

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

      <div className="piece-parts" onKeyDown={onKeyDown}>
        {format.parts.map((part) => (
          <PartEditor
            key={part.key}
            pieceId={piece.id}
            part={part}
            format={format}
            value={editor.value[part.key]}
            readOnly={locked}
            onChange={(value) => setPart(part.key, value)}
            rewrite={rewrite?.part === part.key ? rewrite : null}
            onRewrite={(post) => void askRewrite(part.key, post)}
            onPick={pick}
            onKeep={() => setRewrite(null)}
          />
        ))}
      </div>

      {format.quick.length > 0 ? (
        <div className="quick-redrafts" role="group" aria-labelledby={`quick-${piece.id}`}>
          <span id={`quick-${piece.id}`} className="part-name">
            Quick redraft
          </span>
          {format.quick.map((quick) => (
            <button
              key={quick.label}
              type="button"
              className="button button-small button-quiet"
              title={quick.note}
              disabled={locked}
              onClick={() => void redraftWith(quick.note, { quick: quick.label })}
            >
              {quickRunning === quick.label ? "Redrafting…" : quick.label}
            </button>
          ))}
        </div>
      ) : null}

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
      ) : null}

      <div className="piece-actions">
        <button
          type="button"
          className="button"
          disabled={locked || found.length > 0}
          onClick={() => void approve()}
        >
          Approve
        </button>
        {noteOpen ? null : (
          <button type="button" className="button button-quiet" disabled={locked} onClick={() => setNoteOpen(true)}>
            Redraft with a note
          </button>
        )}
        {piece.other_version ? (
          <button type="button" className="button button-quiet" disabled={locked} onClick={() => void bringBack()}>
            {piece.other_version === "before_redraft"
              ? "Bring back your version from before the redraft"
              : "Bring back the redraft"}
          </button>
        ) : null}
        <span className="piece-actions-end">
          <Withdraw piece={piece} disabled={locked} onWithdrawn={onWithdrawn} />
        </span>
      </div>
      {error ? <ErrorNotice error={error} /> : null}
    </div>
  );

  return (
    <PieceColumns
      main={main}
      side={
        <>
          <Preview format={format} fields={editor.value} name={name} />
          <div className="piece-status">
            <AiWritten piece={piece} onChanged={onChanged} />
            {found.length > 0 ? (
              <div className="piece-problems">
                <p>Before it can be approved:</p>
                <ul>
                  {found.map((problem) => (
                    <li key={problem}>{problem}</li>
                  ))}
                </ul>
              </div>
            ) : null}
          </div>
        </>
      }
    />
  );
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
      <More>
        <p className="hint">{AI_WRITTEN_LIMITS}</p>
      </More>
      {error ? <ErrorNotice error={error} /> : null}
    </div>
  );
}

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
                  <Counter part={part} value={post} id={`${postId}-count`} />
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
        <Counter part={part} value={text} id={`${id}-count`} />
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
  onPick,
  onKeep,
}: {
  part: Part;
  options: string[];
  onPick: (text: string) => void;
  onKeep: () => void;
}) {
  return (
    <div className="rewrite-choices" role="group" aria-label={`New versions of the ${part.name.toLowerCase()}`}>
      <p className="hint">Pick one to replace yours, or keep yours. You can still edit it afterwards.</p>
      <ol>
        {options.map((option, index) => (
          <li key={index} className="rewrite-option">
            <p>{option}</p>
            <div className="rewrite-option-foot">
              <Counter part={part} value={option} id={`option-${part.key}-${index}`} />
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

// ── Waiting for Hand-off: copy, post, record ─────────────────────────────────────────

function CopyButton({ text, label }: { text: string; label: string }) {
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
    <button type="button" className="button button-small button-quiet copy-button" onClick={() => void copy()} aria-label={label}>
      {state === "copied" ? "Copied" : state === "failed" ? "Select and copy by hand" : "Copy"}
    </button>
  );
}

function formatWhen(value: string): string {
  const moment = new Date(value);
  return Number.isNaN(moment.getTime())
    ? value
    : moment.toLocaleString(undefined, { dateStyle: "full", timeStyle: "short" });
}

function Handoff({
  piece,
  format,
  name,
  blogFolder,
  onChanged,
}: {
  piece: Piece;
  format: Format;
  name: string;
  blogFolder: string;
  onChanged: () => void;
}) {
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

  const main = (
    <div className="piece-card piece-card-waiting">
      <Facts>
        <span>Approved {when(piece.approved_at)}</span>
        <PlannedDay piece={piece} onChanged={onChanged} />
      </Facts>
      <p className="hint">
        {isBlog
          ? "Write the Markdown file into your website's folder, publish the site, then record the address."
          : `Copy each part, post it on ${piece.channel_name}, then record the address.`}
      </p>

      <div className="piece-parts">
        {format.parts.map((part) => {
          const value = piece.fields[part.key];
          if (part.kind === "posts") {
            const posts = (Array.isArray(value) ? value : []).filter((p) => p.trim());
            return (
              <div key={part.key} className="part">
                <span className="part-name">{part.name}</span>
                <ol className="posts">
                  {posts.map((post, index) => (
                    <li key={index} className="post">
                      <div className="part-label">
                        <span>Post {index + 1}</span>
                        <CopyButton text={post} label={`Copy post ${index + 1}`} />
                      </div>
                      <div className="writing-block">{post}</div>
                    </li>
                  ))}
                </ol>
              </div>
            );
          }
          const text = typeof value === "string" ? value.trim() : "";
          if (!text) {
            return null;
          }
          if (part.kind === "datetime") {
            return (
              <div key={part.key} className="part">
                <span className="part-name">{part.name}</span>
                <p className="part-when-text">{formatWhen(text)}</p>
              </div>
            );
          }
          const long = !part.by_model;
          return (
            <div key={part.key} className="part">
              <div className="part-label">
                <span className="part-name">{part.name}</span>
                {isBlog ? null : <CopyButton text={text} label={`Copy the ${part.name.toLowerCase()}`} />}
              </div>
              {long ? (
                <details className="part-fixed">
                  <summary className="hint">
                    Your Core text, {text.split(/\s+/).filter(Boolean).length.toLocaleString()} words
                  </summary>
                  <div className="writing-block">{text}</div>
                </details>
              ) : (
                <div className="writing-block">{text}</div>
              )}
            </div>
          );
        })}
      </div>

      {isBlog ? (
        <div className="handoff-file">
          {blogFolder ? null : (
            <p className="hint">
              Choose the Blog post folder in <Link to="/settings#blog-folder">Settings</Link> first.
            </p>
          )}
          <button
            type="button"
            className="button"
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
      ) : null}

      <form className="publish-form" onSubmit={publish}>
        <label htmlFor={`url-${piece.id}`}>Where it is published</label>
        <div className="publish-row">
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
          <button type="submit" className="button" disabled={busy !== null || !url.trim()}>
            Mark published
          </button>
        </div>
        <p className="hint">Once it is live. The Piece then moves to the Archive.</p>
      </form>

      <div className="piece-actions">
        <button
          type="button"
          className="button button-quiet"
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
      </div>
      {error ? <ErrorNotice error={error} /> : null}
    </div>
  );

  return <PieceColumns main={main} side={<Preview format={format} fields={piece.fields} name={name} />} />;
}

