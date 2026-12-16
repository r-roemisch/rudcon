import { createContext, type MouseEvent, useContext } from "react";

import { type Block, blocks, boldParts, citeParts } from "../words";

// A safe rendering of a Model's words, in the chat and the Council: paragraphs, headings,
// bulleted and numbered lists, and **bold**. Never HTML. Where the words cite sources that
// are listed with them, each mark such as [P1] leads to its source in that list.

// Where a cited source is listed: the id of its element on this screen, or nothing when
// the source is not listed.
type Listed = (source: string) => string | undefined;
const Sources = createContext<Listed | null>(null);

function show(event: MouseEvent<HTMLAnchorElement>, element: string) {
  const listed = document.getElementById(element);
  if (listed) {
    event.preventDefault();
    listed.scrollIntoView({ block: "nearest" });
    listed.focus({ preventScroll: true });
  }
}

function Cited({ text }: { text: string }) {
  const listed = useContext(Sources);
  if (!listed) {
    return <>{text}</>;
  }
  return (
    <>
      {citeParts(text).map((part, i) =>
        typeof part === "string" ? (
          part
        ) : (
          <span key={i} className="cites">
            {part.map((source) => {
              const element = listed(source);
              return element ? (
                <a
                  key={source}
                  className="cite"
                  href={`#${element}`}
                  aria-label={`Source ${source}`}
                  onClick={(event) => show(event, element)}
                >
                  {source}
                </a>
              ) : (
                <span key={source} className="cite">
                  {source}
                </span>
              );
            })}
          </span>
        ),
      )}
    </>
  );
}

function Line({ text }: { text: string }) {
  return (
    <>
      {boldParts(text).map(([part, bold], i) =>
        bold ? (
          <strong key={i}>
            <Cited text={part} />
          </strong>
        ) : (
          <span key={i}>
            <Cited text={part} />
          </span>
        ),
      )}
    </>
  );
}

function Shown({ block }: { block: Block }) {
  switch (block.kind) {
    case "heading":
      return (
        <p className="words-heading">
          <Line text={block.text} />
        </p>
      );
    case "bullets":
      return (
        <ul>
          {block.items.map((item, i) => (
            <li key={i}>
              <Line text={item} />
            </li>
          ))}
        </ul>
      );
    case "numbered":
      return (
        <ol start={block.start}>
          {block.items.map((item, i) => (
            <li key={i}>
              <Line text={item} />
            </li>
          ))}
        </ol>
      );
    default:
      return (
        <p>
          {block.lines.map((line, i) => (
            <span key={i}>
              {i > 0 ? <br /> : null}
              <Line text={line} />
            </span>
          ))}
        </p>
      );
  }
}

export function Words({ text, sources }: { text: string; sources?: Listed }) {
  return (
    <Sources.Provider value={sources ?? null}>
      {blocks(text).map((block, i) => (
        <Shown key={i} block={block} />
      ))}
    </Sources.Provider>
  );
}
