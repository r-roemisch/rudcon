import { type KeyboardEvent, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router";

import { type ApiError, asApiError } from "../api";
import { ChatPanel } from "../components/ChatPanel";
import { CloseIdea } from "../components/CloseIdea";
import { CouncilPanel } from "../components/CouncilPanel";
import { ConfirmButton } from "../components/ConfirmButton";
import { ErrorNotice } from "../components/ErrorNotice";
import { ReloadFailed } from "../components/ReloadFailed";
import { JudgePanel } from "../components/JudgePanel";
import { SaveConflict, SaveStatus } from "../components/SaveStatus";
import { listSubjects, safeHref, sourceLabel } from "../knowledge";
import { draftPiece, PIECE_STATUS, type Piece, pieceBackupKey, piecePath, withdrawPiece } from "../pieces";
import { clearBackup, readBackup, sendOnLeave, useAutosave } from "../useAutosave";
import { useLoad } from "../useLoad";
import { usePoll } from "../usePoll";
import {
  CORE_STATUS_LABELS,
  type ChannelInfo,
  finishCoreText,
  readCoreText,
  saveCoreText,
  sendToChannels,
  type WorkshopDetail,
} from "../workshop";

// One Idea in the Content Workshop: its Core text, written by the Author and saved as it is
// typed; Finish; sending it to Channels, which drafts each new Piece in turn; and where each
// of its Pieces stands.

const coreBackupKey = (ideaId: number) => `rudcon-core-text-${ideaId}`;

export function CoreTextPage() {
  const { ideaId } = useParams();
  const id = Number(ideaId);
  const detail = useLoad(() => readCoreText(id), [id]);

  if (detail.state.status === "failed") {
    return (
      <article>
        <title>Content Workshop – Rudcon</title>
        <p className="back">
          <Link to="/workshop">Back to the Content Workshop</Link>
        </p>
        <ErrorNotice error={detail.state.error} onRetry={detail.reload} />
      </article>
    );
  }
  if (detail.state.status === "loading") {
    return <p className="quiet">Loading…</p>;
  }
  return (
    <>
      <ReloadFailed error={detail.state.reloadError} onRetry={detail.reload} />
      <Workbench key={id} data={detail.state.data} onChanged={detail.reload} />
    </>
  );
}

function Workbench({ data, onChanged }: { data: WorkshopDetail; onChanged: () => void }) {
  const { idea, core, pieces, channels } = data;
  const navigate = useNavigate();
  const subjects = useLoad(listSubjects, []);
  const subjectName =
    idea.subject_id === null
      ? "No Subject"
      : subjects.state.status === "ready"
        ? subjects.state.data.find((s) => s.id === idea.subject_id)?.name ?? ""
        : "";
  const backupKey = coreBackupKey(idea.id);
  const [words, setWords] = useState(core.words);
  const editor = useAutosave({
    backupKey,
    initial: core.text,
    revision: core.revision,
    send: (text: string, base: number) => saveCoreText(idea.id, text, base),
    sendOnLeave: (text: string, base: number) =>
      sendOnLeave(`/api/ideas/${idea.id}/core-text`, { text, base_revision: base }),
    onSaved: (result) => setWords(result.words),
  });
  const [backup, setBackup] = useState(() => {
    const found = readBackup<string>(backupKey);
    return found && found.value !== core.text ? found : null;
  });
  const drafting = useDrafting(onChanged);
  // Finishing the Core text runs the Judge on it (docs/SPEC.md, section 6.3).
  const [justFinished, setJustFinished] = useState(false);
  // The Pieces the last Send made here, so the first can be opened at once.
  const [justSent, setJustSent] = useState<Piece[]>([]);

  // Where the cursor is, and what is selected: for Insert, Tighten selection, and a chat
  // message the Author sends with the selected passage.
  const textarea = useRef<HTMLTextAreaElement>(null);
  const [range, setRange] = useState<{ start: number; end: number } | null>(null);
  const selection = range && range.end > range.start ? editor.value.slice(range.start, range.end) : "";
  const track = () => {
    const el = textarea.current;
    if (el) {
      setRange({ start: el.selectionStart, end: el.selectionEnd });
    }
  };
  const insert = (text: string) => {
    const value = editor.value;
    let next: string;
    let caret: number;
    if (range) {
      // At the cursor, or after the selected passage: inserting never replaces the Author's
      // words, even a passage selected long ago and no longer shown as selected.
      const at = Math.min(range.end, value.length);
      next = value.slice(0, at) + text + value.slice(at);
      caret = at + text.length;
    } else {
      // No place chosen yet: the passage goes at the end.
      const gap = value.trim() ? "\n\n" : "";
      next = value.replace(/\s+$/, "") + gap + text;
      caret = next.length;
    }
    editor.change(next);
    setRange({ start: caret, end: caret });
    window.requestAnimationFrame(() => {
      textarea.current?.focus();
      textarea.current?.setSelectionRange(caret, caret);
    });
  };

  const onKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "s") {
      event.preventDefault();
      void editor.save();
    }
  };

  return (
    <article className="workbench">
      <title>{`${idea.title} – Rudcon`}</title>
      <p className="back">
        <Link to="/workshop">Back to the Content Workshop</Link>
      </p>
      <h1 className="document-title">{idea.title}</h1>
      <p className="core-facts">
        <span className={`status-pill status-${core.status}`}>{CORE_STATUS_LABELS[core.status]}</span>
        {subjectName ? <span>{subjectName}</span> : null}
        <span>{words === 1 ? "1 word" : `${words.toLocaleString()} words`}</span>
        <SaveStatus state={editor.state} />
      </p>

      <div className="workbench-columns">
      <div className="workbench-main">
      {idea.note || idea.links.length > 0 ? (
        <details className="idea-brief">
          <summary>The Idea's note and links</summary>
          {idea.note ? <p className="idea-brief-note">{idea.note}</p> : null}
          {idea.links.length > 0 ? (
            <ul className="link-list">
              {idea.links.map((link) => {
                const href = safeHref(link.url);
                return (
                  <li key={link.url}>
                    {href ? (
                      <a href={href} target="_blank" rel="noopener noreferrer">
                        {link.title || sourceLabel({ url: link.url, filename: "" })}
                      </a>
                    ) : (
                      link.url
                    )}
                  </li>
                );
              })}
            </ul>
          ) : null}
        </details>
      ) : null}

      {backup ? (
        <div className="notice notice-warn" role="alert">
          <p>
            This browser kept text you wrote here that was not saved, from{" "}
            {new Date(backup.at).toLocaleString()}. It differs from the saved Core text.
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
              Restore it
            </button>
            <button
              type="button"
              className="button button-small button-quiet"
              onClick={() => {
                clearBackup(backupKey);
                setBackup(null);
              }}
            >
              Discard it
            </button>
          </div>
        </div>
      ) : null}

      {editor.state.kind === "conflict" ? (
        <SaveConflict
          message={editor.state.message}
          keep={async () => editor.keepMine((await readCoreText(idea.id)).core.revision)}
          loadLatest={async () => {
            const latest = await readCoreText(idea.id);
            editor.replace(latest.core.text, latest.core.revision);
            setWords(latest.core.words);
            onChanged();
          }}
        />
      ) : null}

      <label htmlFor="core-text" className="visually-hidden">
        Core text
      </label>
      <textarea
        id="core-text"
        className="core-editor"
        value={editor.value}
        spellCheck
        placeholder="Write the Core text: the whole thought, as long or as short as it deserves. Every Piece for every Channel is made from it."
        ref={textarea}
        onChange={(event) => {
          editor.change(event.target.value);
          track();
        }}
        onSelect={track}
        onMouseUp={track}
        onKeyUp={track}
        onKeyDown={onKeyDown}
      />

      {core.status === "in_work" ? (
        <FinishBar
          ideaId={idea.id}
          canFinish={editor.value.trim().length > 0}
          saveFirst={() => editor.save()}
          onFinished={() => {
            setJustFinished(true);
            onChanged();
          }}
        />
      ) : idea.status === "open" ? (
        <>
          <SendPanel
            ideaId={idea.id}
            channels={channels}
            lastSent={data.last_sent}
            saveFirst={() => editor.save()}
            onSent={(sent) => {
              const before = new Set(pieces.map((piece) => piece.id));
              const made = sent.pieces.filter((piece) => !before.has(piece.id));
              setJustSent(made);
              onChanged();
              void drafting.draftEach(made.map((piece) => piece.id));
            }}
          />
          {justSent.length > 0 ? (
            <div className="sent-next" role="status">
              <p>
                {justSent.length === 1 ? "Sent to 1 Format." : `Sent to ${justSent.length} Formats.`} A Model drafts each
                Piece in turn; you approve every one.
              </p>
              <Link className="button" to={piecePath(justSent[0]!)}>
                Open the first Piece
              </Link>
            </div>
          ) : null}
        </>
      ) : (
        <section className="send-panel" aria-labelledby="send-heading">
          <h2 id="send-heading" className="section-title">
            Send to Channels
          </h2>
          <p className="section-lead">
            This Idea is closed, so its Core text goes to no more Channels. To send it again, reopen the Idea on{" "}
            <Link to="/ideas">Ideas</Link>.
          </p>
        </section>
      )}

      {core.status === "finished" ? (
        <div className="section core-judge">
          <JudgePanel ideaId={idea.id} which="text" judgeNow={justFinished} />
        </div>
      ) : null}

      <div className="section">
        <CouncilPanel ideaId={idea.id} onInsert={insert} />
      </div>

      <PiecesList pieces={pieces} drafting={drafting} onChanged={onChanged} />
      {idea.status === "open" ? (
        <div className="section close-idea">
          <CloseIdea ideaId={idea.id} saveFirst={() => editor.save()} onClosed={() => navigate("/workshop")} />
          <span className="hint">When nothing more will come of this Idea.</span>
        </div>
      ) : null}
      </div>
      <ChatPanel ideaId={idea.id} selection={selection} saveFirst={() => editor.save()} onInsert={insert} />
      </div>

    </article>
  );
}

function FinishBar({
  ideaId,
  canFinish,
  saveFirst,
  onFinished,
}: {
  ideaId: number;
  canFinish: boolean;
  saveFirst: () => Promise<boolean>;
  onFinished: () => void;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const finish = async () => {
    setBusy(true);
    setError(null);
    try {
      if (await saveFirst()) {
        await finishCoreText(ideaId);
        onFinished();
      }
    } catch (caught) {
      setError(asApiError(caught));
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="finish-bar">
      <button type="button" className="button" disabled={busy || !canFinish} onClick={() => void finish()}>
        Finish the Core text
      </button>
      <p className="hint">
        When it says what you want it to say. You can still change it afterwards, and then send it to your
        Channels.
      </p>
      {error ? <ErrorNotice error={error} /> : null}
    </div>
  );
}

function SendPanel({
  ideaId,
  channels,
  lastSent,
  saveFirst,
  onSent,
}: {
  ideaId: number;
  channels: ChannelInfo[];
  lastSent: { channel: string; format: string }[];
  saveFirst: () => Promise<boolean>;
  onSent: (detail: WorkshopDetail) => void;
}) {
  // The Formats come ticked as they were sent last time (docs/SPEC.md, section 4.9).
  const [chosen, setChosen] = useState<Set<string>>(
    () => new Set(lastSent.map((target) => `${target.channel}:${target.format}`)),
  );
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const toggle = (key: string) => {
    const next = new Set(chosen);
    if (next.has(key)) {
      next.delete(key);
    } else {
      next.add(key);
    }
    setChosen(next);
  };
  const send = async () => {
    setBusy(true);
    setError(null);
    try {
      if (await saveFirst()) {
        const targets = [...chosen].map((key) => {
          const [channel, format] = key.split(":");
          return { channel: channel!, format: format! };
        });
        const sent = await sendToChannels(ideaId, targets);
        onSent(sent);
      }
    } catch (caught) {
      setError(asApiError(caught));
    } finally {
      setBusy(false);
    }
  };
  const count = chosen.size;
  return (
    <section className="send-panel" aria-labelledby="send-heading">
      <h2 id="send-heading" className="section-title">
        Send to Channels
      </h2>
      <p className="section-lead">
        Tick each Format to make a Piece in. A Model drafts each new Piece in turn; you fine-tune it on
        the Channel's page. Send the same Format again for a second Piece.
      </p>
      <div className="send-channels">
        {channels.map((channel) => (
          <fieldset key={channel.key} className="send-channel" data-channel={channel.key}>
            <legend>
              <span className="channel-dot" aria-hidden="true" />
              {channel.name}
            </legend>
            {channel.formats.map((format) => {
              const key = `${channel.key}:${format.key}`;
              return (
                <label key={key}>
                  <input type="checkbox" checked={chosen.has(key)} onChange={() => toggle(key)} />
                  {format.name}
                </label>
              );
            })}
          </fieldset>
        ))}
      </div>
      <div className="form-actions">
        <button type="button" className="button" disabled={busy || count === 0} onClick={() => void send()}>
          {count === 0 ? "Send" : count === 1 ? "Send to 1 Format" : `Send to ${count} Formats`}
        </button>
      </div>
      {error ? <ErrorNotice error={error} /> : null}
    </section>
  );
}

// Drafts Pieces one after another, so the Author sees each arrive and a failure stops the
// line instead of repeating for every Piece.
function useDrafting(onDrafted: () => void) {
  const [current, setCurrent] = useState<number | null>(null);
  const [queued, setQueued] = useState<number[]>([]);
  const [failed, setFailed] = useState<{ id: number; error: ApiError } | null>(null);
  const draftEach = async (ids: number[]) => {
    setFailed(null);
    for (let index = 0; index < ids.length; index += 1) {
      const id = ids[index]!;
      setCurrent(id);
      setQueued(ids.slice(index + 1));
      try {
        await draftPiece(id);
        onDrafted();
      } catch (caught) {
        const error = asApiError(caught);
        if (error.code === "busy") {
          onDrafted(); // asked for on another screen already: it shows up when ready
          continue;
        }
        setFailed({ id, error });
        break;
      }
    }
    setCurrent(null);
    setQueued([]);
  };
  return { current, queued, failed, busy: current !== null, draftEach };
}

type Drafting = ReturnType<typeof useDrafting>;

function pieceState(piece: Piece, drafting: Drafting): string {
  if (drafting.current === piece.id || piece.drafting) {
    return "A Model is drafting it…";
  }
  if (drafting.queued.includes(piece.id)) {
    return "Drafted next";
  }
  if (piece.status === "draft" && !piece.drafted) {
    return "Waiting for its first draft";
  }
  return PIECE_STATUS[piece.status];
}

function PiecesList({
  pieces,
  drafting,
  onChanged,
}: {
  pieces: Piece[];
  drafting: Drafting;
  onChanged: () => void;
}) {
  const [busyId, setBusyId] = useState<number | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  // A draft asked for on a Channel page shows up here when it is ready.
  usePoll(!drafting.busy && pieces.some((piece) => piece.drafting), onChanged);
  if (pieces.length === 0) {
    return null;
  }
  const withdraw = async (id: number) => {
    setBusyId(id);
    setError(null);
    try {
      await withdrawPiece(id);
      clearBackup(pieceBackupKey(id));
      onChanged();
    } catch (caught) {
      setError(asApiError(caught));
    } finally {
      setBusyId(null);
    }
  };
  return (
    <section className="section" aria-labelledby="pieces-heading">
      <h2 id="pieces-heading" className="section-title">
        Where its Pieces stand
      </h2>
      <ul className="piece-list">
        {pieces.map((piece) => {
          const waiting = piece.status === "draft" && !piece.drafted;
          const inLine = drafting.current === piece.id || drafting.queued.includes(piece.id) || piece.drafting;
          return (
            <li key={piece.id} className="piece-row" data-channel={piece.channel}>
              <span className="channel-dot" aria-hidden="true" />
              <span className="piece-name">
                {piece.channel_name}, {piece.format_name}
              </span>
              <span className="piece-state">
                {pieceState(piece, drafting)}
                {piece.older_than_core_text ? (
                  <span className="piece-older"> The Core text changed since; bring the changes in on its Channel page.</span>
                ) : null}
              </span>
              {waiting && !inLine ? (
                <button
                  type="button"
                  className="button button-small"
                  disabled={drafting.busy}
                  onClick={() => void drafting.draftEach([piece.id])}
                >
                  Draft it
                </button>
              ) : null}
              {piece.status === "published" ? (
                <Link className="button button-small button-quiet" to={`/archive#idea-${piece.idea_id}`}>
                  Open in the Archive
                </Link>
              ) : piece.drafted ? (
                <Link className="button button-small button-quiet" to={piecePath(piece)}>
                  Open on {piece.channel_name}
                </Link>
              ) : null}
              {piece.status === "draft" && !inLine ? (
                <ConfirmButton
                  label="Withdraw"
                  question={piece.drafted ? "Withdraw it? Its draft is deleted." : "Withdraw it?"}
                  confirm="Withdraw it"
                  disabled={busyId === piece.id}
                  onConfirm={() => void withdraw(piece.id)}
                />
              ) : null}
            </li>
          );
        })}
      </ul>
      {drafting.failed ? <ErrorNotice error={drafting.failed.error} /> : null}
      {error ? <ErrorNotice error={error} /> : null}
    </section>
  );
}
