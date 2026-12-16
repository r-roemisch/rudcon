// A Model's words as plain blocks: paragraphs, headings, bulleted and numbered lists, and
// **bold**. Nothing else is read, and nothing is ever shown as HTML (components/Words.tsx).

export type Block =
  | { kind: "paragraph"; lines: string[] }
  | { kind: "heading"; text: string }
  | { kind: "bullets"; items: string[] }
  | { kind: "numbered"; items: string[]; start: number };

const HEADING = /^\s{0,3}#{1,6}\s+(.*?)\s*#*\s*$/;
const BULLET = /^\s*[-*•]\s+(.*)$/;
const NUMBERED = /^\s*(\d{1,9})[.)]\s+(.*)$/;

export function blocks(text: string): Block[] {
  const found: Block[] = [];
  let open: Block | null = null;
  const close = () => {
    if (open) {
      found.push(open);
      open = null;
    }
  };
  for (const line of text.replace(/\r\n?/g, "\n").split("\n")) {
    const heading = HEADING.exec(line);
    const bullet = BULLET.exec(line);
    const numbered = NUMBERED.exec(line);
    if (!line.trim()) {
      close();
    } else if (heading) {
      close();
      found.push({ kind: "heading", text: heading[1] ?? "" });
    } else if (bullet) {
      if (open?.kind !== "bullets") {
        close();
        open = { kind: "bullets", items: [] };
      }
      open.items.push(bullet[1] ?? "");
    } else if (numbered) {
      if (open?.kind !== "numbered") {
        close();
        open = { kind: "numbered", items: [], start: Number(numbered[1]) };
      }
      open.items.push(numbered[2] ?? "");
    } else if (open && open.kind !== "paragraph" && /^\s+\S/.test(line)) {
      // An indented line goes on with the list item above it.
      const items = open.items;
      items[items.length - 1] += ` ${line.trim()}`;
    } else {
      if (open?.kind !== "paragraph") {
        close();
        open = { kind: "paragraph", lines: [] };
      }
      open.lines.push(line);
    }
  }
  close();
  return found;
}

// The marks an answer cites its sources with, such as [P1] or [P2, W3], set apart from the
// words around them, in order: a string is words, a list is the sources one mark names.
// (The same form the chat's server reads: CITATION in src/rudcon/chat/agent.py.)
const CITED = /\[([PW]\d+(?:\s*,\s*[PW]\d+)*)\]/g;

export function citeParts(text: string): (string | string[])[] {
  const parts: (string | string[])[] = [];
  let from = 0;
  for (const mark of text.matchAll(CITED)) {
    if (mark.index > from) {
      parts.push(text.slice(from, mark.index));
    }
    parts.push((mark[1] ?? "").split(",").map((id) => id.trim()));
    from = mark.index + mark[0].length;
  }
  if (from < text.length) {
    parts.push(text.slice(from));
  }
  return parts;
}

// **bold** parts of a line, in order: [text, bold?].
export function boldParts(line: string): [string, boolean][] {
  return line
    .split(/(\*\*[^*]+\*\*)/g)
    .filter((part) => part !== "")
    .map((part) => (part.startsWith("**") && part.endsWith("**") && part.length > 4 ? [part.slice(2, -2), true] : [part, false]));
}
