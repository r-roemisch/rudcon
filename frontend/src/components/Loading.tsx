// What stands in a screen's place while its data is on the way: a few quiet bars in the
// shape of text to come. They show only when the wait is long enough to be noticed, so a
// screen that loads at once never flickers. A screen reader is told "Loading…" either way.
export function Loading({ lines = 3 }: { lines?: number }) {
  return (
    <div className="loading" role="status">
      <span className="visually-hidden">Loading…</span>
      {Array.from({ length: lines }, (_, i) => (
        <span key={i} className="loading-bar" aria-hidden="true" />
      ))}
    </div>
  );
}
