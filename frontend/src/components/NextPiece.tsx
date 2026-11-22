import { Link } from "react-router";

import { type PieceQueue, piecePath, type QueuedPiece, queueCount } from "../pieces";

// Next Piece (docs/SPEC.md, section 4.9): the Pieces waiting for the Author, across all
// Channels, one after another. The arrows go to the one before and the one after; the count
// says where this one is.

const named = (piece: QueuedPiece) => `${piece.format_name} from ${piece.idea_title}`;

export function PieceQueueNav({ queue }: { queue: PieceQueue }) {
  const { previous, next } = queue;
  if (next === null) {
    return (
      <p className="piece-queue piece-queue-empty" role="status">
        {queue.total === 0 ? "Nothing else is waiting." : "No other Piece is waiting."}
      </p>
    );
  }
  return (
    <nav className="piece-queue" aria-label="Pieces waiting">
      {previous ? (
        <Link className="queue-arrow" to={piecePath(previous)} aria-label={`Previous Piece: ${named(previous)}`}>
          <span aria-hidden="true">←</span>
        </Link>
      ) : null}
      <span className="queue-count">{queueCount(queue)}</span>
      <Link className="queue-arrow" to={piecePath(next)} aria-label={`Following Piece: ${named(next)}`}>
        <span aria-hidden="true">→</span>
      </Link>
      <Link className="button button-quiet queue-next" to={piecePath(next)} title={named(next)}>
        Next Piece
      </Link>
    </nav>
  );
}

// After Mark published: the next Piece, named, as the one button that leads on.
export function NextPieceOffer({ queue }: { queue: PieceQueue }) {
  const { next } = queue;
  if (next === null) {
    return <p className="hint">Nothing else is waiting for you.</p>;
  }
  const more = queue.total - 1;
  return (
    <div className="next-offer">
      <Link className="button next-offer-button" to={piecePath(next)}>
        Next Piece: {next.format_name}
      </Link>
      <span className="hint">
        From {next.idea_title}.{" "}
        {more <= 0 ? "" : more === 1 ? "1 more is waiting after it." : `${more} more are waiting after it.`}
      </span>
    </div>
  );
}
