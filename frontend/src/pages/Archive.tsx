import { type FormEvent, useEffect, useState } from "react";
import { Link, useLocation, useSearchParams } from "react-router";

import { type ApiError, asApiError } from "../api";
import { type ArchivedPiece, type ArchiveGroup, makeArchiveSearchable, readArchive } from "../archive";
import { ErrorNotice } from "../components/ErrorNotice";
import { ReloadFailed } from "../components/ReloadFailed";
import { ScreenTitle } from "../components/ScreenTitle";
import { safeHref } from "../knowledge";
import { correctAddress } from "../pieces";
import { ARCHIVE, CHANNELS, type ChannelKey } from "../screens";
import { numbersLine } from "../stats";
import { useLoad } from "../useLoad";
import { Loading } from "../components/Loading";

// The Archive (docs/SPEC.md, section 4.6): published Pieces grouped by Idea, newest first,
// each group with its Core text. It can be narrowed to one Channel.

const CHANNEL_KEYS = CHANNELS.map((channel) => channel.channel!);

// Channels Rudcon cannot read numbers from (docs/SPEC.md, section 7).
const UNCONNECTED = new Set<string>(["website", "linkedin"]);

function isChannel(value: string | null): value is ChannelKey {
  return value !== null && (CHANNEL_KEYS as string[]).includes(value);
}

function day(iso: string | null): string {
  return iso
    ? new Date(iso).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" })
    : "";
}

// An address as it reads best: without the scheme and "www.".
function shortAddress(url: string): string {
  return url.replace(/^https?:\/\/(www\.)?/i, "").replace(/\/$/, "");
}

export function ArchivePage() {
  const [params, setParams] = useSearchParams();
  const asked = params.get("channel");
  const channel = isChannel(asked) ? asked : null;
  const archive = useLoad(() => readArchive(channel), [channel]);
  const location = useLocation();
  const ready = archive.state.status === "ready";

  // A link from search names one Idea: bring it into view once loaded.
  useEffect(() => {
    if (ready && location.hash.startsWith("#idea-")) {
      document.getElementById(location.hash.slice(1))?.scrollIntoView({ block: "start" });
    }
  }, [ready, location.hash]);

  const choose = (next: ChannelKey | null) => {
    setParams(next ? { channel: next } : {}, { replace: true });
  };

  let body;
  if (archive.state.status === "failed") {
    body = <ErrorNotice error={archive.state.error} onRetry={archive.reload} />;
  } else if (archive.state.status === "loading") {
    body = <Loading />;
  } else {
    const { groups, counts, search } = archive.state.data;
    const stale = <ReloadFailed error={archive.state.reloadError} onRetry={archive.reload} />;
    const channelName = CHANNELS.find((c) => c.channel === channel)?.name;
    body = (
      <>
        {stale}
        {counts.all > 0 ? (
          <fieldset className="segmented archive-filter">
            <legend className="visually-hidden">Which Channel to show</legend>
            <label>
              <input type="radio" name="archive-channel" checked={channel === null} onChange={() => choose(null)} />
              <span>
                All <span className="tab-count">{counts.all}</span>
              </span>
            </label>
            {CHANNELS.map((screen) => (
              <label key={screen.channel} data-channel={screen.channel}>
                <input
                  type="radio"
                  name="archive-channel"
                  checked={channel === screen.channel}
                  onChange={() => choose(screen.channel!)}
                />
                <span>
                  <span className="channel-dot" aria-hidden="true" />
                  {screen.name} <span className="tab-count">{counts[screen.channel!]}</span>
                </span>
              </label>
            ))}
          </fieldset>
        ) : null}

        {search.words_only > 0 ? <WordsOnly count={search.words_only} reason={search.reason} onDone={archive.reload} /> : null}

        {groups.length === 0 ? (
          <p className="empty">
            {counts.all === 0
              ? "Nothing published yet. When you mark a Piece published on its Channel's page, it comes here with its Core text."
              : `Nothing published on ${channelName} yet.`}
          </p>
        ) : (
          <div className="archive-groups">
            {groups.map((group) => (
              <IdeaGroup key={group.idea.id} group={group} onChanged={archive.reload} />
            ))}
          </div>
        )}
      </>
    );
  }

  return (
    <article className="page page-read">
      <ScreenTitle screen={ARCHIVE} />
      <p className="purpose">{ARCHIVE.purpose}</p>
      {body}
    </article>
  );
}

function WordsOnly({ count, reason, onDone }: { count: number; reason: string; onDone: () => void }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const retry = async () => {
    setBusy(true);
    setError(null);
    try {
      await makeArchiveSearchable();
      onDone();
    } catch (caught) {
      setError(asApiError(caught));
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="quiet-note archive-words-only">
      <p>
        {count === 1 ? "1 passage" : `${count} passages`} of your published texts can be found only by their words.{" "}
        {reason}
      </p>
      <button type="button" className="button button-small button-quiet" disabled={busy} onClick={() => void retry()}>
        {busy ? "Making them searchable…" : "Make them searchable by meaning"}
      </button>
      {error ? <ErrorNotice error={error} /> : null}
    </div>
  );
}

function IdeaGroup({ group, onChanged }: { group: ArchiveGroup; onChanged: () => void }) {
  const { idea, core_text: core, pieces } = group;
  const headingId = `idea-${idea.id}-title`;
  return (
    <section className="archive-idea" id={`idea-${idea.id}`} aria-labelledby={headingId}>
      <h2 id={headingId} className="archive-idea-title">
        {idea.title}
      </h2>
      <p className="archive-idea-facts">
        {idea.subject ? <span>{idea.subject}</span> : null}
        <span>{pieces.length === 1 ? "1 Piece published" : `${pieces.length} Pieces published`}</span>
        <Link to={`/workshop/${idea.id}`}>Open the Core text in the Workshop</Link>
      </p>
      <ul className="archive-pieces">
        {pieces.map((piece) => (
          <ArchivedRow key={piece.id} piece={piece} onChanged={onChanged} />
        ))}
      </ul>
      <details className="archive-core">
        <summary>
          The Core text <span className="hint">{core.words === 1 ? "1 word" : `${core.words.toLocaleString()} words`}</span>
        </summary>
        <div className="writing-block">{core.text}</div>
      </details>
    </section>
  );
}

function ArchivedRow({ piece, onChanged }: { piece: ArchivedPiece; onChanged: () => void }) {
  const [correcting, setCorrecting] = useState(false);
  const [url, setUrl] = useState(piece.url ?? "");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const href = safeHref(piece.url ?? "");

  const save = async (event: FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await correctAddress(piece.id, url);
      setCorrecting(false);
      onChanged();
    } catch (caught) {
      setError(asApiError(caught));
    } finally {
      setBusy(false);
    }
  };

  return (
    <li className="archive-piece" data-channel={piece.channel}>
      <div className="archive-piece-head">
        <span className="channel-dot" aria-hidden="true" />
        <span className="piece-name">
          {piece.channel_name}, {piece.format_name}
        </span>
        <span className="quiet">Published {day(piece.published_at)}</span>
      </div>
      {correcting ? (
        <form className="publish-form" onSubmit={(event) => void save(event)}>
          <label htmlFor={`address-${piece.id}`}>The corrected address</label>
          <div className="publish-row">
            <input
              id={`address-${piece.id}`}
              type="url"
              inputMode="url"
              spellCheck={false}
              value={url}
              onChange={(event) => setUrl(event.target.value)}
              required
            />
            <button type="submit" className="button button-small" disabled={busy || !url.trim()}>
              Save the address
            </button>
            <button
              type="button"
              className="button button-small button-quiet"
              disabled={busy}
              onClick={() => {
                setCorrecting(false);
                setUrl(piece.url ?? "");
                setError(null);
              }}
            >
              Cancel
            </button>
          </div>
          {error ? <ErrorNotice error={error} /> : null}
        </form>
      ) : (
        <p className="archive-address">
          {href ? (
            <a href={href} target="_blank" rel="noopener noreferrer">
              {shortAddress(href)}
            </a>
          ) : (
            piece.url
          )}
          <button type="button" className="link-button" onClick={() => setCorrecting(true)}>
            Correct the address
          </button>
        </p>
      )}
      {piece.numbers ? (
        <p className="archive-numbers">
          {numbersLine(piece.numbers)}
          <span className="quiet"> as of {day(piece.numbers.taken_at)}</span>
        </p>
      ) : UNCONNECTED.has(piece.channel) ? (
        <p className="archive-numbers quiet">No numbers: Rudcon has no Connection to {piece.channel_name}.</p>
      ) : null}
      {piece.shown_text ? (
        <details className="archive-text">
          <summary>{piece.format === "blog_post" ? "Its title and summary" : "Its text"}</summary>
          <div className="writing-block">{piece.shown_text}</div>
        </details>
      ) : null}
    </li>
  );
}
