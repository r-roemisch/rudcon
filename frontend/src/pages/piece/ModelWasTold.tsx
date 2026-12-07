import { Link } from "react-router";

import type { PiecePageData } from "../../pieces";

// What the Model was told when it drafted, each with where to change it.
export function ModelWasTold({ data }: { data: PiecePageData }) {
  const { told, format, channel } = data;
  return (
    <details className="pp-told">
      <summary>What the Model was told</summary>
      <div className="pp-told-body">
        <section>
          <h3 className="pp-told-title">The Adaptation rules for the {format.name}</h3>
          <p className="pp-told-text">{told.rules}</p>
          <Link to={`/channels/${channel.key}`}>Change them on the {channel.name} page</Link>
        </section>
        <section>
          <h3 className="pp-told-title">Your Voice guide</h3>
          {told.voice_guide.trim() ? (
            <p className="pp-told-text">{told.voice_guide}</p>
          ) : (
            <p className="hint">None yet, so drafts are written plainly.</p>
          )}
          <Link to="/settings#voice-guide">Change it in Settings</Link>
        </section>
        <section>
          <h3 className="pp-told-title">Lessons switched on for {channel.name}</h3>
          {told.lessons.length > 0 ? (
            <ul className="pp-told-list">
              {told.lessons.map((lesson) => (
                <li key={lesson}>{lesson}</li>
              ))}
            </ul>
          ) : (
            <p className="hint">None switched on.</p>
          )}
          <Link to="/settings#lessons">Change them in Settings</Link>
        </section>
        <p className="hint">With the Core text and earlier Pieces you approved, as they are now.</p>
      </div>
    </details>
  );
}
