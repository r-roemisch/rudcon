import { Link } from "react-router";

import { ErrorNotice } from "../components/ErrorNotice";
import { ScreenTitle } from "../components/ScreenTitle";
import { addedOn, listSubjects } from "../knowledge";
import { WORKSHOP } from "../screens";
import { useLoad } from "../useLoad";
import { CORE_STATUS_LABELS, listWorkshop, type WorkshopRow } from "../workshop";
import { Loading } from "../components/Loading";

// The Content Workshop: every open Idea that has a Core text, in work or finished. The one
// last worked on is on top, to continue writing (docs/SPEC.md, section 4.9).

export function WorkshopPage() {
  const rows = useLoad(listWorkshop, []);
  const subjects = useLoad(listSubjects, []);
  const names = new Map(
    (subjects.state.status === "ready" ? subjects.state.data : []).map((s) => [s.id, s.name]),
  );

  let body;
  if (rows.state.status === "failed") {
    body = <ErrorNotice error={rows.state.error} onRetry={rows.reload} />;
  } else if (rows.state.status === "loading") {
    body = <Loading />;
  } else if (rows.state.data.length === 0) {
    body = (
      <p className="empty">
        Nothing in the Workshop yet. On <Link to="/deciding">Deciding</Link>, open an Idea and press{" "}
        <strong>Go: write the Core text</strong>.
      </p>
    );
  } else {
    // The Idea last worked on comes first, as Continue writing; the rest below it.
    const [latest, ...rest] = rows.state.data;
    const inWork = rest.filter((row) => row.status === "in_work");
    const finished = rest.filter((row) => row.status === "finished");
    body = (
      <>
        <ContinueWriting row={latest!} names={names} />
        {inWork.length > 0 ? <WorkshopGroup title="In work" rows={inWork} names={names} /> : null}
        {finished.length > 0 ? <WorkshopGroup title="Finished" rows={finished} names={names} /> : null}
      </>
    );
  }

  return (
    <article className="page page-read">
      <ScreenTitle screen={WORKSHOP} />
      <p className="purpose">{WORKSHOP.purpose}</p>
      {body}
    </article>
  );
}

function factsOf(row: WorkshopRow, names: Map<number, string>): string {
  return [
    row.subject_id === null ? "No Subject" : names.get(row.subject_id) ?? "",
    row.words === 1 ? "1 word" : `${row.words.toLocaleString()} words`,
    row.pieces === 0 ? "" : row.pieces === 1 ? "1 Piece" : `${row.pieces} Pieces`,
    `changed ${addedOn(row.updated_at)}`,
  ]
    .filter(Boolean)
    .join(", ");
}

function ContinueWriting({ row, names }: { row: WorkshopRow; names: Map<number, string> }) {
  return (
    <section className="section continue" aria-labelledby="continue-heading">
      <h2 id="continue-heading" className="continue-label">
        Last worked on
      </h2>
      <div className="continue-card">
        <div className="continue-what">
          <p className="continue-title">{row.title}</p>
          <p className="continue-facts">
            <span>{CORE_STATUS_LABELS[row.status]}</span> {factsOf(row, names)}
          </p>
        </div>
        <Link className="button continue-button" to={`/workshop/${row.idea_id}`}>
          Continue writing
        </Link>
      </div>
    </section>
  );
}

function WorkshopGroup({ title, rows, names }: { title: string; rows: WorkshopRow[]; names: Map<number, string> }) {
  return (
    <section className="section" aria-label={title}>
      <h2 className="section-title">{title}</h2>
      <ul className="idea-list">
        {rows.map((row) => (
          <li key={row.idea_id} className="idea">
            <Link to={`/workshop/${row.idea_id}`} className="idea-head workshop-link">
              <span className="idea-title">{row.title}</span>
              <span className="idea-facts">{factsOf(row, names)}</span>
            </Link>
          </li>
        ))}
      </ul>
    </section>
  );
}
