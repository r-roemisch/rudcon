import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router";

import { type ApiError, asApiError } from "../api";
import { safeHref } from "../knowledge";
import type { ChannelKey } from "../screens";
import {
  disconnectYoutube,
  numbersLine,
  readStatistics,
  refreshConnection,
  type Statistics,
  trend,
  xOff,
  xOn,
  youtubeSignIn,
} from "../stats";
import { useLoad } from "../useLoad";
import { DailyChart, shortDay } from "./DailyChart";
import { ErrorNotice } from "./ErrorNotice";
import { More } from "./More";

// The first two blocks of a Channel page (docs/SPEC.md, section 4.4): its Connection, and
// its numbers with the numbers of each published Piece.

function when(iso: string | null): string {
  return iso
    ? new Date(iso).toLocaleString(undefined, { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })
    : "";
}

// One line, and the rest behind More.
const NO_CONNECTION: Partial<Record<ChannelKey, [string, string]>> = {
  website: [
    "No Connection yet, so no numbers.",
    "The Website gets a Connection once the site is live and has an analytics tool.",
  ],
  linkedin: [
    "No Connection, so no numbers.",
    "LinkedIn gives no statistics to a personal account. Your LinkedIn posts still go through Rudcon and the Archive.",
  ],
};

export function ChannelStats({ channel }: { channel: ChannelKey }) {
  const stats = useLoad(() => readStatistics(channel), [channel]);
  const [params, setParams] = useSearchParams();
  const returned = params.get("connection");

  // Coming back from Google's sign-in: say how it went once, then tidy the address.
  useEffect(() => {
    if (returned) {
      const timer = window.setTimeout(() => setParams({}, { replace: true }), 8000);
      return () => window.clearTimeout(timer);
    }
    return undefined;
  }, [returned, setParams]);

  if (stats.state.status === "loading") {
    return null;
  }
  if (stats.state.status === "failed") {
    return <ErrorNotice error={stats.state.error} onRetry={stats.reload} />;
  }
  const data = stats.state.data;
  if (data.connection.kind === "none") {
    return (
      <section className="section" aria-labelledby="connection-heading">
        <h2 id="connection-heading" className="section-title">
          Connection
        </h2>
        <p className="quiet-note">{NO_CONNECTION[channel]?.[0]}</p>
        <More>
          <p className="hint">{NO_CONNECTION[channel]?.[1]}</p>
        </More>
      </section>
    );
  }
  return (
    <>
      {returned === "done" ? (
        <div className="notice notice-done" role="status">
          <p>YouTube is connected. Rudcon read its numbers just now and refreshes them once a day.</p>
        </div>
      ) : null}
      <ConnectionBlock channel={channel} data={data} onChanged={stats.reload} />
      {data.numbers ? <NumbersBlock channel={channel} data={data} /> : null}
    </>
  );
}

function ConnectionBlock({ channel, data, onChanged }: { channel: ChannelKey; data: Statistics; onChanged: () => void }) {
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const { connection } = data;

  const run = async (kind: string, work: () => Promise<unknown>) => {
    setBusy(kind);
    setError(null);
    try {
      await work();
      onChanged();
    } catch (caught) {
      setError(asApiError(caught));
      onChanged();
    } finally {
      setBusy(null);
    }
  };

  const signIn = () =>
    run("signing", async () => {
      const { url } = await youtubeSignIn();
      window.location.assign(url);
    });

  if (connection.demo) {
    return (
      <section className="section connection-block" aria-labelledby="connection-heading">
        <h2 id="connection-heading" className="section-title">
          Connection
        </h2>
        <p>
          Demo mode: the numbers below are samples. Nothing is read from {channel === "x" ? "X" : "YouTube"} while
          Demo mode is on.
        </p>
      </section>
    );
  }

  let state;
  if (channel === "x" && !connection.on) {
    state = connection.credentials ? (
      <p>
        Off. Turning it on makes one test call to X, then Rudcon reads your own posts once a day at X's cheaper rate
        for your own posts: about $0.30 a month, plus about 3 cents for each post you publish. Set a spending limit
        in X's Developer Console as well.
      </p>
    ) : (
      <p>
        Off. The switch stays greyed out until your X app's four credentials are in <code>.env</code>. The section{" "}
        <strong>The X Connection</strong> in <code>docs/USER_GUIDE.md</code> says where to get them.
      </p>
    );
  } else if (channel === "youtube" && !connection.set_up) {
    state = (
      <p>
        Not set up. Connecting YouTube needs a Google sign-in client in <code>.env</code>. The section{" "}
        <strong>Connecting YouTube</strong> in <code>docs/USER_GUIDE.md</code> walks through it, in about fifteen
        minutes.
      </p>
    );
  } else if (connection.on) {
    state = (
      <p>
        <span className="connection-on">Connected</span> {channel === "x" ? "as" : "to"} <strong>{connection.account || "your channel"}</strong>
        {connection.last_success_at ? `, numbers read ${when(connection.last_success_at)}` : ""}. Rudcon reads them again
        once a day while it runs
        {channel === "x" && typeof connection.monthly_cost_usd === "number"
          ? `, which costs about $${connection.monthly_cost_usd.toFixed(2)} a month at today's number of posts`
          : ""}
        .
      </p>
    );
  } else {
    state = <p>Not connected. Rudcon asks Google for read-only access to your channel and its analytics.</p>;
  }

  return (
    <section className="section connection-block" aria-labelledby="connection-heading">
      <h2 id="connection-heading" className="section-title">
        Connection
      </h2>
      {state}
      {connection.last_error ? (
        <div className="notice notice-warn" role="alert">
          <p>
            {connection.last_error}
            {data.numbers && connection.on ? ` The numbers below are from ${when(data.numbers.taken_at)}.` : ""}
          </p>
        </div>
      ) : null}
      <div className="form-actions">
        {connection.on ? (
          <>
            <button type="button" className="button" disabled={busy !== null} onClick={() => void run("refresh", () => refreshConnection(channel))}>
              {busy === "refresh" ? "Reading the numbers…" : "Refresh now"}
            </button>
            {channel === "youtube" && connection.set_up && connection.last_error ? (
              // Google may have stopped accepting Rudcon's access: signing in again renews it.
              <button type="button" className="button" disabled={busy !== null} onClick={() => void signIn()}>
                {busy === "signing" ? "Opening Google…" : "Connect again"}
              </button>
            ) : null}
            {channel === "youtube" ? (
              <button type="button" className="button button-quiet" disabled={busy !== null} onClick={() => void run("off", disconnectYoutube)}>
                Disconnect
              </button>
            ) : (
              <button type="button" className="button button-quiet" disabled={busy !== null} onClick={() => void run("off", xOff)}>
                Turn the X Connection off
              </button>
            )}
          </>
        ) : channel === "x" ? (
          <button type="button" className="button" disabled={busy !== null || !connection.credentials} onClick={() => void run("on", xOn)}>
            {busy === "on" ? "Calling X…" : "Turn the X Connection on"}
          </button>
        ) : channel === "youtube" && connection.set_up ? (
          <button type="button" className="button" disabled={busy !== null} onClick={() => void signIn()}>
            {busy === "signing" ? "Opening Google…" : connection.connected_at ? "Connect again" : "Connect with Google"}
          </button>
        ) : null}
      </div>
      {channel === "youtube" ? (
        <>
          <p className="hint">Disconnecting withdraws Rudcon's access at Google.</p>
          <More>
            <p className="hint">
              You can also withdraw it at{" "}
              <a href="https://myaccount.google.com/permissions" target="_blank" rel="noopener noreferrer">
                myaccount.google.com/permissions
              </a>
              . YouTube's rules allow keeping its numbers only while access can be re-checked: numbers not re-checked
              for 30 days are deleted.
            </p>
          </More>
        </>
      ) : null}
      {error ? <ErrorNotice error={error} /> : null}
    </section>
  );
}

function NumbersBlock({ channel, data }: { channel: ChannelKey; data: Statistics }) {
  const numbers = data.numbers!;
  const split = numbers.details.split;
  const audienceName = channel === "youtube" ? "Subscribers" : "Followers";
  const reachName = channel === "youtube" ? "views" : "impressions";
  const reachTitle = channel === "youtube" ? "Views, last 28 days" : "Impressions of posts from the last 28 days";
  const chartTitle = channel === "youtube" ? "Views per day" : "Impressions by the day a post went out";
  const change = numbers.audience_change;
  return (
    <section className="section" aria-labelledby="numbers-heading">
      <h2 id="numbers-heading" className="section-title">
        Statistics
      </h2>
      <div className="stat-row">
        <div className="stat">
          <p className="stat-name">{audienceName}</p>
          <p className="stat-value">
            {numbers.audience === null ? "Hidden" : numbers.audience.toLocaleString()}
          </p>
          <p className="stat-note">
            {change === null
              ? numbers.details.subscribers_hidden
                ? "You hide your subscriber count on YouTube."
                : ""
              : `${change >= 0 ? "+" : ""}${change.toLocaleString()} in the last 28 days`}
          </p>
        </div>
        <div className="stat">
          <p className="stat-name">{reachTitle}</p>
          <p className="stat-value">{numbers.reach === null ? "None yet" : numbers.reach.toLocaleString()}</p>
          <p className="stat-note">{trend(numbers.reach, numbers.reach_before)}</p>
        </div>
        {channel === "youtube" ? (
          <div className="stat">
            <p className="stat-name">Of those</p>
            {split ? (
              <dl className="stat-split">
                <div>
                  <dt>Shorts</dt>
                  <dd>{split.shorts.toLocaleString()}</dd>
                </div>
                <div>
                  <dt>Livestreams</dt>
                  <dd>{split.livestreams.toLocaleString()}</dd>
                </div>
                <div>
                  <dt>Other videos</dt>
                  <dd>{split.other.toLocaleString()}</dd>
                </div>
              </dl>
            ) : (
              <p className="stat-note">YouTube did not give the split into Shorts and Livestreams this time.</p>
            )}
          </div>
        ) : null}
      </div>
      {numbers.days.length > 0 ? (
        <>
          <h3 className="chart-title">{chartTitle}</h3>
          <DailyChart days={numbers.days} unit={reachName} label={chartTitle} />
        </>
      ) : null}
      {channel === "youtube" ? (
        <>
          <p className="hint">
            The 28 days end on {numbers.window_end ? shortDay(numbers.window_end) : "the last day YouTube has"}.
          </p>
          <More>
            <p className="hint">
              YouTube's numbers per day arrive two to three days late. Subscribers and the numbers per video are
              current.
            </p>
          </More>
        </>
      ) : (
        <>
          <p className="hint">Impressions by the day a post went out.</p>
          <More>
            <p className="hint">
              Counted from your posts of the last 30 days. X keeps a post's click numbers for 30 days, and Rudcon keeps
              a snapshot each day.
            </p>
          </More>
        </>
      )}

      <h3 className="chart-title">Your published Pieces</h3>
      {data.pieces.length === 0 ? (
        <p className="empty">Nothing published here yet.</p>
      ) : (
        <table className="data-table piece-numbers">
          <thead>
            <tr>
              <th scope="col">Piece</th>
              <th scope="col">Published</th>
              <th scope="col">Numbers</th>
            </tr>
          </thead>
          <tbody>
            {data.pieces.map((row) => {
              const href = safeHref(row.url);
              return (
                <tr key={row.id}>
                  <td>
                    <Link to={`/archive#idea-${row.idea_id}`}>{row.idea_title}</Link>
                    <span className="quiet"> {row.format_name}</span>
                    {href ? (
                      <a className="piece-numbers-link" href={href} target="_blank" rel="noopener noreferrer">
                        Open on {channel === "youtube" ? "YouTube" : "X"}
                      </a>
                    ) : null}
                  </td>
                  <td data-label="Published">{row.published_at ? new Date(row.published_at).toLocaleDateString() : ""}</td>
                  <td data-label="Numbers">{numbersLine(row.numbers) || <span className="quiet">At the next refresh</span>}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      )}
    </section>
  );
}
