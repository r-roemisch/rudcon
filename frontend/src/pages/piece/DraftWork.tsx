import { useState } from "react";

import { ErrorNotice } from "../../components/ErrorNotice";
import { EditablePreview, type PreviewEditing } from "../../components/Preview";
import { SaveConflict, SaveStatus } from "../../components/SaveStatus";
import { Thumbs } from "../../components/Thumbs";
import { type Part, type PiecePageData, readPiece } from "../../pieces";
import { clearBackup } from "../../useAutosave";
import { AiWritten } from "./AiWritten";
import { FileHeader } from "./FileHeader";
import { ModelWasTold } from "./ModelWasTold";
import { PartEditor } from "./PartEditor";
import { PieceLayout, PreviewFrame } from "./PieceLayout";
import { PlannedDay } from "./PlannedDay";
import { RewriteChoices } from "./RewriteChoices";
import { SelectionBar } from "./SelectionBar";
import { useDraftWork } from "./useDraftWork";
import { Versions } from "./Versions";
import { Withdraw } from "./Withdraw";

// A draft: typed into in the Preview or in Fields, redrafted and approved from the panel beside it.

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

export function DraftWork({
  data,
  onChanged,
  onWithdrawn,
}: {
  data: PiecePageData;
  onChanged: () => void;
  onWithdrawn: () => void;
}) {
  const { piece, format, preview_name: name } = data;
  const {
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
  } = useDraftWork(data, onChanged);
  const [view, setView] = useState<"preview" | "fields">("preview");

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
