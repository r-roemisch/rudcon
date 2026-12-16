import { lazy, type ReactNode, Suspense, useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router";

import { type ApiError, asApiError } from "../api";
import { ConfirmButton } from "../components/ConfirmButton";
import { ErrorNotice } from "../components/ErrorNotice";
import { Fold } from "../components/Fold";
import { ReloadFailed } from "../components/ReloadFailed";
import { ScreenTitle } from "../components/ScreenTitle";
import { changeRules, type Format, limitLabel, type Piece, piecePath, readChannel, resetRules } from "../pieces";
import type { Screen } from "../screens";
import { connectionLine, numbersSummary, readStatistics } from "../stats";
import { useLeaveGuard } from "../useLeaveGuard";
import { useLoad } from "../useLoad";
import { usePoll } from "../usePoll";
import { Loading } from "../components/Loading";

// A Channel's page (docs/SPEC.md, sections 4.4 and 4.9): an overview. Its one main thing is
// the Pieces in work and waiting for Hand-off, one line each, opening the Piece's own page.
// Folded below, each fold saying how it stands: the Connection, the Statistics, the published
// Pieces and the Adaptation rules. What the first three show is loaded once one is opened.

const parts = () => import("../components/ChannelStats");
const NoConnection = lazy(() => parts().then((module) => ({ default: module.NoConnection })));
const ConnectionBlock = lazy(() => parts().then((module) => ({ default: module.ConnectionBlock })));
const NumbersBlock = lazy(() => parts().then((module) => ({ default: module.NumbersBlock })));
const PublishedPieces = lazy(() => parts().then((module) => ({ default: module.PublishedPieces })));

function Later({ children }: { children: ReactNode }) {
  return <Suspense fallback={<Loading />}>{children}</Suspense>;
}

export function ChannelPage({ screen }: { screen: Screen }) {
  const key = screen.channel!;
  const page = useLoad(() => readChannel(key), [key]);
  const stats = useLoad(() => readStatistics(key), [key]);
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
  // A draft asked for elsewhere, such as in the Content Workshop, shows up when it is ready.
  usePoll(page.state.status === "ready" && page.state.data.in_work.some((piece) => piece.drafting), page.reload);

  let body;
  if (page.state.status === "failed") {
    body = <ErrorNotice error={page.state.error} onRetry={page.reload} />;
  } else if (page.state.status === "loading") {
    body = <Loading />;
  } else {
    const data = page.state.data;
    body = (
      <>
        <ReloadFailed error={page.state.reloadError} onRetry={page.reload} />

        <section className="section" aria-labelledby="in-work-heading">
          <h2 id="in-work-heading" className="section-title">
            In work <span className="count">{data.in_work.length}</span>
          </h2>
          {data.in_work.length === 0 ? (
            <p className="empty">
              Nothing in work. Send a finished Core text here from the <Link to="/workshop">Content Workshop</Link>.
            </p>
          ) : (
            <PieceRows pieces={data.in_work} />
          )}
        </section>

        <section className="section" aria-labelledby="waiting-heading">
          <h2 id="waiting-heading" className="section-title">
            Waiting for Hand-off <span className="count">{data.waiting.length}</span>
          </h2>
          {data.waiting.length === 0 ? (
            <p className="empty">Nothing waiting. A Piece you approve comes here, ready to post.</p>
          ) : (
            <PieceRows pieces={data.waiting} />
          )}
        </section>

        <div className="channel-folds">
          {stats.state.status === "failed" ? <ErrorNotice error={stats.state.error} onRetry={stats.reload} /> : null}
          {stats.state.status === "ready" ? (
            <>
              <Fold
                title="Connection"
                line={connectionLine(key, stats.state.data.connection)}
                className="channel-connection"
                open={returned !== null}
                lazy
              >
                <Later>
                  {stats.state.data.connection.kind === "none" ? (
                    <NoConnection channel={key} />
                  ) : (
                    <ConnectionBlock channel={key} data={stats.state.data} onChanged={stats.reload} />
                  )}
                </Later>
              </Fold>
              {stats.state.data.numbers ? (
                <Fold
                  title="Statistics"
                  line={numbersSummary(key, stats.state.data.numbers)}
                  className="channel-statistics"
                  open
                  lazy
                >
                  <Later>
                    <NumbersBlock channel={key} data={stats.state.data} />
                  </Later>
                </Fold>
              ) : null}
              {stats.state.data.connection.kind !== "none" ? (
                <Fold
                  title="Published Pieces"
                  line={
                    stats.state.data.pieces.length === 0
                      ? "None yet"
                      : `${stats.state.data.pieces.length} published here, with their numbers`
                  }
                  className="channel-published"
                  lazy
                >
                  <Later>
                    <PublishedPieces channel={key} pieces={stats.state.data.pieces} />
                  </Later>
                </Fold>
              ) : null}
            </>
          ) : null}
          <Fold
            title="Adaptation rules"
            line={`What a Model follows for ${data.channel.name}, beside your Voice guide${data.voice_guide_set ? "" : "; no Voice guide yet"}`}
            className="channel-rules"
          >
            {data.voice_guide_set ? null : (
              <p className="quiet-note">
                No Voice guide yet, so drafts are written plainly. <Link to="/settings#voice-guide">Write one</Link>
              </p>
            )}
            <div className="rules-list">
              {data.formats.map((format) => (
                <RulesEditor key={format.key} channel={key} format={format} />
              ))}
            </div>
          </Fold>
        </div>
      </>
    );
  }

  return (
    <article className="page page-wide channel-page" data-channel={key}>
      <ScreenTitle screen={screen} />
      <p className="purpose">{screen.purpose}</p>
      {returned === "done" ? (
        <div className="notice notice-done" role="status">
          <p>YouTube is connected. Rudcon read its numbers just now and refreshes them once a day.</p>
        </div>
      ) : null}
      {body}
    </article>
  );
}

function day(iso: string): string {
  return new Date(`${iso}T00:00`).toLocaleDateString(undefined, { day: "numeric", month: "short" });
}

// Where a Piece stands, in a few words.
function stateOf(piece: Piece): string {
  if (piece.drafting) {
    return "Being drafted…";
  }
  if (!piece.drafted) {
    return "Not drafted yet";
  }
  if (piece.status === "approved") {
    return "Approved, ready to post";
  }
  if (piece.problems.length > 0) {
    return piece.problems.length === 1 ? "Draft, 1 thing to fix" : `Draft, ${piece.problems.length} things to fix`;
  }
  if (piece.older_than_core_text) {
    return "Draft, Core text changed since";
  }
  return piece.drafted_by ? "Draft" : "Written by you";
}

function PieceRows({ pieces }: { pieces: Piece[] }) {
  return (
    <ul className="piece-rows">
      {pieces.map((piece) => (
        <li key={piece.id}>
          <Link className="piece-row" to={piecePath(piece)}>
            <span className="piece-row-format">{piece.format_name}</span>
            <span className="piece-row-idea">{piece.idea_title}</span>
            <span className="piece-row-state">{stateOf(piece)}</span>
            <span className="piece-row-day">{piece.planned_for ? `Planned for ${day(piece.planned_for)}` : ""}</span>
          </Link>
        </li>
      ))}
    </ul>
  );
}

// ── Adaptation rules ──────────────────────────────────────────────────────────────────

function RulesEditor({ channel, format }: { channel: string; format: Format }) {
  const [rules, setRules] = useState(format.rules);
  const [saved, setSaved] = useState(format.rules);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const changed = rules.trim() !== saved;
  useLeaveGuard(changed);
  const isDefault = saved === format.default_rules;

  const run = async (work: () => Promise<string>) => {
    setBusy(true);
    setError(null);
    try {
      const next = await work();
      setRules(next);
      setSaved(next);
    } catch (caught) {
      setError(asApiError(caught));
    } finally {
      setBusy(false);
    }
  };

  const id = `rules-${format.key}`;
  return (
    <div className="rules-format">
      <h3 className="rules-title">{format.name}</h3>
      <dl className="limits">
        {format.parts
          .filter((part) => part.kind !== "datetime" && part.by_model)
          .map((part) => (
            <div key={part.key}>
              <dt>{part.name}</dt>
              <dd>{limitLabel(part)}</dd>
            </div>
          ))}
        {format.min_posts ? (
          <div>
            <dt>Length</dt>
            <dd>
              {format.min_posts} to {format.max_posts} posts
            </dd>
          </div>
        ) : null}
      </dl>
      <form
        className="stack"
        onSubmit={(event) => {
          event.preventDefault();
          void run(async () => (await changeRules(channel, format.key, rules)).rules);
        }}
      >
        <div className="field field-wide">
          <label htmlFor={id}>Rules</label>
          <textarea id={id} rows={4} maxLength={8000} value={rules} onChange={(event) => setRules(event.target.value)} />
        </div>
        <div className="form-actions">
          <button type="submit" className="button button-small" disabled={busy || !changed}>
            Save the rules
          </button>
          {isDefault && !changed ? (
            <span className="hint">Rudcon's default</span>
          ) : (
            <ConfirmButton
              label="Go back to Rudcon's default"
              question="Replace your rules with Rudcon's default? Yours are not kept."
              confirm="Replace them"
              disabled={busy}
              onConfirm={() =>
                void run(async () => {
                  await resetRules(channel, format.key);
                  return format.default_rules;
                })
              }
            />
          )}
        </div>
        {error ? <ErrorNotice error={error} /> : null}
      </form>
    </div>
  );
}
