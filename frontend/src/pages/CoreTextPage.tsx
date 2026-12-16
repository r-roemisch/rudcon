import { type KeyboardEvent, type RefObject, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router";

import { type ApiError, asApiError } from "../api";
import { ChatPanel } from "../components/ChatPanel";
import { CloseIdea } from "../components/CloseIdea";
import { ConfirmButton } from "../components/ConfirmButton";
import { CouncilPanel } from "../components/CouncilPanel";
import { ErrorNotice } from "../components/ErrorNotice";
import { JudgePanel } from "../components/JudgePanel";
import { ReloadFailed } from "../components/ReloadFailed";
import { SaveConflict, SaveStatus } from "../components/SaveStatus";
import type { Idea } from "../ideas";
import { readCriteria } from "../judge";
import { listSubjects, safeHref, sourceLabel } from "../knowledge";
import { draftPiece, type Piece, pieceBackupKey, piecePath, withdrawPiece } from "../pieces";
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
import { Loading } from "../components/Loading";

// One Idea in the Content Workshop, as a writing desk (docs/SPEC.md, section 4.9): a step
// strip; the Idea's title and its note in one line; the Core text at reading width, saved
// as it is typed; Finish; then one Channels list, where it is sent and where its Pieces
// stand. Chat, Council and Judge are tabs beside the text, closed until clicked; on a narrow
// screen the same tabs, with Text, choose what fills the screen.

const coreBackupKey = (ideaId: number) => `rudcon-core-text-${ideaId}`;

type Helper = "chat" | "council" | "judge";
const HELPERS: { key: Helper; tab: string; title: string }[] = [
  { key: "chat", tab: "Chat", title: "Chat" },
  { key: "council", tab: "Council", title: "The Council" },
  { key: "judge", tab: "Judge", title: "The Judge" },
];

// Below this width the text and a helper take turns on the screen (desk.css).
const NARROW = "(max-width: 71.99rem)";
const narrow = () => window.matchMedia?.(NARROW).matches ?? false;

// Whether the helper beside the text is shown wide: remembered in this browser. Storage may
// be blocked, and then the choice lasts as long as the page.
const WIDE_KEY = "rudcon-helper-wide";
function recall(key: string): string | null {
  try {
    return localStorage.getItem(key);
  } catch {
    return null;
  }
}
function remember(key: string, value: string): void {
  try {
    localStorage.setItem(key, value);
  } catch {
    // Storage is blocked: nothing to keep.
  }
}

export function CoreTextPage() {
  const { ideaId } = useParams();
  const id = Number(ideaId);
  const detail = useLoad(() => readCoreText(id), [id]);

  if (detail.state.status === "failed") {
    return (
      <article className="page page-read">
        <title>Content Workshop – Rudcon</title>
        <p className="back">
          <Link to="/workshop">Back to the Content Workshop</Link>
        </p>
        <ErrorNotice error={detail.state.error} onRetry={detail.reload} />
      </article>
    );
  }
  if (detail.state.status === "loading") {
    return <Loading />;
  }
  return (
    <>
      <ReloadFailed error={detail.state.reloadError} onRetry={detail.reload} />
      <Desk key={id} data={detail.state.data} onChanged={detail.reload} />
    </>
  );
}

function Desk({ data, onChanged }: { data: WorkshopDetail; onChanged: () => void }) {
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
  // Finishing the Core text runs the Judge on it (docs/SPEC.md, section 6.3).
  const [justFinished, setJustFinished] = useState(false);
  // The Pieces the last Send made here, so the first can be opened at once.
  const [justSent, setJustSent] = useState<Piece[]>([]);
  const [moreOpen, setMoreOpen] = useState(false);

  // The helper beside the text, or none. A helper opened once stays in the page while it is
  // closed, so a question half typed or an answer still coming is kept.
  const [panel, setPanel] = useState<Helper | null>(null);
  const [opened, setOpened] = useState<Set<Helper>>(new Set());
  const show = (helper: Helper | null) => {
    setPanel(helper);
    if (helper !== null && !opened.has(helper)) {
      setOpened(new Set([...opened, helper]));
    }
  };
  // The helper takes two fifths of the page, or with Wider more than half. The choice is
  // kept in this browser, for every Core text.
  const [wide, setWide] = useState(() => recall(WIDE_KEY) === "yes");
  const widen = (to: boolean) => {
    setWide(to);
    remember(WIDE_KEY, to ? "yes" : "no");
  };

  // Where the cursor is, and what is selected: for Insert, Tighten selection, and a chat
  // message the Author sends with the selected passage.
  const textarea = useRef<HTMLTextAreaElement>(null);
  const finishPlace = useRef<HTMLDivElement>(null);
  const channelsPlace = useRef<HTMLElement>(null);
  const piecesPlace = useRef<HTMLDivElement>(null);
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
      textarea.current?.focus({ preventScroll: true });
      textarea.current?.setSelectionRange(caret, caret);
    });
  };

  const onKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "s") {
      event.preventDefault();
      void editor.save();
    }
  };

  // The step strip: where the Core text stands, and each step's place on the page.
  const published = pieces.filter((piece) => piece.status === "published").length;
  const at =
    core.status === "in_work" ? 0 : pieces.length === 0 ? 1 : published === pieces.length ? 3 : 2;
  const goTo = (place: RefObject<HTMLElement | null>, focus = false) => {
    if (narrow()) {
      setPanel(null);
    }
    window.requestAnimationFrame(() => {
      const el = place.current;
      el?.scrollIntoView({ behavior: "smooth", block: focus ? "center" : "start" });
      if (focus && el instanceof HTMLTextAreaElement) {
        el.focus({ preventScroll: true });
      }
    });
  };
  const step = (index: number) => {
    if (index === 0) {
      goTo(textarea, true);
    } else if (index === 1) {
      show("judge");
    } else if (core.status === "in_work") {
      goTo(finishPlace);
    } else {
      goTo(index === 3 && pieces.length > 0 ? piecesPlace : channelsPlace);
    }
  };

  const title = HELPERS.find((helper) => helper.key === panel)?.title ?? "";
  return (
    <article className="desk" data-panel={panel ?? undefined} data-wide={wide ? "" : undefined}>
      <title>{`${idea.title} – Rudcon`}</title>
      <p className="back">
        <Link to="/workshop">Back to the Content Workshop</Link>
      </p>

      <div className="desk-bar">
        <StepStrip at={at} published={published} total={pieces.length} onStep={step} />
        <div className="desk-tabs" role="group" aria-label="Beside the text">
          <button
            type="button"
            className="desk-tab desk-tab-text"
            aria-pressed={panel === null}
            onClick={() => show(null)}
          >
            Text
          </button>
          {HELPERS.map((helper) => (
            <button
              key={helper.key}
              type="button"
              className="desk-tab"
              aria-pressed={panel === helper.key}
              aria-controls="desk-panel"
              onClick={() => show(panel === helper.key && !narrow() ? null : helper.key)}
            >
              {helper.tab}
            </button>
          ))}
        </div>
        <button
          type="button"
          className="desk-more-toggle"
          aria-expanded={moreOpen}
          aria-controls="desk-more"
          onClick={() => setMoreOpen(!moreOpen)}
        >
          More
        </button>
      </div>

      {moreOpen ? (
        <div className="desk-more" id="desk-more">
          {idea.status === "open" ? (
            <>
              <span className="hint">When nothing more will come of this Idea:</span>
              <CloseIdea
                ideaId={idea.id}
                saveFirst={() => editor.save()}
                className="button button-quiet"
                onClosed={() => navigate("/workshop")}
              />
            </>
          ) : (
            <span className="hint">
              This Idea is closed. Reopen it on <Link to="/ideas">Ideas</Link> to send it to more Channels.
            </span>
          )}
        </div>
      ) : null}

      <div className="desk-body">
        <section className="desk-text" aria-label="The Core text">
          <div className="desk-sheet">
            <p className="desk-facts">
              <span>{CORE_STATUS_LABELS[core.status]}</span>
              {subjectName ? <span>{subjectName}</span> : null}
              <span>{words === 1 ? "1 word" : `${words.toLocaleString()} words`}</span>
              <SaveStatus state={editor.state} />
            </p>
            <h1 className="desk-title">{idea.title}</h1>
            <IdeaNote idea={idea} subjectName={subjectName} />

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
              className="desk-editor"
              value={editor.value}
              spellCheck
              placeholder="Write the whole thought, as long or as short as it deserves. It saves itself."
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
                place={finishPlace}
                ideaId={idea.id}
                canFinish={editor.value.trim().length > 0}
                saveFirst={() => editor.save()}
                onFinished={() => {
                  setJustFinished(true);
                  show("judge");
                  onChanged();
                }}
              />
            ) : (
              <ChannelsList
                place={channelsPlace}
                piecesPlace={piecesPlace}
                idea={idea}
                channels={channels}
                pieces={pieces}
                lastSent={data.last_sent}
                justSent={justSent}
                saveFirst={() => editor.save()}
                onSent={(sent) => {
                  // The server drafts the new Pieces, several at a time, whether or not the
                  // Author stays here; the list shows them arriving.
                  const before = new Set(pieces.map((piece) => piece.id));
                  setJustSent(sent.pieces.filter((piece) => !before.has(piece.id)));
                  onChanged();
                }}
                onChanged={onChanged}
              />
            )}
          </div>
        </section>

        <div className="desk-panel" id="desk-panel" hidden={panel === null}>
          <div className="desk-panel-head">
            <h2 className="desk-panel-title">{title}</h2>
            <button type="button" className="desk-panel-close desk-panel-widen" aria-pressed={wide} onClick={() => widen(!wide)}>
              {wide ? "Narrower" : "Wider"}
            </button>
            <button type="button" className="desk-panel-close" onClick={() => show(null)}>
              Close
            </button>
          </div>
          {opened.has("chat") ? (
            <div className="desk-panel-body desk-panel-chat" hidden={panel !== "chat"}>
              <ChatPanel
                ideaId={idea.id}
                selection={selection}
                saveFirst={() => editor.save()}
                onInsert={insert}
                embedded
              />
            </div>
          ) : null}
          {opened.has("council") ? (
            <div className="desk-panel-body" hidden={panel !== "council"}>
              <CouncilPanel ideaId={idea.id} onInsert={insert} />
            </div>
          ) : null}
          {opened.has("judge") ? (
            <div className="desk-panel-body" hidden={panel !== "judge"}>
              {core.status === "finished" ? (
                <JudgePanel ideaId={idea.id} which="text" judgeNow={justFinished} compact foldCriteria />
              ) : (
                <JudgeWaiting />
              )}
            </div>
          ) : null}
        </div>
      </div>
    </article>
  );
}

// Write, Check, Send, Published: where the Core text stands. Each step is a button that
// goes to its place on the page.
function StepStrip({
  at,
  published,
  total,
  onStep,
}: {
  at: number;
  published: number;
  total: number;
  onStep: (index: number) => void;
}) {
  const steps = ["Write", "Check", "Send", total > 0 ? `Published ${published} of ${total}` : "Published"];
  return (
    <ol className="desk-steps" aria-label="Where this Core text stands">
      {steps.map((label, index) => (
        <li key={label} className="desk-step" data-done={index <= at ? "" : undefined}>
          <button
            type="button"
            className="desk-step-button"
            aria-current={index === at ? "step" : undefined}
            onClick={() => onStep(index)}
          >
            <span className="desk-step-dot" aria-hidden="true" />
            {label}
          </button>
        </li>
      ))}
    </ol>
  );
}

// The Idea's note in one grey line; a click opens the whole note, its links and its Subject.
function IdeaNote({ idea, subjectName }: { idea: Idea; subjectName: string }) {
  const [open, setOpen] = useState(false);
  const firstLine = idea.note.split("\n").find((line) => line.trim()) ?? "";
  const links = idea.links.length;
  const line = firstLine
    ? `Your note: ${firstLine}`
    : links > 0
      ? `No note; ${links === 1 ? "1 link" : `${links} links`} on the Idea`
      : "No note or links on this Idea";
  return (
    <div className="desk-note">
      <button
        type="button"
        className="desk-note-line"
        aria-expanded={open}
        aria-controls={`idea-brief-${idea.id}`}
        onClick={() => setOpen(!open)}
      >
        <span className="desk-note-text">{line}</span>
        <span className="desk-note-toggle">{open ? "Hide" : "Open"}</span>
      </button>
      {open ? (
        <div className="desk-note-body" id={`idea-brief-${idea.id}`}>
          {idea.note ? <p className="desk-note-full">{idea.note}</p> : null}
          {links > 0 ? (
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
          <p className="desk-note-subject">Subject: {subjectName || "No Subject"}</p>
        </div>
      ) : null}
    </div>
  );
}

function FinishBar({
  place,
  ideaId,
  canFinish,
  saveFirst,
  onFinished,
}: {
  place: RefObject<HTMLDivElement | null>;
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
    <div className="desk-finish" ref={place}>
      <button type="button" className="button desk-primary" disabled={busy || !canFinish} onClick={() => void finish()}>
        Finish the Core text
      </button>
      <p className="hint">The Judge reads it, then you choose the Channels. You can still change it afterwards.</p>
      {error ? <ErrorNotice error={error} /> : null}
    </div>
  );
}

// The Judge's tab before Finish: what it will read the text on.
function JudgeWaiting() {
  const criteria = useLoad(readCriteria, []);
  const page = criteria.state.status === "ready" ? criteria.state.data : null;
  const ticked = page ? page.text.filter((c) => page.ticked.text.includes(c.key)) : [];
  return (
    <div className="judge-waiting">
      <p>
        The Judge reads the text when you press <strong>Finish the Core text</strong>
        {ticked.length > 0 ? `, on ${ticked.length === 1 ? "1 Criterion" : `${ticked.length} Criteria`}:` : "."}
      </p>
      {ticked.length > 0 ? (
        <ul className="judge-waiting-list">
          {ticked.map((criterion) => (
            <li key={criterion.key}>{criterion.name}</li>
          ))}
        </ul>
      ) : null}
      <Link className="hint" to="/settings#criteria">
        Change the Criteria
      </Link>
    </div>
  );
}

// One list under the finished text: the Formats to send it to, ticked as last time, and one
// Send button; then each of its Pieces with where it stands.
function ChannelsList({
  place,
  piecesPlace,
  idea,
  channels,
  pieces,
  lastSent,
  justSent,
  saveFirst,
  onSent,
  onChanged,
}: {
  place: RefObject<HTMLElement | null>;
  piecesPlace: RefObject<HTMLDivElement | null>;
  idea: Idea;
  channels: ChannelInfo[];
  pieces: Piece[];
  lastSent: { channel: string; format: string }[];
  justSent: Piece[];
  saveFirst: () => Promise<boolean>;
  onSent: (detail: WorkshopDetail) => void;
  onChanged: () => void;
}) {
  // Once it has Pieces, sending to more Formats waits behind one button.
  const [more, setMore] = useState(false);
  const sending = idea.status === "open" && (pieces.length === 0 || more);
  const lead =
    idea.status !== "open"
      ? "The Idea is closed"
      : pieces.length === 0
        ? lastSent.length > 0
          ? "Ticked as you sent last time"
          : "Tick each Format to make a Piece in"
        : `${pieces.length === 1 ? "1 Piece" : `${pieces.length} Pieces`}, ${pieces.filter((p) => p.status === "published").length} published`;
  return (
    <section className="desk-channels" id="channels" aria-labelledby="channels-heading" ref={place}>
      <div className="desk-card-head">
        <h2 id="channels-heading" className="desk-card-title">
          Channels
        </h2>
        <span className="hint">{lead}</span>
      </div>

      {idea.status !== "open" ? (
        <p className="desk-closed">
          This Idea is closed, so its Core text goes to no more Channels. To send it again, reopen the Idea on{" "}
          <Link to="/ideas">Ideas</Link>.
        </p>
      ) : sending ? (
        <SendFormats
          ideaId={idea.id}
          channels={channels}
          pieces={pieces}
          ticked={pieces.length === 0 ? lastSent : []}
          saveFirst={saveFirst}
          onSent={(sent) => {
            setMore(false);
            onSent(sent);
          }}
        />
      ) : null}

      {justSent.length > 0 && !sending ? (
        <div className="desk-sent" role="status">
          <Link className="button desk-primary" to={piecePath(justSent[0]!)}>
            Open the first Piece
          </Link>
          <span className="hint">
            {justSent.length === 1 ? "Sent to 1 Format." : `Sent to ${justSent.length} Formats.`} A Model drafts each
            Piece in turn; you approve every one.
          </span>
        </div>
      ) : null}

      {pieces.length > 0 ? (
        <div className="desk-pieces-block" ref={piecesPlace}>
          <PiecesList pieces={pieces} onChanged={onChanged} />
        </div>
      ) : null}

      {idea.status === "open" && pieces.length > 0 && !more ? (
        <button type="button" className="desk-send-more" onClick={() => setMore(true)}>
          Send to more Formats
        </button>
      ) : null}
    </section>
  );
}

function SendFormats({
  ideaId,
  channels,
  pieces,
  ticked,
  saveFirst,
  onSent,
}: {
  ideaId: number;
  channels: ChannelInfo[];
  pieces: Piece[];
  ticked: { channel: string; format: string }[];
  saveFirst: () => Promise<boolean>;
  onSent: (detail: WorkshopDetail) => void;
}) {
  // The Formats come ticked as they were sent last time (docs/SPEC.md, section 4.9).
  const [chosen, setChosen] = useState<Set<string>>(
    () => new Set(ticked.map((target) => `${target.channel}:${target.format}`)),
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
        onSent(await sendToChannels(ideaId, targets));
      }
    } catch (caught) {
      setError(asApiError(caught));
    } finally {
      setBusy(false);
    }
  };
  const count = chosen.size;
  return (
    <div className="desk-send">
      <fieldset className="desk-formats">
        <legend className="visually-hidden">Formats to send the Core text to</legend>
        {channels.flatMap((channel) =>
          channel.formats.map((format) => {
            const key = `${channel.key}:${format.key}`;
            const made = pieces.filter((p) => p.channel === channel.key && p.format === format.key).length;
            return (
              <label key={key} className="desk-format" data-channel={channel.key}>
                <input type="checkbox" checked={chosen.has(key)} onChange={() => toggle(key)} />
                <span className="channel-dot" aria-hidden="true" />
                <span className="desk-format-name">{format.name}</span>
                <span className="desk-format-channel">
                  {channel.name}
                  {made > 0 ? `, ${made} made already` : ""}
                </span>
              </label>
            );
          }),
        )}
      </fieldset>
      <div className="desk-send-row">
        <button type="button" className="button desk-primary" disabled={busy || count === 0} onClick={() => void send()}>
          {count === 0 ? "Send" : count === 1 ? "Send to 1 Format" : `Send to ${count} Formats`}
        </button>
        <span className="hint">A Model drafts each Piece. You approve every one.</span>
      </div>
      {error ? <ErrorNotice error={error} /> : null}
    </div>
  );
}

// Where a Piece stands, in a few words. A Piece just sent waits for its turn on the server
// and counts as being drafted until its draft is in (docs/SPEC.md, section 4.9).
function pieceState(piece: Piece, mine: boolean): { text: string; kind: string } {
  if (mine || piece.drafting) {
    return { text: "A Model is drafting it…", kind: "working" };
  }
  if (piece.status === "draft" && !piece.drafted) {
    return piece.draft_error
      ? { text: `Not drafted: ${piece.draft_error}`, kind: "failed" }
      : { text: "Waiting for its first draft", kind: "waiting" };
  }
  if (piece.status === "draft") {
    return { text: "Draft ready", kind: "ready" };
  }
  if (piece.status === "approved") {
    return { text: "Approved, waiting for Hand-off", kind: "ready" };
  }
  return { text: "Published", kind: "done" };
}

function PiecesList({ pieces, onChanged }: { pieces: Piece[]; onChanged: () => void }) {
  const [busyId, setBusyId] = useState<number | null>(null);
  // A Piece drafted by hand from this list, while its request runs.
  const [draftingId, setDraftingId] = useState<number | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  // Drafts made on the server after a Send, or asked for on another screen, show up here
  // as they are ready.
  usePoll(pieces.some((piece) => piece.drafting), onChanged);
  const draft = async (id: number) => {
    setDraftingId(id);
    setError(null);
    try {
      await draftPiece(id);
    } catch (caught) {
      const failed = asApiError(caught);
      if (failed.code !== "busy") {
        setError(failed); // asked for elsewhere already, it shows up when ready
      }
    } finally {
      setDraftingId(null);
      onChanged();
    }
  };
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
    <>
      <h3 className="desk-pieces-title">Its Pieces</h3>
      <ul className="desk-pieces">
        {pieces.map((piece) => {
          const waiting = piece.status === "draft" && !piece.drafted;
          const inLine = draftingId === piece.id || piece.drafting;
          const state = pieceState(piece, draftingId === piece.id);
          return (
            <li key={piece.id} className="desk-piece" data-channel={piece.channel}>
              <span className="channel-dot" aria-hidden="true" />
              <span className="desk-piece-name">
                {piece.format_name} <span className="desk-piece-channel">{piece.channel_name}</span>
              </span>
              <span className="desk-piece-state" data-kind={state.kind}>
                {state.text}
                {piece.older_than_core_text ? (
                  <span className="desk-piece-older">The Core text changed since; bring the changes in on its page.</span>
                ) : null}
              </span>
              <span className="desk-piece-actions">
                {waiting && !inLine ? (
                  <button
                    type="button"
                    className="button button-small button-quiet"
                    disabled={draftingId !== null}
                    onClick={() => void draft(piece.id)}
                  >
                    Draft it
                  </button>
                ) : null}
                {piece.status === "draft" && !inLine ? (
                  <ConfirmButton
                    label="Withdraw"
                    className="desk-piece-withdraw"
                    question={piece.drafted ? "Withdraw it? Its draft is deleted." : "Withdraw it?"}
                    confirm="Withdraw it"
                    disabled={busyId === piece.id}
                    onConfirm={() => void withdraw(piece.id)}
                  />
                ) : null}
                {piece.status === "published" ? (
                  <Link className="desk-piece-open" to={`/archive#idea-${piece.idea_id}`}>
                    Open in the Archive
                  </Link>
                ) : (
                  <Link className="desk-piece-open" to={piecePath(piece)}>
                    Open
                  </Link>
                )}
              </span>
            </li>
          );
        })}
      </ul>
      {error ? <ErrorNotice error={error} /> : null}
    </>
  );
}
