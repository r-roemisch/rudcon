import { Link } from "react-router";

import { CloseIdea } from "../../components/CloseIdea";
import { NextPieceOffer } from "../../components/NextPiece";
import { Preview } from "../../components/Preview";
import type { PiecePageData } from "../../pieces";
import { PieceLayout, PreviewFrame } from "./PieceLayout";
import { when } from "./when";

// A published Piece: how it looks, where it is, and what comes next.
export function Published({ data, onChanged }: { data: PiecePageData; onChanged: () => void }) {
  const { piece, format, preview_name: name, queue, idea } = data;
  return (
    <PieceLayout
      main={
        <div className="pp-work">
          <PreviewFrame format={format}>
            <div className="pp-preview-shown">
              <Preview format={format} fields={piece.fields} name={name} />
            </div>
          </PreviewFrame>
          {piece.url ? (
            <p className="pp-status">
              <span>
                At{" "}
                <a href={piece.url} target="_blank" rel="noopener noreferrer">
                  {piece.url}
                </a>
              </span>
            </p>
          ) : null}
        </div>
      }
      panel={
        <div className="pp-panel-stack">
          <div className="notice notice-done pp-notice" role="status">
            <p>
              Published {when(piece.published_at)}. It is in the{" "}
              <Link to={`/archive#idea-${piece.idea_id}`}>Archive</Link>, with its numbers.
            </p>
          </div>
          <NextPieceOffer queue={queue} />
          {idea.status === "open" && idea.pieces_left === 0 ? (
            <div className="last-piece">
              <p>That was the last Piece of this Idea. If nothing more will come of it:</p>
              <CloseIdea ideaId={piece.idea_id} className="button button-quiet" onClosed={onChanged} />
            </div>
          ) : null}
        </div>
      }
    />
  );
}
