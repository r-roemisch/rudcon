import { type KeyboardEvent, type ReactNode, useState } from "react";

import { count, type Fields, type Format, type Part } from "../pieces";
import {
  cueLines,
  DEFAULT_NAME,
  initials,
  linkedInFold,
  markedStretches,
  overFrom,
  SHORT_SECONDS,
  spokenSeconds,
  withLinks,
} from "../preview";
import { Words } from "./Words";

// The Preview (docs/SPEC.md, sections 4.4 and 4.9): how a Piece will look once posted, in
// the platform's layout without its logos, drawn from the parts as they are typed. No Model
// is asked, so it costs nothing. `Preview` only shows it; `EditablePreview` is the same
// layout with what the public sees typed into it, each part over its limit marked in the
// text, with its counter beside it.

function text(fields: Fields, key: string): string {
  const value = fields[key];
  return typeof value === "string" ? value : "";
}

function posts(fields: Fields, key: string): string[] {
  const value = fields[key];
  return Array.isArray(value) ? value.filter((post) => post.trim()) : [];
}

function Avatar({ name }: { name: string }) {
  return (
    <span className="pv-avatar" aria-hidden="true">
      {initials(name)}
    </span>
  );
}

// Text with its line breaks, and web addresses shown as links.
function PostText({ value }: { value: string }) {
  return (
    <p className="pv-text">
      {withLinks(value).map((part, index) =>
        part.link ? (
          <span key={index} className="pv-link">
            {part.text}
          </span>
        ) : (
          <span key={index}>{part.text}</span>
        ),
      )}
    </p>
  );
}

function Empty({ what }: { what: string }) {
  return <p className="pv-empty">{what} shows here as you write it.</p>;
}

function XPost({ name, value, joined = false }: { name: string; value: string; joined?: boolean }) {
  return (
    <article className="pv-x-post" data-joined={joined ? "" : undefined}>
      <Avatar name={name} />
      <div className="pv-x-body">
        <p className="pv-byline">
          <strong>{name}</strong> <span className="pv-quiet">· now</span>
        </p>
        <PostText value={value} />
      </div>
    </article>
  );
}

function LinkedInPost({ name, value }: { name: string; value: string }) {
  const [open, setOpen] = useState(false);
  const fold = linkedInFold(value);
  return (
    <article className="pv-linkedin">
      <header className="pv-head">
        <Avatar name={name} />
        <p className="pv-byline">
          <strong>{name}</strong>
          <span className="pv-quiet">now</span>
        </p>
      </header>
      <PostText value={open || !fold.more ? value.trimEnd() : fold.shown} />
      {fold.more ? (
        <button type="button" className="link-button pv-more" onClick={() => setOpen(!open)}>
          {open ? "…see less" : "…see more"}
        </button>
      ) : null}
    </article>
  );
}

function Short({ name, fields }: { name: string; fields: Fields }) {
  const hook = text(fields, "hook");
  const script = text(fields, "script");
  const seconds = spokenSeconds(`${hook} ${script}`);
  const fits = seconds >= SHORT_SECONDS.least && seconds <= SHORT_SECONDS.most;
  const cues = cueLines(hook, script);
  return (
    <div className="pv-short">
      <div className="pv-frame" role="img" aria-label={`The video's first seconds: ${hook || "no hook yet"}`}>
        <p className="pv-frame-hook">{hook || "The hook"}</p>
        <div className="pv-frame-foot">
          <p className="pv-byline">
            <Avatar name={name} /> <strong>{name}</strong>
          </p>
          <p className="pv-frame-title">{text(fields, "title")}</p>
        </div>
      </div>
      {text(fields, "description") ? <PostText value={text(fields, "description")} /> : null}
      <p className={`pv-spoken${fits ? "" : " pv-spoken-off"}`}>
        About <strong>{seconds} seconds</strong> spoken
        {fits ? "" : `; the rules ask for ${SHORT_SECONDS.least} to ${SHORT_SECONDS.most}`}.
      </p>
      {cues.length > 0 ? (
        <details className="pv-cues" open>
          <summary>Cue lines for filming</summary>
          <ol>
            {cues.map((cue, index) => (
              <li key={index}>
                <span className="pv-cue-at">{cue.at}</span> {cue.text}
              </li>
            ))}
          </ol>
        </details>
      ) : null}
    </div>
  );
}

function when(value: string): string {
  const moment = new Date(value);
  return Number.isNaN(moment.getTime())
    ? "Time not set yet"
    : moment.toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
}

// A stream waiting to start, as its watch page shows it. Rudcon keeps no thumbnail, so the
// picture is a stand-in: the title on a plain background, with when it starts and who
// streams. The line under it says so.
function Livestream({ name, fields }: { name: string; fields: Fields }) {
  const title = text(fields, "title");
  const starts = when(text(fields, "scheduled_at"));
  return (
    <div className="pv-live">
      <div
        className="pv-frame pv-frame-wide"
        role="img"
        aria-label={`The stream's picture: ${title || "no title yet"}. Upcoming, ${starts}.`}
      >
        <span className="pv-badge">Upcoming · {starts}</span>
        <p className="pv-frame-headline">{title || "The title"}</p>
        <p className="pv-frame-by">
          <Avatar name={name} /> <strong>{name}</strong>
        </p>
      </div>
      <p className="pv-quiet pv-frame-note">
        A stand-in for the picture: the title on a plain background, until the stream has a thumbnail.
      </p>
      <p className="pv-live-title">{title || "The title"}</p>
      <p className="pv-byline">
        <Avatar name={name} /> <strong>{name}</strong>
      </p>
      {text(fields, "description") ? <PostText value={text(fields, "description")} /> : null}
    </div>
  );
}

function BlogPost({ fields }: { fields: Fields }) {
  const title = text(fields, "title");
  const summary = text(fields, "summary");
  return (
    <div className="pv-blog">
      <p className="pv-label">As a shared link</p>
      <div className="pv-card">
        <p className="pv-card-site">Your website</p>
        <p className="pv-card-title">{title || "The title"}</p>
        <p className="pv-quiet">{summary}</p>
      </div>
      <p className="pv-label">The page</p>
      <article className="pv-page">
        <h3 className="pv-page-title">{title || "The title"}</h3>
        {summary ? <p className="pv-page-lead">{summary}</p> : null}
        <div className="pv-page-body">
          <Words text={text(fields, "body")} />
        </div>
      </article>
    </div>
  );
}

export function Preview({ format, fields, name }: { format: Format; fields: Fields; name: string }) {
  const shownName = name.trim() || DEFAULT_NAME;
  switch (format.key) {
    case "x_post": {
      const value = text(fields, "text");
      return value.trim() ? <XPost name={shownName} value={value} /> : <Empty what="The post" />;
    }
    case "x_thread": {
      const thread = posts(fields, "posts");
      return thread.length > 0 ? (
        <div className="pv-thread">
          {thread.map((post, index) => (
            <XPost key={index} name={shownName} value={post} joined={index < thread.length - 1} />
          ))}
        </div>
      ) : (
        <Empty what="The thread" />
      );
    }
    case "linkedin_post": {
      const value = text(fields, "text");
      return value.trim() ? <LinkedInPost name={shownName} value={value} /> : <Empty what="The post" />;
    }
    case "short":
      return <Short name={shownName} fields={fields} />;
    case "livestream":
      return <Livestream name={shownName} fields={fields} />;
    case "blog_post":
      return <BlogPost fields={fields} />;
    default:
      return <Empty what="The Piece" />;
  }
}

// ── The Preview to type in ────────────────────────────────────────────────────────────

// How many of a part's characters (or words) are used, against its limit. Red when over.
export function PartCounter({ part, value, id }: { part: Part; value: string; id: string }) {
  if (part.limit === null) {
    return null;
  }
  const used = count(value, part.unit);
  const over = used > part.limit;
  const unit = part.unit === "words" ? " words" : "";
  return (
    <span id={id} className={`counter${over ? " counter-over" : ""}`}>
      {used.toLocaleString()} / {part.limit.toLocaleString()}
      {unit}
      {over ? <span className="visually-hidden"> — over the limit</span> : null}
    </span>
  );
}

export interface PreviewEditing {
  // Where the parts' ids start, so each label and counter is unique on the page.
  idBase: string;
  readOnly: boolean;
  // The part being rewritten, which waits for its new versions while the others can be
  // typed in.
  held?: { key: string; post: number | null } | null;
  set: (key: string, value: string | string[]) => void;
  // What goes under a part beside its counter: Rewrite this part, and its three versions.
  tools: (part: Part, post: number | null) => ReactNode;
  // Words selected in a part, or none (start equal to end): they can be rewritten alone.
  onSelectWords?: (part: Part, post: number | null, start: number, end: number, value: string) => void;
  onKeyDown?: (event: KeyboardEvent) => void;
}

// A text typed straight into the Preview. Underneath lies a copy of it in the same type,
// invisible, that gives the box its height and carries the marks: the words over the limit,
// and on LinkedIn the words behind "…see more".
function TypeIn({
  id,
  label,
  value,
  part,
  edit,
  onChange,
  placeholder,
  className = "",
  fold = null,
  rows = 1,
  post = null,
}: {
  id: string;
  label: string;
  value: string;
  part: Part;
  edit: PreviewEditing;
  onChange: (value: string) => void;
  placeholder: string;
  className?: string;
  fold?: number | null;
  rows?: number;
  post?: number | null;
}) {
  const held = edit.held?.key === part.key && (edit.held.post ?? null) === post;
  const marks = [
    { from: fold, kind: "folded" },
    { from: overFrom(value, part.limit, part.unit), kind: "over" },
  ];
  return (
    <div className={`pv-edit ${className}`} style={{ minHeight: `${rows}lh` }}>
      <div className="pv-edit-mirror" aria-hidden="true">
        {markedStretches(value, marks).map((stretch, index) => (
          <span key={index} className={stretch.kinds.map((kind) => `pv-${kind}`).join(" ")}>
            {stretch.text}
          </span>
        ))}
        {"​"}
      </div>
      <textarea
        id={id}
        className="pv-edit-area"
        aria-label={label}
        aria-describedby={part.limit === null ? undefined : `${id}-count`}
        value={value}
        placeholder={placeholder}
        readOnly={edit.readOnly || held}
        rows={1}
        spellCheck
        onChange={(event) => onChange(event.target.value)}
        onSelect={(event) =>
          edit.onSelectWords?.(part, post, event.currentTarget.selectionStart, event.currentTarget.selectionEnd, value)
        }
      />
    </div>
  );
}

// Under a part: its name where the layout does not show it, its tools, and its counter.
function PartFoot({
  part,
  value,
  id,
  edit,
  post = null,
  named = false,
  children,
}: {
  part: Part;
  value: string;
  id: string;
  edit: PreviewEditing;
  post?: number | null;
  named?: boolean;
  children?: ReactNode;
}) {
  return (
    <div className="pv-part-foot">
      {named ? <span className="pv-part-name">{part.name}</span> : null}
      <span className="pv-part-tools">
        {part.by_model ? edit.tools(part, post) : null}
        {children}
      </span>
      <PartCounter part={part} value={value} id={`${id}-count`} />
    </div>
  );
}

function partNamed(format: Format, key: string): Part {
  const found = format.parts.find((part) => part.key === key);
  return found ?? { key, name: key, kind: "text", what: "", limit: null, unit: "chars", by_model: true, required: false };
}

function XPostEdit({ format, fields, name, edit }: EditProps) {
  const part = partNamed(format, "text");
  const value = text(fields, "text");
  const id = `${edit.idBase}-text`;
  return (
    <article className="pv-x-post pv-typed">
      <Avatar name={name} />
      <div className="pv-x-body">
        <p className="pv-byline">
          <strong>{name}</strong> <span className="pv-quiet">· now</span>
        </p>
        <TypeIn
          id={id}
          label="The post, as X will show it"
          value={value}
          part={part}
          edit={edit}
          placeholder="What the post says"
          className="pv-text"
          rows={3}
          onChange={(next) => edit.set("text", next)}
        />
        <PartFoot part={part} value={value} id={id} edit={edit} />
      </div>
    </article>
  );
}

function XThreadEdit({ format, fields, name, edit }: EditProps) {
  const part = partNamed(format, "posts");
  const value = fields.posts;
  const list = Array.isArray(value) ? value : [];
  const setPost = (index: number, post: string) => edit.set("posts", list.map((p, i) => (i === index ? post : p)));
  const canAdd = !format.max_posts || list.length < format.max_posts;
  if (list.length === 0) {
    return (
      <div className="pv-thread-empty">
        <Empty what="The thread" />
        <button type="button" className="button button-small button-quiet" disabled={edit.readOnly} onClick={() => edit.set("posts", [""])}>
          Add a post
        </button>
      </div>
    );
  }
  return (
    <div className="pv-thread pv-typed">
      {list.map((post, index) => {
        const id = `${edit.idBase}-posts-${index}`;
        return (
          <article key={index} className="pv-x-post" data-joined={index < list.length - 1 ? "" : undefined}>
            <Avatar name={name} />
            <div className="pv-x-body">
              <p className="pv-byline">
                <strong>{name}</strong> <span className="pv-quiet">· now</span>
              </p>
              <TypeIn
                id={id}
                label={`Post ${index + 1}, as X will show it`}
                value={post}
                part={part}
                edit={edit}
                placeholder={index === 0 ? "The first post, which works on its own" : "The next post"}
                className="pv-text"
                post={index}
                onChange={(next) => setPost(index, next)}
              />
              <PartFoot part={part} value={post} id={id} edit={edit} post={index}>
                {canAdd ? (
                  <button
                    type="button"
                    className="link-button"
                    disabled={edit.readOnly || edit.held?.key === "posts"}
                    onClick={() => edit.set("posts", [...list.slice(0, index + 1), "", ...list.slice(index + 1)])}
                  >
                    Add a post after this one
                  </button>
                ) : null}
                {list.length > 1 ? (
                  <button
                    type="button"
                    className="link-button"
                    disabled={edit.readOnly || edit.held?.key === "posts"}
                    onClick={() => edit.set("posts", list.filter((_, i) => i !== index))}
                  >
                    Remove post {index + 1}
                  </button>
                ) : null}
              </PartFoot>
            </div>
          </article>
        );
      })}
    </div>
  );
}

function LinkedInEdit({ format, fields, name, edit }: EditProps) {
  const part = partNamed(format, "text");
  const value = text(fields, "text");
  const id = `${edit.idBase}-text`;
  const [folded, setFolded] = useState(false);
  const fold = linkedInFold(value);
  if (folded) {
    return (
      <div className="pv-linkedin-folded">
        <LinkedInPost name={name} value={value} />
        <button type="button" className="link-button pv-fold-switch" onClick={() => setFolded(false)}>
          Back to typing in it
        </button>
      </div>
    );
  }
  return (
    <div className="pv-linkedin-wrap">
      <article className="pv-linkedin pv-typed">
        <header className="pv-head">
          <Avatar name={name} />
          <p className="pv-byline">
            <strong>{name}</strong>
            <span className="pv-quiet">now</span>
          </p>
        </header>
        <TypeIn
          id={id}
          label="The post, as LinkedIn will show it"
          value={value}
          part={part}
          edit={edit}
          placeholder="What the post says"
          className="pv-text"
          fold={fold.more ? fold.shown.length : null}
          rows={4}
          onChange={(next) => edit.set("text", next)}
        />
        <PartFoot part={part} value={value} id={id} edit={edit} />
      </article>
      {fold.more ? (
        <p className="pv-fold-note">
          LinkedIn shows the words above the shading; the rest waits behind “…see more”.{" "}
          <button type="button" className="link-button pv-fold-switch" onClick={() => setFolded(true)}>
            Read it folded
          </button>
        </p>
      ) : null}
    </div>
  );
}

function ShortEdit({ format, fields, name, edit }: EditProps) {
  const hook = text(fields, "hook");
  const script = text(fields, "script");
  const title = text(fields, "title");
  const description = text(fields, "description");
  const seconds = spokenSeconds(`${hook} ${script}`);
  const fits = seconds >= SHORT_SECONDS.least && seconds <= SHORT_SECONDS.most;
  const cues = cueLines(hook, script);
  const id = (key: string) => `${edit.idBase}-${key}`;
  const part = (key: string) => partNamed(format, key);
  return (
    <div className="pv-short pv-typed">
      <div className="pv-frame">
        <TypeIn
          id={id("hook")}
          label="Hook, said in the first seconds"
          value={hook}
          part={part("hook")}
          edit={edit}
          placeholder="The hook"
          className="pv-frame-hook"
          rows={2}
          onChange={(next) => edit.set("hook", next)}
        />
        <div className="pv-frame-foot">
          <p className="pv-byline">
            <Avatar name={name} /> <strong>{name}</strong>
          </p>
          <TypeIn
            id={id("title")}
            label="Title, as YouTube shows it"
            value={title}
            part={part("title")}
            edit={edit}
            placeholder="The title"
            className="pv-frame-title"
            onChange={(next) => edit.set("title", next)}
          />
        </div>
      </div>
      <div className="pv-short-feet">
        <PartFoot part={part("hook")} value={hook} id={id("hook")} edit={edit} named />
        <PartFoot part={part("title")} value={title} id={id("title")} edit={edit} named />
      </div>
      <div className="pv-short-block">
        <p className="pv-label">Description</p>
        <TypeIn
          id={id("description")}
          label="Description, under the video"
          value={description}
          part={part("description")}
          edit={edit}
          placeholder="The description"
          className="pv-text"
          rows={2}
          onChange={(next) => edit.set("description", next)}
        />
        <PartFoot part={part("description")} value={description} id={id("description")} edit={edit} />
      </div>
      <div className="pv-short-block">
        <p className="pv-label">Script, said after the hook</p>
        <TypeIn
          id={id("script")}
          label="Script, said after the hook"
          value={script}
          part={part("script")}
          edit={edit}
          placeholder="The script"
          className="pv-text pv-script"
          rows={4}
          onChange={(next) => edit.set("script", next)}
        />
        <PartFoot part={part("script")} value={script} id={id("script")} edit={edit} />
      </div>
      <p className={`pv-spoken${fits ? "" : " pv-spoken-off"}`}>
        About <strong>{seconds} seconds</strong> spoken
        {fits ? "" : `; the rules ask for ${SHORT_SECONDS.least} to ${SHORT_SECONDS.most}`}.
      </p>
      {cues.length > 0 ? (
        <details className="pv-cues" open>
          <summary>Cue lines for filming</summary>
          <ol>
            {cues.map((cue, index) => (
              <li key={index}>
                <span className="pv-cue-at">{cue.at}</span> {cue.text}
              </li>
            ))}
          </ol>
        </details>
      ) : null}
    </div>
  );
}

function LivestreamEdit({ format, fields, name, edit }: EditProps) {
  const title = text(fields, "title");
  const description = text(fields, "description");
  const id = (key: string) => `${edit.idBase}-${key}`;
  const part = (key: string) => partNamed(format, key);
  return (
    <div className="pv-live pv-typed">
      <div className="pv-frame pv-frame-wide" role="img" aria-label="The stream's picture">
        <span className="pv-badge">Upcoming · {when(text(fields, "scheduled_at"))}</span>
      </div>
      <TypeIn
        id={id("title")}
        label="Title, as YouTube shows it"
        value={title}
        part={part("title")}
        edit={edit}
        placeholder="The title"
        className="pv-live-title"
        onChange={(next) => edit.set("title", next)}
      />
      <PartFoot part={part("title")} value={title} id={id("title")} edit={edit} />
      <p className="pv-byline">
        <Avatar name={name} /> <strong>{name}</strong>
      </p>
      <TypeIn
        id={id("description")}
        label="Description, under the stream"
        value={description}
        part={part("description")}
        edit={edit}
        placeholder="The description"
        className="pv-text"
        rows={3}
        onChange={(next) => edit.set("description", next)}
      />
      <PartFoot part={part("description")} value={description} id={id("description")} edit={edit} />
    </div>
  );
}

function BlogEdit({ format, fields, edit }: EditProps) {
  const title = text(fields, "title");
  const summary = text(fields, "summary");
  const id = (key: string) => `${edit.idBase}-${key}`;
  const part = (key: string) => partNamed(format, key);
  return (
    <div className="pv-blog pv-typed">
      <p className="pv-label">As a shared link</p>
      <div className="pv-card">
        <p className="pv-card-site">Your website</p>
        <TypeIn
          id={id("title")}
          label="Title, as the link card shows it"
          value={title}
          part={part("title")}
          edit={edit}
          placeholder="The title"
          className="pv-card-title"
          onChange={(next) => edit.set("title", next)}
        />
        <TypeIn
          id={id("summary")}
          label="Summary, as the link card shows it"
          value={summary}
          part={part("summary")}
          edit={edit}
          placeholder="The summary"
          className="pv-quiet"
          rows={2}
          onChange={(next) => edit.set("summary", next)}
        />
      </div>
      <div className="pv-blog-feet">
        <PartFoot part={part("title")} value={title} id={id("title")} edit={edit} named />
        <PartFoot part={part("summary")} value={summary} id={id("summary")} edit={edit} named />
      </div>
      <p className="pv-label">The page</p>
      <article className="pv-page">
        <h3 className="pv-page-title">{title || "The title"}</h3>
        {summary ? <p className="pv-page-lead">{summary}</p> : null}
        <div className="pv-page-body">
          <Words text={text(fields, "body")} />
        </div>
      </article>
      <p className="hint">The text is your Core text. Change it in the Content Workshop, then bring the changes in.</p>
    </div>
  );
}

interface EditProps {
  format: Format;
  fields: Fields;
  name: string;
  edit: PreviewEditing;
}

export function EditablePreview({
  format,
  fields,
  name,
  edit,
}: {
  format: Format;
  fields: Fields;
  name: string;
  edit: PreviewEditing;
}) {
  const props = { format, fields, name: name.trim() || DEFAULT_NAME, edit };
  let body;
  switch (format.key) {
    case "x_post":
      body = <XPostEdit {...props} />;
      break;
    case "x_thread":
      body = <XThreadEdit {...props} />;
      break;
    case "linkedin_post":
      body = <LinkedInEdit {...props} />;
      break;
    case "short":
      body = <ShortEdit {...props} />;
      break;
    case "livestream":
      body = <LivestreamEdit {...props} />;
      break;
    case "blog_post":
      body = <BlogEdit {...props} />;
      break;
    default:
      body = <Empty what="The Piece" />;
  }
  return (
    <div className="pv-editable" onKeyDown={edit.onKeyDown}>
      {body}
    </div>
  );
}
