import { type KeyboardEvent, useState } from "react";
import { Link, useParams } from "react-router";

import { type ApiError, asApiError } from "../api";
import { ErrorNotice } from "../components/ErrorNotice";
import { PlannedSteps } from "../components/PlannedSteps";
import { listSubjects, safeHref, sourceLabel } from "../knowledge";
import { WORKSHOP } from "../screens";
import { clearBackup, readBackup, type SaveState, useAutosave } from "../useAutosave";
import { useLoad } from "../useLoad";
import {
  CORE_STATUS_LABELS,
  type ChannelInfo,
  finishCoreText,
  type PieceView,
  readCoreText,
  sendToChannels,
  withdrawPiece,
  type WorkshopDetail,
} from "../workshop";

// One Idea in the Content Workshop: its Core text, written by the Author and saved as it is
// typed; Finish; sending it to Channels; and where each of its Pieces stands.

export function CoreTextPage() {
  const { ideaId } = useParams();
  const id = Number(ideaId);
  const detail = useLoad(() => readCoreText(id), [id]);
  // The editor is keyed by the loaded revision, so loading the latest text starts it afresh.
  const [loadCount, setLoadCount] = useState(0);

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
    <Workbench
      key={`${id}-${loadCount}`}
      data={detail.state.data}
      onReload={() => {
        detail.reload();
        setLoadCount((n) => n + 1);
      }}
      onChanged={detail.reload}
    />
  );
}

function Workbench({
  data,
  onReload,
  onChanged,
}: {
  data: WorkshopDetail;
  onReload: () => void;
  onChanged: () => void;
}) {
  const { idea, core, pieces, channels } = data;
  const subjects = useLoad(listSubjects, []);
  const subjectName =
    idea.subject_id === null
      ? "No Subject"
      : subjects.state.status === "ready"
        ? subjects.state.data.find((s) => s.id === idea.subject_id)?.name ?? ""
        : "";
  const editor = useAutosave(idea.id, core.text, core.revision);
  const [backup, setBackup] = useState(() => {
    const found = readBackup(idea.id);
    return found && found.text !== core.text ? found : null;
  });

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
        <span>{editor.words === 1 ? "1 word" : `${editor.words.toLocaleString()} words`}</span>
        <SaveStatus state={editor.state} />
      </p>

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
                editor.change(backup.text);
                setBackup(null);
              }}
            >
              Restore it
            </button>
            <button
              type="button"
              className="button button-small button-quiet"
              onClick={() => {
                clearBackup(idea.id);
                setBackup(null);
              }}
            >
              Discard it
            </button>
          </div>
        </div>
      ) : null}

      {editor.state.kind === "conflict" ? (
        <Conflict message={editor.state.message} ideaId={idea.id} keepMine={editor.keepMine} onLoadLatest={onReload} />
      ) : null}

      <label htmlFor="core-text" className="visually-hidden">
        Core text
      </label>
      <textarea
        id="core-text"
        className="core-editor"
        value={editor.text}
        spellCheck
        placeholder="Write the Core text: the whole thought, as long or as short as it deserves. Every Piece for every Channel is made from it."
        onChange={(event) => editor.change(event.target.value)}
        onKeyDown={onKeyDown}
      />

      {core.status === "in_work" ? (
        <FinishBar
          ideaId={idea.id}
          canFinish={editor.text.trim().length > 0}
          saveFirst={() => editor.save()}
          onFinished={onChanged}
        />
      ) : (
        <SendPanel ideaId={idea.id} channels={channels} saveFirst={() => editor.save()} onSent={onChanged} />
      )}

      <PiecesList pieces={pieces} onChanged={onChanged} />

      <PlannedSteps
        steps={[
          { step: 12, what: "The Judge assesses the Core text when you press Finish" },
          ...WORKSHOP.steps,
        ]}
      />
    </article>
  );
}

function SaveStatus({ state }: { state: SaveState }) {
  const text: Record<SaveState["kind"], string> = {
    saved: "Saved",
    unsaved: "Not saved yet",
    saving: "Saving…",
    failed: "Not saved",
    conflict: "Not saved",
  };
  return (
    <span className={`save-state save-${state.kind}`} role="status" aria-live="polite">
      {text[state.kind]}
      {state.kind === "failed" ? (
        <span className="save-reason">
          : {state.message} Your text is kept in this browser, and Rudcon tries again.
        </span>
      ) : null}
    </span>
  );
}

function Conflict({
  message,
  ideaId,
  keepMine,
  onLoadLatest,
}: {
  message: string;
  ideaId: number;
  keepMine: (latestRevision: number) => Promise<boolean>;
  onLoadLatest: () => void;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const keep = async () => {
    setBusy(true);
    try {
      const latest = await readCoreText(ideaId);
      await keepMine(latest.core.revision);
    } catch (caught) {
      setError(asApiError(caught));
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="notice notice-warn" role="alert">
      <p>{message}</p>
      <div className="notice-actions">
        <button type="button" className="button button-small" disabled={busy} onClick={() => void keep()}>
          Keep this version
        </button>
        <button
          type="button"
          className="button button-small button-quiet"
          disabled={busy}
          onClick={() => {
            clearBackup(ideaId);
            onLoadLatest();
          }}
        >
          Load the latest text instead
        </button>
      </div>
      {error ? <p className="row-error">{error.message}</p> : null}
    </div>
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
  saveFirst,
  onSent,
}: {
  ideaId: number;
  channels: ChannelInfo[];
  saveFirst: () => Promise<boolean>;
  onSent: () => void;
}) {
  const [chosen, setChosen] = useState<Set<string>>(new Set());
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
        await sendToChannels(ideaId, targets);
        setChosen(new Set());
        onSent();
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
        Tick each Format to make a Piece in. Send the same Format again for a second Piece.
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

const PIECE_STATUS: Record<PieceView["status"], string> = {
  draft: "Draft",
  approved: "Approved",
  published: "Published",
};

function PiecesList({ pieces, onChanged }: { pieces: PieceView[]; onChanged: () => void }) {
  const [busyId, setBusyId] = useState<number | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  if (pieces.length === 0) {
    return null;
  }
  const withdraw = async (id: number) => {
    setBusyId(id);
    setError(null);
    try {
      await withdrawPiece(id);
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
        {pieces.map((piece) => (
          <li key={piece.id} className="piece-row" data-channel={piece.channel}>
            <span className="channel-dot" aria-hidden="true" />
            <span className="piece-name">
              {piece.channel_name}, {piece.format_name}
            </span>
            <span className="piece-state">
              {piece.status === "draft" && !piece.drafted
                ? "Waiting for its first draft"
                : PIECE_STATUS[piece.status]}
              {piece.older_than_core_text ? (
                <span className="piece-older"> Made before the Core text last changed.</span>
              ) : null}
            </span>
            {piece.status === "draft" ? (
              <button
                type="button"
                className="button button-small button-quiet"
                disabled={busyId === piece.id}
                onClick={() => void withdraw(piece.id)}
              >
                Withdraw
              </button>
            ) : null}
          </li>
        ))}
      </ul>
      <p className="hint">Drafting Pieces, and fine-tuning them on each Channel's page, arrives in step 7.</p>
      {error ? <ErrorNotice error={error} /> : null}
    </section>
  );
}
