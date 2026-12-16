import { useEffect, useState } from "react";
import { Link } from "react-router";

import { type ApiError, asApiError } from "../api";
import { ErrorNotice } from "../components/ErrorNotice";
import { Fold } from "../components/Fold";
import { ScreenTitle } from "../components/ScreenTitle";
import { safeHref } from "../knowledge";
import { CHANNELS, type ChannelKey, START } from "../screens";
import {
  type Counted,
  continueTo,
  type Longest,
  readStart,
  refreshStart,
  type StartPageData,
  type Tile,
} from "../start";
import { trend } from "../stats";
import { Loading } from "../components/Loading";

// The start page (docs/SPEC.md, sections 4.1 and 4.9). Its one main thing is what is waiting
// for the Author: the one thing waiting longest, with Continue straight to it, and under it
// all that waits as six counts in the order of the pipeline, each a link. Below, in folds
// that open already open: how each Channel is doing, and the best Pieces. Opening the page
// reads old numbers again; "Refresh the numbers" reads all.

const PATH = Object.fromEntries(CHANNELS.map((c) => [c.channel, c.path])) as Record<ChannelKey, string>;

export function StartPage() {
  const [data, setData] = useState<StartPageData | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [reading, setReading] = useState<"opening" | "asked" | null>("opening");
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let current = true;
    setReading("opening");
    readStart().then(
      (loaded) => current && setData(loaded),
      (caught: unknown) => current && setError(asApiError(caught)),
    );
    // Numbers older than they should be are read again in the background.
    refreshStart().then(
      (fresh) => current && setData(fresh),
      () => undefined,
    ).finally(() => current && setReading(null));
    return () => {
      current = false;
    };
  }, [attempt]);

  const tryAgain = () => {
    setError(null);
    setAttempt((n) => n + 1);
  };

  const refreshAll = async () => {
    setReading("asked");
    setError(null);
    try {
      setData(await refreshStart(true));
    } catch (caught) {
      setError(asApiError(caught));
    } finally {
      setReading(null);
    }
  };

  const connected = data?.tiles.some((tile) => tile.on) ?? false;
  return (
    <article className="page page-wide start-page">
      <ScreenTitle screen={START} />
      <p className="purpose">{START.purpose}</p>
      {error ? <ErrorNotice error={error} onRetry={tryAgain} /> : null}
      {data === null ? (
        error ? null : <Loading />
      ) : (
        <>
          <section className="start-waiting" aria-labelledby="waiting-heading">
            <h2 id="waiting-heading" className="section-title">
              Waiting for you
            </h2>
            <ContinueCard longest={data.waiting.longest} />
            <WaitingLine data={data} />
          </section>
          <div className="start-folds">
            <Fold title="Your Channels" line={channelsLine(data.tiles)} className="start-channels" open>
              {connected ? (
                <div className="start-refresh">
                  <button
                    type="button"
                    className="button button-small button-quiet"
                    disabled={reading !== null}
                    onClick={() => void refreshAll()}
                  >
                    {reading ? "Reading the numbers…" : "Refresh the numbers"}
                  </button>
                </div>
              ) : null}
              <div className="tiles">
                {data.tiles.map((tile) => (
                  <ChannelTile key={tile.channel} tile={tile} waiting={data.waiting} />
                ))}
              </div>
            </Fold>
            <Fold title="Best Pieces" line={bestLine(data)} className="start-best" open>
              <BestPieces data={data} />
            </Fold>
          </div>
        </>
      )}
    </article>
  );
}

function day(iso: string): string {
  return new Date(iso).toLocaleDateString(undefined, { day: "numeric", month: "short" });
}

// What the thing waiting longest is, and since when, in a few words.
function waitingFor(longest: Longest): string {
  const since = day(longest.since);
  switch (longest.kind) {
    case "decide":
      return `On Deciding since ${since}`;
    case "write":
      return `Core text in work, last changed ${since}`;
    case "draft":
      return `${longest.format_name} waiting for a first draft since ${since}`;
    case "approve":
      return `${longest.format_name} to approve, drafted ${since}`;
    case "hand_off":
      return `${longest.format_name} waiting for Hand-off, approved ${since}`;
    case "look_at":
      return `On Ideas since ${since}; nothing else is waiting`;
  }
}

function ContinueCard({ longest }: { longest: Longest | null }) {
  if (longest === null) {
    return (
      <div className="continue-card continue-card-empty">
        <p className="continue-title">Nothing is waiting for you.</p>
        <p className="continue-kind">
          Capture an Idea on <Link to="/ideas">Ideas</Link>, or find some on <Link to="/inspiration">Inspiration</Link>.
        </p>
      </div>
    );
  }
  return (
    <div className="continue-card" data-channel={longest.channel ?? undefined}>
      <p className="continue-label">Waiting longest</p>
      <p className="continue-title">{longest.idea_title}</p>
      <p className="continue-kind">
        {longest.channel ? <span className="channel-dot" aria-hidden="true" /> : null}
        {waitingFor(longest)}
      </p>
      <Link className="button continue-button" to={continueTo(longest)}>
        Continue
      </Link>
    </div>
  );
}

const many = (n: number, one: string, more: string) => `${n.toLocaleString()} ${n === 1 ? one : more}`;

// A count of Pieces leads to the Channel where most of them wait.
function mostAt(counted: Counted): string {
  let best: ChannelKey | null = null;
  for (const channel of CHANNELS) {
    const key = channel.channel!;
    if ((counted.by_channel[key] ?? 0) > (best === null ? 0 : (counted.by_channel[best] ?? 0))) {
      best = key;
    }
  }
  return best ? PATH[best] : "/";
}

// All that waits, as six counts in the order of the pipeline. A count of nothing stays in
// its place, quiet, so the row reads the same every day.
function WaitingLine({ data }: { data: StartPageData }) {
  const { waiting } = data;
  const items: [number, string, string, string][] = [
    [waiting.ideas_to_look_at, "Idea to look at", "Ideas to look at", "/ideas"],
    [waiting.ideas_to_decide, "Idea to decide on", "Ideas to decide on", "/deciding"],
    [waiting.core_texts_in_work, "Core text in work", "Core texts in work", "/workshop"],
    [waiting.to_draft.total, "Piece to draft", "Pieces to draft", mostAt(waiting.to_draft)],
    [waiting.to_approve.total, "Piece to approve", "Pieces to approve", mostAt(waiting.to_approve)],
    [waiting.to_hand_off.total, "Piece to hand off", "Pieces to hand off", mostAt(waiting.to_hand_off)],
  ];
  return (
    <ol className="waiting-line" aria-label="All that waits, in the order of the pipeline">
      {items.map(([count, one, more, to]) => (
        <li key={more}>
          <Link to={to} data-none={count === 0 ? "" : undefined}>
            <span className="waiting-count">{count.toLocaleString()}</span>{" "}
            <span className="waiting-what">{count === 1 ? one : more}</span>
          </Link>
        </li>
      ))}
    </ol>
  );
}

function channelsLine(tiles: Tile[]): string {
  const read = tiles
    .filter((tile) => tile.numbers && tile.numbers.audience !== null)
    .map((tile) => `${tile.name} ${tile.numbers!.audience!.toLocaleString()} ${tile.kind === "youtube" ? "subscribers" : "followers"}`);
  return read.length ? read.join(", ") : "No numbers yet: no Connection has read any";
}

function bestLine(data: StartPageData): string {
  const top = data.best[0];
  if (!top) {
    return "None with numbers yet";
  }
  return `${many(data.best.length, "Piece", "Pieces")}, the best with ${top.score.toLocaleString()} ${top.score_label}`;
}

// What waits on one Channel, for its tile.
function waitingOn(channel: ChannelKey, waiting: StartPageData["waiting"]): string {
  return [
    [waiting.to_draft.by_channel[channel] ?? 0, "for a first draft"],
    [waiting.to_approve.by_channel[channel] ?? 0, "to approve"],
    [waiting.to_hand_off.by_channel[channel] ?? 0, "for Hand-off"],
  ]
    .filter(([count]) => count)
    .map(([count, what]) => `${count} ${what}`)
    .join(", ");
}

function ChannelTile({ tile, waiting }: { tile: Tile; waiting: StartPageData["waiting"] }) {
  const waits = waitingOn(tile.channel, waiting);
  const youtube = tile.kind === "youtube";
  let body;
  if (tile.kind === "none") {
    body = (
      <p className="tile-note">
        {tile.channel === "website" ? "No Connection until the site is live." : "No Connection: LinkedIn gives no statistics."}
      </p>
    );
  } else if (!tile.on && !tile.numbers) {
    body = <p className="tile-note">{youtube ? "Not connected yet." : "The X Connection is off."}</p>;
  } else if (!tile.numbers) {
    body = <p className="tile-note">{tile.last_error || "No numbers read yet."}</p>;
  } else {
    const { audience, audience_change: change, reach, reach_before: before } = tile.numbers;
    body = (
      <dl className="tile-numbers">
        <div>
          <dt>{youtube ? "Subscribers" : "Followers"}</dt>
          <dd>
            <span className="tile-value">{audience === null ? "Hidden" : audience.toLocaleString()}</span>
            {change !== null ? (
              <span className="tile-trend">
                {change >= 0 ? "+" : ""}
                {change.toLocaleString()} in 28 days
              </span>
            ) : null}
          </dd>
        </div>
        <div>
          <dt>{youtube ? "Views, 28 days" : "Impressions, 28 days"}</dt>
          <dd>
            <span className="tile-value">{reach === null ? "None" : reach.toLocaleString()}</span>
            <span className="tile-trend">{trend(reach, before).replace(" on the 28 days before", "")}</span>
          </dd>
        </div>
      </dl>
    );
  }
  return (
    <Link to={PATH[tile.channel]} className="tile" data-channel={tile.channel}>
      <span className="tile-name">
        <span className="channel-dot" aria-hidden="true" />
        {tile.name}
      </span>
      {body}
      {tile.numbers && tile.last_error ? <span className="tile-stale">Last refresh failed; these are older numbers.</span> : null}
      {waits ? <span className="tile-waiting">Waiting: {waits}</span> : null}
    </Link>
  );
}

function BestPieces({ data }: { data: StartPageData }) {
  return (
    <>
      {data.best.length === 0 ? (
        <p className="empty">
          Your best-performing Pieces appear here once a Connection has read the numbers of something you published.
        </p>
      ) : (
        <ol className="best">
          {data.best.map((piece) => {
            const href = safeHref(piece.url);
            return (
              <li key={piece.id} data-channel={piece.channel}>
                <span className="best-score">
                  {piece.score.toLocaleString()} <span>{piece.score_label}</span>
                </span>
                <span className="best-what">
                  <Link to={`/archive#idea-${piece.idea_id}`}>{piece.idea_title}</Link>
                  <span className="best-where">
                    <span className="channel-dot" aria-hidden="true" />
                    {piece.channel_name}, {piece.format_name}
                    {href ? (
                      <a href={href} target="_blank" rel="noopener noreferrer">
                        Open on {piece.channel_name}
                      </a>
                    ) : null}
                  </span>
                </span>
              </li>
            );
          })}
        </ol>
      )}
    </>
  );
}
