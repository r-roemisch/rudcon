import { useState } from "react";

import type { Fields, Format } from "../pieces";
import {
  cueLines,
  DEFAULT_NAME,
  initials,
  linkedInFold,
  SHORT_SECONDS,
  spokenSeconds,
  withLinks,
} from "../preview";
import { Words } from "./Words";

// The Preview (docs/SPEC.md, section 4.4): how a Piece will look once posted, in the
// platform's layout without its logos, drawn from the parts as they are typed. No Model is
// asked, so it costs nothing.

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

function Livestream({ name, fields }: { name: string; fields: Fields }) {
  return (
    <div className="pv-live">
      <div className="pv-frame pv-frame-wide" role="img" aria-label="The stream's picture">
        <span className="pv-badge">Upcoming · {when(text(fields, "scheduled_at"))}</span>
      </div>
      <p className="pv-live-title">{text(fields, "title") || "The title"}</p>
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
