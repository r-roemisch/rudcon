import { type Block, blocks, boldParts } from "../words";

// A safe rendering of a Model's words, in the chat and the Council: paragraphs, headings,
// bulleted and numbered lists, and **bold**. Never HTML.

function Line({ text }: { text: string }) {
  return (
    <>
      {boldParts(text).map(([part, bold], i) => (bold ? <strong key={i}>{part}</strong> : <span key={i}>{part}</span>))}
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

export function Words({ text }: { text: string }) {
  return (
    <>
      {blocks(text).map((block, i) => (
        <Shown key={i} block={block} />
      ))}
    </>
  );
}
