import { PartCounter } from "../../components/Preview";
import type { Format, Part } from "../../pieces";
import { RewriteChoices } from "./RewriteChoices";

// One part of a Piece as a field with its counter, as the Fields view and the panel show it.
export function PartEditor({
  pieceId,
  part,
  format,
  value,
  readOnly,
  onChange,
  rewrite,
  onRewrite,
  onPick,
  onKeep,
}: {
  pieceId: number;
  part: Part;
  format: Format;
  value: string | string[] | undefined;
  readOnly: boolean;
  onChange: (value: string | string[]) => void;
  // This part's rewrite, when one was asked for: null while its versions are being written.
  rewrite: { post: number | null; options: string[] | null } | null;
  onRewrite: (post: number | null) => void;
  onPick: (text: string) => void;
  onKeep: () => void;
}) {
  const id = `piece-${pieceId}-${part.key}`;
  const text = typeof value === "string" ? value : "";
  // Parts a Model writes can be rewritten; a Blog post's text and a time cannot.
  const rewritable = part.by_model && part.kind !== "datetime";
  const rewriteFor = (post: number | null) =>
    rewrite !== null && rewrite.post === post ? (
      rewrite.options === null ? (
        <p className="hint" role="status">
          Writing three versions…
        </p>
      ) : (
        <RewriteChoices part={part} options={rewrite.options} onPick={onPick} onKeep={onKeep} />
      )
    ) : null;

  if (!part.by_model && part.kind === "text") {
    // A Blog post's text is the Core text itself; it is changed in the Content Workshop.
    const words = text.split(/\s+/).filter(Boolean).length;
    return (
      <details className="part part-fixed">
        <summary>
          <span className="part-name">{part.name}</span>{" "}
          <span className="hint">
            Your Core text, {words.toLocaleString()} words. Change it in the Content Workshop.
          </span>
        </summary>
        <div className="writing-block">{text}</div>
      </details>
    );
  }

  if (part.kind === "posts") {
    const posts = Array.isArray(value) ? value : [];
    const setPost = (index: number, post: string) => onChange(posts.map((p, i) => (i === index ? post : p)));
    const canAdd = !format.max_posts || posts.length < format.max_posts;
    return (
      <fieldset className="part part-posts">
        <legend className="part-name">{part.name}</legend>
        <ol className="posts">
          {posts.map((post, index) => {
            const postId = `${id}-${index}`;
            return (
              <li key={index} className="post">
                <div className="part-label">
                  <label htmlFor={postId}>Post {index + 1}</label>
                  <PartCounter part={part} value={post} id={`${postId}-count`} />
                </div>
                <textarea
                  id={postId}
                  className="writing-field"
                  rows={3}
                  value={post}
                  readOnly={readOnly}
                  aria-describedby={`${postId}-count`}
                  onChange={(event) => setPost(index, event.target.value)}
                />
                <div className="post-actions">
                  <button
                    type="button"
                    className="link-button"
                    disabled={readOnly || !post.trim()}
                    onClick={() => onRewrite(index)}
                  >
                    Rewrite this post
                  </button>
                  <button
                    type="button"
                    className="link-button"
                    disabled={readOnly}
                    onClick={() => onChange([...posts.slice(0, index + 1), "", ...posts.slice(index + 1)])}
                  >
                    Add a post after this one
                  </button>
                  {posts.length > 1 ? (
                    <button
                      type="button"
                      className="link-button"
                      disabled={readOnly}
                      onClick={() => onChange(posts.filter((_, i) => i !== index))}
                    >
                      Remove post {index + 1}
                    </button>
                  ) : null}
                </div>
                {rewriteFor(index)}
              </li>
            );
          })}
        </ol>
        {posts.length === 0 && canAdd ? (
          <button type="button" className="button button-small button-quiet" onClick={() => onChange([""])}>
            Add a post
          </button>
        ) : null}
      </fieldset>
    );
  }

  if (part.kind === "datetime") {
    return (
      <div className="part">
        <div className="part-label">
          <label htmlFor={id} className="part-name">
            {part.name}
          </label>
          <span className="hint">{part.required ? "" : "Optional"}</span>
        </div>
        <input
          id={id}
          type="datetime-local"
          className="part-when"
          value={text}
          readOnly={readOnly}
          onChange={(event) => onChange(event.target.value)}
        />
      </div>
    );
  }

  return (
    <div className="part">
      <div className="part-label">
        <label htmlFor={id} className="part-name">
          {part.name}
        </label>
        <PartCounter part={part} value={text} id={`${id}-count`} />
      </div>
      {part.kind === "line" ? (
        <input
          id={id}
          className="writing-field"
          value={text}
          readOnly={readOnly}
          aria-describedby={part.limit === null ? undefined : `${id}-count`}
          onChange={(event) => onChange(event.target.value)}
        />
      ) : (
        <textarea
          id={id}
          className="writing-field"
          rows={4}
          value={text}
          readOnly={readOnly}
          aria-describedby={part.limit === null ? undefined : `${id}-count`}
          onChange={(event) => onChange(event.target.value)}
        />
      )}
      {rewritable ? (
        <div className="post-actions">
          <button type="button" className="link-button" disabled={readOnly} onClick={() => onRewrite(null)}>
            Rewrite this part
          </button>
        </div>
      ) : null}
      {rewriteFor(null)}
    </div>
  );
}
