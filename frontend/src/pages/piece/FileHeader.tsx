import type { Fields } from "../../pieces";

// A Blog post's file header: what Write the Markdown file puts above the text, for the
// website to read. Nobody sees it, so it is here and not in the Preview.
export function FileHeader({ fields, plannedFor, subject }: { fields: Fields; plannedFor: string | null; subject: string }) {
  const text = (key: string) => (typeof fields[key] === "string" ? (fields[key] as string) : "");
  const today = new Date();
  const day =
    plannedFor ??
    `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, "0")}-${String(today.getDate()).padStart(2, "0")}`;
  const header = [
    "---",
    `title: ${JSON.stringify(text("title"))}`,
    `description: ${JSON.stringify(text("summary"))}`,
    `pubDate: ${day}`,
    `tags: [${subject ? JSON.stringify(subject) : ""}]`,
    "---",
  ].join("\n");
  return (
    <details className="pp-fold pp-private">
      <summary>Not shown to readers: the file header</summary>
      <div className="pp-fold-body">
        <pre className="pp-header">{header}</pre>
        <p className="hint">
          Made from the title, the summary, the planned day (or the day the file is written) and the Subject.
        </p>
      </div>
    </details>
  );
}
