import { useEffect, useRef, useState } from "react";

import { type ApiError, asApiError } from "../api";
import {
  askCouncil,
  type CouncilPage,
  discardRound,
  type Estimate,
  estimateRound,
  letThemDiscuss,
  makerOf,
  readCouncil,
  resumeRound,
  retrySeat,
  retrySummary,
  type Round,
  type Said,
  seatLetter,
  usd,
  verdictLine,
} from "../council";
import { usePoll } from "../usePoll";
import { Words } from "./Words";
import { ConfirmButton } from "./ConfirmButton";
import { ErrorNotice } from "./ErrorNotice";
import { Thumbs } from "./Thumbs";

// The Council in the Content Workshop (docs/SPEC.md, sections 4.3 and 6.5): ask a question,
// let them discuss if the opinions deserve it, and insert the chair's proposals. A round
// shows the chair's summary first; each member is one line, its face, its Model and maker
// and its verdict, that opens on a click to the whole answer. While a round runs, each
// member's line appears as soon as that member has answered. A follow-up question starts
// another round.

export function CouncilPanel({ ideaId, onInsert }: { ideaId: number; onInsert: (text: string) => void }) {
  const [page, setPage] = useState<CouncilPage | null>(null);
  const [question, setQuestion] = useState("");
  const [chosen, setChosen] = useState<Set<number>>(new Set());
  const [strong, setStrong] = useState(false);
  const [estimate, setEstimate] = useState<Estimate | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<ApiError | null>(null);

  useEffect(() => {
    let current = true;
    readCouncil(ideaId).then(
      (loaded) => {
        if (current) {
          setPage(loaded);
          setChosen(new Set(loaded.seats.map((s) => s.seat)));
          setEstimate(loaded.estimate);
        }
      },
      (caught: unknown) => current && setError(asApiError(caught)),
    );
    return () => {
      current = false;
    };
  }, [ideaId]);

  useEffect(() => {
    if (!page) {
      return;
    }
    let current = true;
    estimateRound(ideaId, [...chosen], strong).then(
      (value) => current && setEstimate(value),
      () => undefined,
    );
    return () => {
      current = false;
    };
  }, [chosen, strong, ideaId, page]);

  // A round still answering is looked at again every second, so each member's answer shows
  // as soon as it is there: while this screen waits for the round itself, and after a reload.
  // What a look brings is dropped when the round's own answer has arrived meanwhile.
  const answering = page?.rounds.some((r) => r.status === "opinions" || r.status === "discussing") ?? false;
  const settled = useRef(0);
  usePoll(
    answering || busy === "ask" || busy === "discuss",
    () => {
      const asked = settled.current;
      readCouncil(ideaId).then(
        (seen) => {
          if (settled.current === asked) setPage(seen);
        },
        () => undefined,
      );
    },
    1000,
  );

  const run = async (kind: string, work: () => Promise<CouncilPage>) => {
    setBusy(kind);
    setError(null);
    try {
      const answered = await work();
      settled.current += 1;
      setPage(answered);
      if (kind === "ask") {
        setQuestion("");
      }
    } catch (caught) {
      setError(asApiError(caught));
      settled.current += 1;
      // Show where the rounds stand now: a round that broke waits to be resumed.
      readCouncil(ideaId).then(setPage, () => undefined);
    } finally {
      setBusy(null);
    }
  };

  if (!page) {
    return error ? <ErrorNotice error={error} /> : null;
  }
  const toggle = (seat: number) => {
    const next = new Set(chosen);
    if (next.has(seat)) {
      next.delete(seat);
    } else {
      next.add(seat);
    }
    setChosen(next);
  };
  const working = busy !== null || answering;

  return (
    <section className="council" aria-labelledby="council-heading">
      <h2 id="council-heading" className="section-title visually-hidden">
        The Council
      </h2>
      <p className="council-lead">
        Several Models answer at once, each from its own stance. They answer alone first; you decide whether they
        discuss.
      </p>

      {page.rounds.map((round) => (
        <RoundView
          key={round.id}
          round={round}
          estimate={estimate}
          busy={busy}
          onInsert={onInsert}
          onAct={(kind, work) => void run(kind, work)}
        />
      ))}

      <div className="council-ask">
        <label htmlFor={`council-${ideaId}`} className="part-name">
          {page.rounds.length ? "A follow-up question" : "Your question"}
        </label>
        <textarea
          id={`council-${ideaId}`}
          rows={2}
          maxLength={4000}
          value={question}
          placeholder="For example: Is this worth a reader's time, and what is missing?"
          onChange={(event) => setQuestion(event.target.value)}
        />
        <details className="council-seats">
          <summary>
            {chosen.size === page.seats.length
              ? `All ${page.seats.length} seats`
              : `${chosen.size} of ${page.seats.length} seats`}{" "}
            · {strong ? "strong" : "small"} Models <span className="council-seats-change">Change</span>
          </summary>
          <fieldset className="chat-tools">
            <legend className="visually-hidden">Seats that take part</legend>
            {page.seats.map((seat) => (
              <label key={seat.seat} className="chip" title={seat.stance}>
                <input type="checkbox" checked={chosen.has(seat.seat)} onChange={() => toggle(seat.seat)} />
                <span>
                  {seat.name} ({strong ? seat.strong_model_name : seat.model_name}
                  {seat.chair ? ", chair" : ""})
                </span>
              </label>
            ))}
          </fieldset>
          <label className="council-strong">
            <input type="checkbox" checked={strong} onChange={() => setStrong(!strong)} />
            Strong Models for this question
          </label>
        </details>
        <div className="form-actions">
          <button
            type="button"
            className="button"
            disabled={working || !question.trim() || chosen.size === 0}
            onClick={() => void run("ask", () => askCouncil(ideaId, question, [...chosen], strong))}
          >
            {busy === "ask" ? "The Council is answering…" : "Ask the Council"}
          </button>
          {estimate ? (
            <span className="hint">
              Opinions cost {usd(estimate.opinions_usd)}; a discussion {usd(estimate.discussion_usd)} more.
            </span>
          ) : null}
        </div>
      </div>
      {error ? <ErrorNotice error={error} /> : null}
    </section>
  );
}

// A seat's face: the letter of its stance on the seat's own colour, the same in every round.
function SeatFace({ seat, name }: { seat: number; name: string }) {
  return (
    <span className="seat-face" data-seat={seat} aria-hidden="true">
      {seatLetter(name)}
    </span>
  );
}

// Whose Model a seat speaks with: the Model, and who made it.
function modelLine(modelName: string, model: string): string {
  const maker = makerOf(model);
  return maker && !modelName.toLowerCase().includes(maker.toLowerCase()) ? `${modelName}, ${maker}` : modelName;
}

function SaidCard({
  said,
  stance,
  onRetry,
  busy,
  roundId,
  sub,
}: {
  said: Said;
  stance?: string;
  onRetry?: () => void;
  busy: boolean;
  roundId: number;
  sub: string;
}) {
  const failed = said.status !== "done";
  return (
    <details className="council-card" data-status={said.status} open={failed ? true : undefined}>
      <summary className="council-card-line">
        <SeatFace seat={said.seat} name={said.name} />
        <span className="council-card-who">
          <strong className="council-card-name">{said.name}</strong>
          <span className="council-card-model">{modelLine(said.model_name, said.model)}</span>
        </span>
        <span className="council-card-verdict">{failed ? "could not answer" : verdictLine(said.text)}</span>
      </summary>
      <div className="council-card-body">
        {stance ? <p className="council-card-stance">{stance}</p> : null}
        {failed ? null : (
          <p className="council-card-head">
            <Thumbs target="council_round" targetId={roundId} sub={sub} initial={said.thumb} />
          </p>
        )}
        {failed ? (
          <>
            <p className="row-error">{said.error}</p>
            {onRetry ? (
              <button type="button" className="button button-small button-quiet" disabled={busy} onClick={onRetry}>
                Ask {said.name} again
              </button>
            ) : null}
          </>
        ) : (
          <div className="council-card-text">
            <Words text={said.text} />
          </div>
        )}
      </div>
    </details>
  );
}

// The members that have not answered yet, each on its own line, while a round runs.
function Waiting({ seats, spoke, doing }: { seats: Round["seats"]; spoke: Said[]; doing: string }) {
  const done = new Set(spoke.map((said) => said.seat));
  return (
    <>
      {seats
        .filter((seat) => !done.has(seat.seat))
        .map((seat) => (
          <div key={seat.seat} className="council-card council-card-waiting">
            <div className="council-card-line">
              <SeatFace seat={seat.seat} name={seat.name} />
              <span className="council-card-who">
                <strong className="council-card-name">{seat.name}</strong>
              </span>
              <span className="council-card-verdict">{doing}…</span>
            </div>
          </div>
        ))}
    </>
  );
}

function RoundView({
  round,
  estimate,
  busy,
  onInsert,
  onAct,
}: {
  round: Round;
  estimate: Estimate | null;
  busy: string | null;
  onInsert: (text: string) => void;
  onAct: (kind: string, work: () => Promise<CouncilPage>) => void;
}) {
  const summary = round.summary;
  const stances = new Map(round.seats.map((seat) => [seat.seat, seat.stance]));
  const chair = round.seats.find((seat) => seat.chair);
  return (
    <article className="council-round">
      <p className="council-question">
        <span className="quiet">You asked{round.strong ? " the strong Models" : ""}:</span> {round.question}
      </p>
      {round.status === "opinions" || round.status === "discussing" ? (
        <p className="council-working" role="status">
          {round.status === "opinions" ? "The members are answering…" : "They are discussing…"}
        </p>
      ) : null}
      {round.status === "interrupted" ? (
        <div className="notice notice-warn">
          <p>Rudcon stopped during this round. Resume it, or discard it.</p>
          <div className="notice-actions">
            <button type="button" className="button button-small" onClick={() => onAct("resume", () => resumeRound(round.id))}>
              Resume
            </button>
            <ConfirmButton
              label="Discard"
              question="Discard this round? What the members said is deleted."
              confirm="Discard it"
              disabled={busy !== null}
              onConfirm={() => onAct("discard", () => discardRound(round.id))}
            />
          </div>
        </div>
      ) : null}
      {summary.status === "done" ? (
        <div className="council-summary">
          <h3 className="council-stage council-chair">
            {chair ? <SeatFace seat={chair.seat} name={chair.name} /> : null}
            <span>
              The chair's summary <span className="quiet">{summary.name}</span>
            </span>
          </h3>
          {summary.agreements?.length ? (
            <div className="council-points" data-kind="agree">
              <p className="part-name">They agree</p>
              <ul>
                {summary.agreements.map((item, i) => (
                  <li key={i}>{item}</li>
                ))}
              </ul>
            </div>
          ) : null}
          {summary.disagreements?.length ? (
            <div className="council-points" data-kind="open">
              <p className="part-name">Still open</p>
              <ul>
                {summary.disagreements.map((item, i) => (
                  <li key={i}>{item}</li>
                ))}
              </ul>
            </div>
          ) : null}
          {summary.proposals?.map((proposal, i) => (
            <div key={i} className="chat-insert">
              <p className="chat-insert-label">{proposal.label}</p>
              <div className="writing-block">{proposal.text}</div>
              <button type="button" className="button button-small" onClick={() => onInsert(proposal.text)}>
                Insert
              </button>
            </div>
          ))}
        </div>
      ) : summary.status === "failed" ? (
        <div className="council-summary-failed">
          <p className="row-error">The chair could not write the summary: {summary.error}</p>
          {round.status === "done" ? (
            <button
              type="button"
              className="button button-small button-quiet"
              disabled={busy !== null}
              onClick={() => onAct("summary", () => retrySummary(round.id))}
            >
              {busy === "summary" ? "The chair is writing…" : "Ask the chair again"}
            </button>
          ) : null}
        </div>
      ) : null}
      <h3 className="council-stage">Opinions</h3>
      <div className="council-cards">
        {round.opinions.map((said) => (
          <SaidCard
            key={said.seat}
            said={said}
            stance={stances.get(said.seat)}
            busy={busy !== null}
            roundId={round.id}
            sub={String(said.seat)}
            onRetry={round.status === "ready" ? () => onAct("retry", () => retrySeat(round.id, said.seat)) : undefined}
          />
        ))}
        {round.status === "opinions" ? <Waiting seats={round.seats} spoke={round.opinions} doing="answering" /> : null}
      </div>
      {round.status === "ready" ? (
        <div className="form-actions council-next">
          <button type="button" className="button" disabled={busy !== null} onClick={() => onAct("discuss", () => letThemDiscuss(round.id))}>
            {busy === "discuss" ? "They are discussing…" : "Let them discuss"}
          </button>
          {estimate ? <span className="hint">Costs {usd(estimate.discussion_usd)}.</span> : null}
        </div>
      ) : null}
      {round.replies.length > 0 || round.status === "discussing" ? (
        <>
          <h3 className="council-stage">Discussion</h3>
          <div className="council-cards">
            {round.status === "discussing" ? (
              <Waiting
                seats={round.seats.filter((seat) => round.opinions.some((o) => o.seat === seat.seat && o.status === "done"))}
                spoke={round.replies}
                doing="replying"
              />
            ) : null}
            {round.replies.map((said) => (
              <SaidCard
                key={said.seat}
                said={said}
                stance={stances.get(said.seat)}
                busy={busy !== null}
                roundId={round.id}
                sub={`${said.seat}r`}
                onRetry={round.status === "done" ? () => onAct("retry", () => retrySeat(round.id, said.seat)) : undefined}
              />
            ))}
          </div>
        </>
      ) : null}
      {round.status === "done" || round.status === "ready" ? (
        <span className="council-discard">
          <ConfirmButton
            label="Remove this round"
            className="link-button"
            question="Remove this round? What the members said is deleted."
            confirm="Remove it"
            disabled={busy !== null}
            onConfirm={() => onAct("discard", () => discardRound(round.id))}
          />
        </span>
      ) : null}
    </article>
  );
}
