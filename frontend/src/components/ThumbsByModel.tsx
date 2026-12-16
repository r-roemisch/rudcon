import { readThumbsByModel } from "../feedback";
import { useLoad } from "../useLoad";
import { ErrorNotice } from "./ErrorNotice";

// How often each Model's answers got a thumbs up, and each Council seat's (docs/SPEC.md,
// section 6.8): from the thumbs on Suggestions, chat answers, Council opinions and drafts.

export function ThumbsByModel() {
  const loaded = useLoad(readThumbsByModel, []);
  if (loaded.state.status === "failed") {
    return <ErrorNotice error={loaded.state.error} onRetry={loaded.reload} />;
  }
  if (loaded.state.status === "loading") {
    return null;
  }
  const { models, seats } = loaded.state.data;
  return (
    <section className="section" id="thumbs" aria-labelledby="thumbs-heading">
      <h2 id="thumbs-heading" className="section-title">
        Thumbs
      </h2>
      <p className="section-lead">
        How your thumbs fell on each Model's Suggestions, chat answers, Council opinions and drafts.
      </p>
      {models.length === 0 ? (
        <p className="empty">No thumbs yet. Give one on any answer or draft you liked or did not.</p>
      ) : (
        <table className="data-table thumbs-table">
          <thead>
            <tr>
              <th scope="col">Model</th>
              <th scope="col">Up</th>
              <th scope="col">Down</th>
            </tr>
          </thead>
          <tbody>
            {models.map((row) => (
              <tr key={row.model}>
                <td>{row.name}</td>
                <td data-label="Up">{row.up}</td>
                <td data-label="Down">{row.down}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {seats.length ? (
        <>
          <h3 className="rules-title thumbs-seats">Per Council seat</h3>
          <table className="data-table thumbs-table">
            <thead>
              <tr>
                <th scope="col">Seat</th>
                <th scope="col">Up</th>
                <th scope="col">Down</th>
              </tr>
            </thead>
            <tbody>
              {seats.map((row) => (
                <tr key={row.seat}>
                  <td>{row.seat}</td>
                  <td data-label="Up">{row.up}</td>
                  <td data-label="Down">{row.down}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      ) : null}
    </section>
  );
}
