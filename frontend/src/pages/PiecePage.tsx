import { Fragment, useEffect } from "react";
import { Link, useNavigate, useParams } from "react-router";

import { ErrorNotice } from "../components/ErrorNotice";
import { PieceQueueNav } from "../components/NextPiece";
import { ReloadFailed } from "../components/ReloadFailed";
import { piecePath, readPiecePage } from "../pieces";
import type { Screen } from "../screens";
import { useLoad } from "../useLoad";
import { usePoll } from "../usePoll";
import { DraftWork } from "./piece/DraftWork";
import { Handoff } from "./piece/Handoff";
import { PieceStart } from "./piece/PieceStart";
import { Published } from "./piece/Published";
import { Loading } from "../components/Loading";

// A Piece's own page (docs/SPEC.md, sections 4.4 and 4.9). The Preview is the main part,
// as wide as its platform shows it, and what the public sees is typed into it; Fields shows
// the same Piece as one field per part instead. The panel on the right stays in view: what
// must be fixed, the quick redrafts and Approve, the rest behind More; once approved, the
// Hand-off. Next Piece goes on to the next Piece waiting, on any Channel.
//
// The Piece in each of its states is in ./piece: not drafted yet, a draft, the Hand-off, published.

const isMac = typeof navigator !== "undefined" && /Mac|iPhone|iPad/.test(navigator.platform);

function inTextField(target: EventTarget | null): boolean {
  return target instanceof HTMLTextAreaElement || target instanceof HTMLInputElement;
}

export function PiecePage({ screen }: { screen: Screen }) {
  const id = Number(useParams().pieceId);
  const page = useLoad(() => readPiecePage(id), [id]);
  const navigate = useNavigate();
  const ready = page.state.status === "ready";
  // A draft asked for elsewhere, such as in the Content Workshop, shows up when it is ready.
  // So does the reading of a new draft for whether it sounds AI-written.
  usePoll(
    ready && page.state.status === "ready" && (page.state.data.piece.drafting || page.state.data.piece.ai_reading),
    page.reload,
  );

  // Alt+Right opens the next Piece waiting, Alt+Left the one before. On a Mac, Option with
  // an arrow moves by word inside a text, so there it is left to the text.
  const queue = page.state.status === "ready" ? page.state.data.queue : null;
  useEffect(() => {
    if (queue === null) {
      return undefined;
    }
    const onKey = (event: globalThis.KeyboardEvent) => {
      if (!event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) {
        return;
      }
      if (isMac && inTextField(event.target)) {
        return;
      }
      const to = event.key === "ArrowRight" ? queue.next : event.key === "ArrowLeft" ? queue.previous : null;
      if (to) {
        event.preventDefault();
        navigate(piecePath(to));
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [queue, navigate]);

  let body;
  if (page.state.status === "failed") {
    body = <ErrorNotice error={page.state.error} onRetry={page.reload} />;
  } else if (page.state.status === "loading") {
    body = <Loading />;
  } else {
    const data = page.state.data;
    const { piece, format } = data;
    const toChannel = () => navigate(screen.path);
    let work;
    if (piece.status === "published") {
      work = <Published data={data} onChanged={page.reload} />;
    } else if (!piece.drafted) {
      work = <PieceStart data={data} onChanged={page.reload} onWithdrawn={toChannel} />;
    } else if (piece.status === "draft") {
      work = <DraftWork data={data} onChanged={page.reload} onWithdrawn={toChannel} />;
    } else {
      work = <Handoff data={data} onChanged={page.reload} />;
    }
    body = (
      <>
        <ReloadFailed error={page.state.reloadError} onRetry={page.reload} />
        <title>{`${format.name}: ${piece.idea_title} – Rudcon`}</title>
        <header className="pp-head">
          <h1 className="pp-title">
            <span className="channel-dot" aria-hidden="true" /> {format.name} <span className="pp-title-from">from</span>{" "}
            <Link to={`/workshop/${piece.idea_id}`}>{piece.idea_title}</Link>
          </h1>
          <PieceQueueNav queue={data.queue} />
        </header>
        {/* Next Piece may open another Piece of the same Channel: its editor starts afresh. */}
        <Fragment key={piece.id}>{work}</Fragment>
      </>
    );
  }

  return (
    <article className="piece-page" data-channel={screen.channel}>
      <p className="back">
        <Link to={screen.path}>Back to {screen.name}</Link>
      </p>
      {body}
    </article>
  );
}
