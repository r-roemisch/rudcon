// A search snippet. The server marks matching words with two control characters
// (\u0002 before, \u0003 after) instead of markup, so text from the web is never treated as
// HTML: it is split here and the matches are drawn as <mark>.
export function Snippet({ text }: { text: string }) {
  const parts = text.split(/(\u0002[^\u0003]*\u0003)/);
  return (
    <>
      {parts.map((part, index) =>
        part.startsWith("\u0002") ? (
          <mark key={index}>{part.slice(1, -1)}</mark>
        ) : (
          <span key={index}>{part.replace(/[\u0002\u0003]/g, "")}</span>
        ),
      )}
    </>
  );
}
