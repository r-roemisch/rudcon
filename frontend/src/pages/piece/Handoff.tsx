import { type FormEvent, useState } from "react";
import { Link } from "react-router";

import { type ApiError, asApiError } from "../../api";
import { ErrorNotice } from "../../components/ErrorNotice";
import { Preview } from "../../components/Preview";
import {
  backToDraft,
  exportPiece,
  type PiecePageData,
  piecePath,
  type PieceQueue,
  publishPiece,
} from "../../pieces";
import { CopyButton } from "./CopyButton";
import { PieceLayout, PreviewFrame } from "./PieceLayout";
import { PlannedDay } from "./PlannedDay";
import { formatWhen, when } from "./when";

// An approved Piece's Hand-off: copy it or write its file, post it by hand, then say where it is.

const PUBLISHED_HINT: Record<string, string> = {
  website: "https://your-site.example/blog/…",
  x: "https://x.com/you/status/…",
  youtube: "https://youtube.com/shorts/…",
  linkedin: "https://www.linkedin.com/posts/…",
};

export function Handoff({ data, onChanged }: { data: PiecePageData; onChanged: () => void }) {
  const { piece, format, preview_name: name, blog_folder: blogFolder } = data;
  const [url, setUrl] = useState("");
  const [busy, setBusy] = useState<"writing" | "publishing" | "back" | null>(null);
  const [written, setWritten] = useState<string | null>(piece.exported_to);
  const [error, setError] = useState<ApiError | null>(null);
  const isBlog = piece.format === "blog_post";

  const run = async (kind: "writing" | "publishing" | "back", work: () => Promise<void>) => {
    setBusy(kind);
    setError(null);
    try {
      await work();
    } catch (caught) {
      setError(asApiError(caught));
    } finally {
      setBusy(null);
    }
  };

  const publish = (event: FormEvent) => {
    event.preventDefault();
    void run("publishing", async () => {
      await publishPiece(piece.id, url);
      onChanged();
    });
  };

  // Each part to copy, a thread's posts one by one; a time is shown, not copied.
  const copies: { label: string; text: string; copy: boolean }[] = [];
  for (const part of format.parts) {
    const value = piece.fields[part.key];
    if (part.kind === "posts") {
      (Array.isArray(value) ? value : [])
        .filter((post) => post.trim())
        .forEach((post, index) => copies.push({ label: `Post ${index + 1}`, text: post, copy: true }));
    } else if (typeof value === "string" && value.trim()) {
      const isTime = part.kind === "datetime";
      copies.push({ label: part.name, text: isTime ? formatWhen(value) : value.trim(), copy: !isTime });
    }
  }
  const single = copies.length === 1 && copies[0]!.copy;

  const main = (
    <div className="pp-work">
      <p className="pp-hint">This is how it will look once posted.</p>
      <PreviewFrame format={format}>
        <div className="pp-preview-shown">
          <Preview format={format} fields={piece.fields} name={name} />
        </div>
      </PreviewFrame>
      <p className="pp-status">
        <span>Approved {when(piece.approved_at)}</span>
      </p>
    </div>
  );

  const panel = (
    <div className="pp-panel-stack">
      <p className="pp-done" role="status">
        Approved. {isBlog ? "Write the file, publish the site" : "Post it yourself"}, then say where it is.
      </p>
      {isBlog ? (
        <div className="pp-file">
          {blogFolder ? null : (
            <p className="hint">
              Choose the Blog post folder in <Link to="/settings#blog-folder">Settings</Link> first.
            </p>
          )}
          <button
            type="button"
            className="button pp-wide pp-primary"
            disabled={busy !== null}
            onClick={() =>
              void run("writing", async () => {
                const result = await exportPiece(piece.id);
                setWritten(result.path);
              })
            }
          >
            {written ? "Write the Markdown file again" : "Write the Markdown file"}
          </button>
          {written ? (
            <p className="save-state save-saved" role="status">
              Written to <code>{written}</code>
            </p>
          ) : null}
        </div>
      ) : single ? (
        <CopyButton
          text={copies[0]!.text}
          label={`Copy the ${format.parts[0]!.name.toLowerCase()}`}
          className="button pp-wide pp-primary"
          idle={`Copy the ${format.parts[0]!.name.toLowerCase()}`}
        />
      ) : (
        <ul className="pp-copies">
          {copies.map((item) => (
            <li key={item.label}>
              <span className="pp-copy-name">{item.label}</span>
              {item.copy ? (
                <CopyButton text={item.text} label={`Copy ${item.label.startsWith("Post") ? item.label.toLowerCase() : `the ${item.label.toLowerCase()}`}`} />
              ) : (
                <span className="hint">{item.text}</span>
              )}
            </li>
          ))}
        </ul>
      )}

      <form className="publish-form pp-publish" onSubmit={publish}>
        <label htmlFor={`url-${piece.id}`}>Where it is published</label>
        <input
          id={`url-${piece.id}`}
          type="url"
          inputMode="url"
          value={url}
          spellCheck={false}
          placeholder={PUBLISHED_HINT[piece.channel]}
          onChange={(event) => setUrl(event.target.value)}
          required
        />
        <button type="submit" className="button button-quiet pp-wide" disabled={busy !== null || !url.trim()}>
          Mark published
        </button>
        <p className="hint">Once it is live. The Piece then moves to the Archive.</p>
      </form>

      <button
        type="button"
        className="pp-quiet-button"
        disabled={busy !== null}
        onClick={() =>
          void run("back", async () => {
            await backToDraft(piece.id);
            onChanged();
          })
        }
      >
        Back to draft
      </button>
      <PlannedDay piece={piece} onChanged={onChanged} />
      <NextPieceLink queue={data.queue} />
      {error ? <ErrorNotice error={error} /> : null}
    </div>
  );

  return <PieceLayout main={main} panel={panel} />;
}

// Next Piece, in the Hand-off panel: one click on, without posting this one first.
function NextPieceLink({ queue }: { queue: PieceQueue }) {
  if (queue.next === null) {
    return null;
  }
  return (
    <Link className="pp-next-link" to={piecePath(queue.next)}>
      Next Piece: {queue.next.format_name}
    </Link>
  );
}
