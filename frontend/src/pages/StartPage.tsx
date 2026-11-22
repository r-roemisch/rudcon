import { type ReactNode, useEffect, useState } from "react";
import { Link } from "react-router";

import { type ApiError, asApiError } from "../api";
import { ErrorNotice } from "../components/ErrorNotice";
import { ScreenTitle } from "../components/ScreenTitle";
import { safeHref } from "../knowledge";
import { CHANNELS, type ChannelKey, START } from "../screens";
import { type Counted, readStart, refreshStart, type StartPageData, type Tile } from "../start";
import { trend } from "../stats";

// The start page (docs/SPEC.md, section 4.1): how each Channel is doing, what is waiting,
// and the best Pieces. Opening it reads old numbers again; "Refresh the numbers" reads all.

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
    <article className="start-page">
      <ScreenTitle screen={START} />
      <p className="purpose">{START.purpose}</p>
      {error ? <ErrorNotice error={error} onRetry={tryAgain} /> : null}
      {data === null ? (
        error ? null : <p className="quiet">Loading…</p>
      ) : (
        <>
          <section className="section" aria-labelledby="channels-heading">
            <div className="section-head">
              <h2 id="channels-heading" className="section-title">
                Your Channels
              </h2>
              {connected ? (
                <button type="button" className="button button-small button-quiet" disabled={reading !== null} onClick={() => void refreshAll()}>
                  {reading ? "Reading the numbers…" : "Refresh the numbers"}
                </button>
              ) : null}
            </div>
            <div className="tiles">
              {data.tiles.map((tile) => (
                <ChannelTile key={tile.channel} tile={tile} />
              ))}
            </div>
          </section>
          <Waiting data={data} />
          <BestPieces data={data} />
        </>
      )}
    </article>
  );
}

function ChannelTile({ tile }: { tile: Tile }) {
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
    </Link>
  );
}

function PerChannel({ counted }: { counted: Counted }) {
  const entries = Object.entries(counted.by_channel) as [ChannelKey, number][];
  return (
    <span className="waiting-split">
      {entries.map(([channel, count]) => (
        <Link key={channel} to={PATH[channel]} data-channel={channel}>
          <span className="channel-dot" aria-hidden="true" />
          {CHANNELS.find((c) => c.channel === channel)?.name} {count}
        </Link>
      ))}
    </span>
  );
}

function Waiting({ data }: { data: StartPageData }) {
  const { waiting } = data;
  const rows: [string, number, ReactNode][] = [
    ["Ideas to look at", waiting.ideas_to_look_at, <Link to="/ideas">Go to Ideas</Link>],
    ["Ideas to decide on", waiting.ideas_to_decide, <Link to="/deciding">Go to Deciding</Link>],
    ["Core texts in work", waiting.core_texts_in_work, <Link to="/workshop">Go to the Workshop</Link>],
    ["Pieces to approve", waiting.to_approve.total, <PerChannel counted={waiting.to_approve} />],
    ["Pieces waiting for a first draft", waiting.to_draft.total, <PerChannel counted={waiting.to_draft} />],
    ["Pieces waiting for Hand-off", waiting.to_hand_off.total, <PerChannel counted={waiting.to_hand_off} />],
  ];
  return (
    <section className="section" aria-labelledby="waiting-heading">
      <h2 id="waiting-heading" className="section-title">
        Waiting for you
      </h2>
      <ul className="waiting">
        {rows.map(([label, count, where]) => (
          <li key={label} data-empty={count === 0 ? "" : undefined}>
            <span className="waiting-number">{count.toLocaleString()}</span>
            <span className="waiting-label">{label}</span>
            {count > 0 ? <span className="waiting-where">{where}</span> : null}
          </li>
        ))}
      </ul>
    </section>
  );
}

function BestPieces({ data }: { data: StartPageData }) {
  return (
    <section className="section" aria-labelledby="best-heading">
      <h2 id="best-heading" className="section-title">
        Best Pieces
      </h2>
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
    </section>
  );
}
