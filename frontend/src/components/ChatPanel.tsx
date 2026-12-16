import { type KeyboardEvent, type ReactNode, useEffect, useRef, useState } from "react";
import { Link } from "react-router";

import { type ApiError, asApiError } from "../api";
import {
  type ChatMessage,
  confirmSearch,
  type Conversation,
  discardAnswer,
  readChat,
  resumeAnswer,
  sendChat,
  SHORTCUTS,
  type Source,
} from "../chat";
import { safeHref } from "../knowledge";
import { usePoll } from "../usePoll";
import { ErrorNotice } from "./ErrorNotice";
import { KeepSource } from "./KeepSource";
import { Thumbs } from "./Thumbs";
import { Words } from "./Words";
import { Loading } from "./Loading";

// The chat beside the Core text (docs/SPEC.md, section 6.4). It reads the Idea, the Core
// text, the Voice guide and the Subjects, and uses the Tools switched on. It never changes
// the Core text: a passage it proposes gets an Insert button, and inserting is the Author's.
// An answer shows while it is written: the Tools it uses, one line each as they are used,
// and then its words as they come.

export function ChatPanel({
  ideaId,
  selection,
  saveFirst,
  onInsert,
  embedded = false,
}: {
  ideaId: number;
  selection: string;
  saveFirst: () => Promise<boolean>;
  onInsert: (text: string) => void;
  // In a panel that names it already: its own title is for screen readers only.
  embedded?: boolean;
}) {
  const panelClass = embedded ? "chat-panel chat-panel-embedded" : "chat-panel";
  const titleClass = embedded ? "chat-title visually-hidden" : "chat-title";
  const [data, setData] = useState<Conversation | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [text, setText] = useState("");
  const [model, setModel] = useState("");
  const [tools, setTools] = useState<Set<string>>(new Set());
  const [pending, setPending] = useState<string | null>(null);
  // Whether the next message goes with the passage selected in the Core text: only when the
  // Author ticks it, so a passage selected long ago never steers an unrelated question.
  const [attach, setAttach] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  // How many of this screen's own requests are on their way: a message, a confirmed
  // search, an answer resumed.
  const [acting, setActing] = useState(0);
  // What the conversation was last shown from: a request's own answer always counts, and
  // a look taken before it, or before a later look, is dropped when it comes in late.
  const settled = useRef(0);
  const looks = useRef({ asked: 0, shown: 0 });
  // Whether the chat's box is at its end, so that an answer being written keeps in view
  // only for an Author who has not scrolled back up.
  const atEnd = useRef(true);

  useEffect(() => {
    let current = true;
    readChat(ideaId).then(
      (loaded) => {
        if (!current) {
          return;
        }
        setData(loaded);
        setModel(loaded.default_model);
        setTools(new Set(loaded.tools.filter((t) => t.on).map((t) => t.key)));
      },
      (caught: unknown) => current && setError(asApiError(caught)),
    );
    return () => {
      current = false;
    };
  }, [ideaId]);

  // An answer being written is looked at a few times a second, so its steps and its words
  // show as they come: while this screen waits for the answer itself, and after a reload.
  const written = data?.messages.find((m) => m.status === "working");
  usePoll(
    Boolean(written) || acting > 0,
    () => {
      const before = settled.current;
      const mine = ++looks.current.asked;
      readChat(ideaId).then(
        (seen) => {
          if (settled.current === before && mine > looks.current.shown) {
            looks.current.shown = mine;
            setData(seen);
          }
        },
        () => undefined,
      );
    },
    400,
  );

  // The newest message comes into view inside the chat's own scrolling box. Where the chat
  // sits below the Core text and has no box of its own, nothing moves: the page stays put.
  useEffect(() => {
    const messages = box.current;
    if (messages && messages.scrollHeight > messages.clientHeight) {
      messages.scrollTop = messages.scrollHeight;
      atEnd.current = true;
    }
  }, [data?.messages.length, pending]);

  // An answer being written keeps its last line in view, unless the Author scrolled up.
  const soFar = (written?.partial.length ?? 0) + (written?.trail.length ?? 0);
  useEffect(() => {
    const messages = box.current;
    if (messages && atEnd.current && messages.scrollHeight > messages.clientHeight) {
      messages.scrollTop = messages.scrollHeight;
    }
  }, [soFar]);

  const run = async (work: () => Promise<Conversation>) => {
    setError(null);
    setActing((count) => count + 1);
    try {
      const answered = await work();
      settled.current += 1;
      setData(answered);
    } catch (caught) {
      settled.current += 1;
      setError(asApiError(caught));
    } finally {
      setActing((count) => count - 1);
    }
  };

  const send = async (message: string, withSelection = "") => {
    if (!message.trim() || pending !== null) {
      return;
    }
    setPending(message);
    setText("");
    setAttach(false);
    await saveFirst();
    await run(() => sendChat(ideaId, message, model, [...tools], withSelection));
    setPending(null);
  };

  const onKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if ((event.ctrlKey || event.metaKey) && event.key === "Enter") {
      event.preventDefault();
      void send(text, attach ? selection : "");
    }
  };

  if (!data) {
    return (
      <aside className={panelClass} aria-label="Chat">
        <h2 className={titleClass}>Chat</h2>
        {error ? <ErrorNotice error={error} /> : <Loading />}
      </aside>
    );
  }
  const busy = pending !== null || data.messages.some((m) => m.status === "working" || m.status === "waiting");
  const toggle = (key: string) => {
    const next = new Set(tools);
    if (next.has(key)) {
      next.delete(key);
    } else {
      next.add(key);
    }
    setTools(next);
  };

  return (
    <aside className={panelClass} aria-label="Chat">
      <div className="chat-head">
        <h2 className={titleClass}>Chat</h2>
        <label className="chat-model">
          <span className="visually-hidden">Model for the next message</span>
          <select value={model} onChange={(event) => setModel(event.target.value)}>
            <optgroup label="Models">
              {data.models.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.name}
                </option>
              ))}
            </optgroup>
            {data.seats.length ? (
              <optgroup label="A Council seat">
                {data.seats.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
              </optgroup>
            ) : null}
          </select>
        </label>
      </div>
      <fieldset className="chat-tools">
        <legend className="visually-hidden">Tools the chat may use</legend>
        {data.tools.map((tool) => (
          <label key={tool.key} className="chip">
            <input type="checkbox" checked={tools.has(tool.key)} onChange={() => toggle(tool.key)} />
            <span>{tool.name}</span>
          </label>
        ))}
      </fieldset>

      <div
        className="chat-messages"
        aria-live="polite"
        aria-busy={Boolean(written)}
        ref={box}
        onScroll={(event) => {
          const messages = event.currentTarget;
          atEnd.current = messages.scrollHeight - messages.scrollTop - messages.clientHeight < 48;
        }}
      >
        {data.messages.length === 0 && pending === null ? (
          <p className="quiet chat-empty">
            Ask for ideas, other angles, or what would make the text more valuable. The chat reads your Idea, the Core
            text, your Voice guide and your Subjects.
          </p>
        ) : null}
        {data.messages.map((message) => (
          <Message
            key={message.id}
            message={message}
            onInsert={onInsert}
            onAct={(work) => void run(work)}
          />
        ))}
        {/* Until the message is seen in the conversation itself, it stands here. */}
        {pending !== null && !written ? (
          <>
            <div className="chat-author">{pending}</div>
            <p className="chat-thinking">Thinking…</p>
          </>
        ) : null}
      </div>

      {error ? <ErrorNotice error={error} /> : null}

      <div className="chat-shortcuts">
        <button type="button" className="button button-small button-quiet" disabled={busy} onClick={() => void send(SHORTCUTS.outline)}>
          Outline
        </button>
        <button type="button" className="button button-small button-quiet" disabled={busy} onClick={() => void send(SHORTCUTS.critique)}>
          Critique
        </button>
        <button
          type="button"
          className="button button-small button-quiet"
          disabled={busy || !selection.trim()}
          title={selection.trim() ? "" : "Select a passage in the Core text first"}
          onClick={() => void send(SHORTCUTS.tighten, selection)}
        >
          Tighten selection
        </button>
      </div>
      {selection.trim() ? (
        <label className="chat-attach">
          <input type="checkbox" checked={attach} onChange={() => setAttach(!attach)} />
          <span>
            Send with the passage selected in the Core text:{" "}
            <q>{selection.length > 90 ? `${selection.slice(0, 90).trimEnd()}…` : selection}</q>
          </span>
        </label>
      ) : null}
      <div className="chat-compose">
        <label htmlFor={`chat-${ideaId}`} className="visually-hidden">
          Message
        </label>
        <textarea
          id={`chat-${ideaId}`}
          rows={3}
          value={text}
          maxLength={8000}
          placeholder="Write to the chat. Ctrl+Enter sends."
          onChange={(event) => setText(event.target.value)}
          onKeyDown={onKeyDown}
        />
        <button
          type="button"
          className="button"
          disabled={busy || !text.trim()}
          onClick={() => void send(text, attach ? selection : "")}
        >
          Send
        </button>
      </div>
    </aside>
  );
}

function sourceLink(source: Source): ReactNode {
  if (source.kind === "document" && source.document_id) {
    return <Link to={`/knowledge/documents/${source.document_id}`}>{source.title}</Link>;
  }
  if ((source.kind === "piece" || source.kind === "core_text") && source.idea_id) {
    return <Link to={`/archive#idea-${source.idea_id}`}>{source.title}</Link>;
  }
  const href = safeHref(source.url);
  return href ? (
    <a href={href} target="_blank" rel="noopener noreferrer">
      {source.title}
    </a>
  ) : (
    source.title
  );
}

function Message({
  message,
  onInsert,
  onAct,
}: {
  message: ChatMessage;
  onInsert: (text: string) => void;
  onAct: (work: () => Promise<Conversation>) => void;
}) {
  if (message.role === "author") {
    return <div className="chat-author">{message.text}</div>;
  }
  // Where a source the answer cites is listed below it.
  const listed = (source: string) =>
    message.sources.some((s) => s.id === source) ? `chat-${message.id}-${source}` : undefined;
  return (
    <div className="chat-answer" data-status={message.status}>
      <p className="chat-by">
        {message.model_name}
        {message.status === "done" ? <Thumbs target="chat_message" targetId={message.id} initial={message.thumb} /> : null}
      </p>
      {message.trail.length > 0 ? (
        <ul className="chat-trail">
          {message.trail.map((step, i) => (
            <li key={i}>{step}</li>
          ))}
        </ul>
      ) : null}
      {message.status === "working" ? (
        message.partial ? (
          <div className="chat-words chat-writing">
            <Words text={message.partial} />
          </div>
        ) : (
          <p className="chat-thinking">{message.doing ? `Using ${message.doing}…` : "Thinking…"}</p>
        )
      ) : null}
      {message.status === "waiting" ? <SearchConfirm message={message} onAct={onAct} /> : null}
      {message.status === "interrupted" || message.status === "failed" ? (
        <div className="notice notice-warn">
          <p>{message.error}</p>
          <div className="notice-actions">
            <button type="button" className="button button-small" onClick={() => onAct(() => resumeAnswer(message.id))}>
              {message.status === "failed" ? "Try again" : "Resume"}
            </button>
            <button type="button" className="button button-small button-quiet" onClick={() => onAct(() => discardAnswer(message.id))}>
              Discard
            </button>
          </div>
        </div>
      ) : null}
      {message.status === "done" ? (
        <div className="chat-words">
          <Words text={message.text} sources={listed} />
        </div>
      ) : null}
      {message.inserts.map((proposal, i) => (
        <div key={i} className="chat-insert">
          <p className="chat-insert-label">{proposal.label}</p>
          <div className="writing-block">{proposal.text}</div>
          <button type="button" className="button button-small" onClick={() => onInsert(proposal.text)}>
            Insert
          </button>
        </div>
      ))}
      {message.sources.length > 0 ? (
        <ol className="chat-sources">
          {message.sources.map((source) => (
            <li key={source.id} id={`chat-${message.id}-${source.id}`} tabIndex={-1}>
              <span className="chat-source-id">{source.id}</span> {sourceLink(source)}
              {source.where ? <span className="quiet"> {source.where}</span> : null}
              {source.kind === "web" && source.url ? (
                <>
                  {" "}
                  <KeepSource url={source.url} />
                </>
              ) : null}
            </li>
          ))}
        </ol>
      ) : null}
    </div>
  );
}

function SearchConfirm({
  message,
  onAct,
}: {
  message: ChatMessage;
  onAct: (work: () => Promise<Conversation>) => void;
}) {
  const [searches, setSearches] = useState<string[]>(message.search_plan.searches ?? []);
  const estimate = message.search_plan.estimated_usd ?? 0;
  return (
    <div className="chat-search">
      <p>
        The chat wants to search the web. It costs about ${((estimate / Math.max(1, (message.search_plan.searches ?? []).length)) * searches.filter((s) => s.trim()).length).toFixed(3)}. Edit the
        searches, or skip them.
      </p>
      {searches.map((search, i) => (
        <input
          key={i}
          aria-label={`Search ${i + 1}`}
          value={search}
          onChange={(event) => setSearches(searches.map((s, j) => (j === i ? event.target.value : s)))}
        />
      ))}
      <div className="notice-actions">
        <button
          type="button"
          className="button button-small"
          disabled={!searches.some((s) => s.trim())}
          onClick={() => onAct(() => confirmSearch(message.id, searches.filter((s) => s.trim())))}
        >
          Search
        </button>
        <button type="button" className="button button-small button-quiet" onClick={() => onAct(() => confirmSearch(message.id, null))}>
          Skip searching
        </button>
      </div>
    </div>
  );
}
