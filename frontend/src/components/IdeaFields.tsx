import { useState } from "react";

import { ApiError } from "../api";
import { changeIdea, type Idea, type IdeaLink } from "../ideas";
import { safeHref, sourceLabel, type Subject } from "../knowledge";
import { useLeaveGuard } from "../useLeaveGuard";

// An Idea's words, note, Subject and links, as typed but not yet saved. Ideas edits them in
// place in its list, Deciding beside the Judge. Moving an Idea on (to Deciding, back to Ideas,
// into the Workshop) saves what was typed first, with `keep`.

export interface IdeaEdits {
  idea: Idea;
  title: string;
  setTitle: (title: string) => void;
  note: string;
  setNote: (note: string) => void;
  subjectId: number | null;
  setSubjectId: (id: number | null) => void;
  links: IdeaLink[];
  setLinks: (links: IdeaLink[]) => void;
  newLink: string;
  setNewLink: (url: string) => void;
  edited: boolean;
  // Saves what was typed, with `links` instead of the typed links when given; returns the
  // Idea as saved, or null when there was nothing to save.
  keep: (links?: IdeaLink[]) => Promise<Idea | null>;
  release: () => void;
}

export function useIdeaEdits(idea: Idea): IdeaEdits {
  const [title, setTitle] = useState(idea.title);
  const [note, setNote] = useState(idea.note);
  const [subjectId, setSubjectId] = useState<number | null>(idea.subject_id);
  const [links, setLinks] = useState<IdeaLink[]>(idea.links);
  const [newLink, setNewLink] = useState("");
  const edited =
    title !== idea.title ||
    note !== idea.note ||
    subjectId !== idea.subject_id ||
    JSON.stringify(links) !== JSON.stringify(idea.links);
  const release = useLeaveGuard(edited || newLink.trim() !== "");
  const keep = async (given?: IdeaLink[]) => {
    if (!edited && !given) {
      return null;
    }
    if (given) {
      setLinks(given);
    }
    return changeIdea(idea.id, { title, note, subject_id: subjectId, links: given ?? links });
  };
  return {
    idea, title, setTitle, note, setNote, subjectId, setSubjectId, links, setLinks, newLink, setNewLink,
    edited, keep, release,
  };
}

export function IdeaFields({
  edits,
  subjects,
  onError,
}: {
  edits: IdeaEdits;
  subjects: Subject[];
  onError: (error: ApiError | null) => void;
}) {
  const id = edits.idea.id;
  const addLink = () => {
    const url = edits.newLink.trim();
    if (!url) {
      return;
    }
    if (!/^https?:\/\//i.test(url)) {
      onError(new ApiError("invalid_input", "A link starts with http:// or https://.", false));
      return;
    }
    edits.setLinks([...edits.links, { url, title: "" }]);
    edits.setNewLink("");
    onError(null);
  };
  return (
    <>
      <div className="field">
        <label htmlFor={`idea-title-${id}`}>Idea</label>
        <input
          id={`idea-title-${id}`}
          value={edits.title}
          maxLength={300}
          onChange={(event) => edits.setTitle(event.target.value)}
          required
        />
      </div>
      <div className="field">
        <label htmlFor={`idea-note-${id}`}>Note</label>
        <textarea
          id={`idea-note-${id}`}
          rows={4}
          value={edits.note}
          placeholder="What you have in mind, who it is for, where it came from."
          onChange={(event) => edits.setNote(event.target.value)}
        />
      </div>
      <div className="field">
        <label htmlFor={`idea-subject-${id}`}>Subject</label>
        <select
          id={`idea-subject-${id}`}
          value={edits.subjectId ?? ""}
          onChange={(event) => edits.setSubjectId(event.target.value ? Number(event.target.value) : null)}
        >
          <option value="">No Subject</option>
          {subjects.map((subject) => (
            <option key={subject.id} value={subject.id}>
              {subject.name}
            </option>
          ))}
        </select>
      </div>
      <div className="field">
        <span className="field-label" id={`idea-links-${id}`}>
          Links
        </span>
        {edits.links.length > 0 ? (
          <ul className="link-list" aria-labelledby={`idea-links-${id}`}>
            {edits.links.map((link, index) => {
              const href = safeHref(link.url);
              return (
                <li key={`${link.url}-${index}`}>
                  {href ? (
                    <a href={href} target="_blank" rel="noopener noreferrer">
                      {link.title || sourceLabel({ url: link.url, filename: "" })}
                    </a>
                  ) : (
                    link.url
                  )}
                  <span className="source">{link.url}</span>
                  <button
                    type="button"
                    className="link-button"
                    onClick={() => edits.setLinks(edits.links.filter((_, i) => i !== index))}
                  >
                    Remove
                  </button>
                </li>
              );
            })}
          </ul>
        ) : null}
        <div className="add-link">
          <input
            aria-label="Add a link"
            inputMode="url"
            placeholder="https://"
            value={edits.newLink}
            onChange={(event) => edits.setNewLink(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === "Enter") {
                event.preventDefault();
                addLink();
              }
            }}
          />
          <button type="button" className="button button-small button-quiet" onClick={addLink}>
            Add link
          </button>
        </div>
      </div>
    </>
  );
}
