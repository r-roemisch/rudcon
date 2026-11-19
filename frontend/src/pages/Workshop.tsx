import { Link } from "react-router";

import { ErrorNotice } from "../components/ErrorNotice";
import { PlannedSteps } from "../components/PlannedSteps";
import { ScreenTitle } from "../components/ScreenTitle";
import { addedOn, listSubjects } from "../knowledge";
import { WORKSHOP } from "../screens";
import { useLoad } from "../useLoad";
import { listWorkshop, type WorkshopRow } from "../workshop";

// The Content Workshop: every open Idea that has a Core text, in work or finished.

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
    body = <p className="quiet">Loading…</p>;
  } else if (rows.state.data.length === 0) {
    body = (
      <p className="empty">
        Nothing in the Workshop yet. On the <Link to="/ideas">Ideas</Link> screen, open an Idea and press{" "}
        <strong>Write the Core text</strong>.
      </p>
    );
  } else {
    const inWork = rows.state.data.filter((row) => row.status === "in_work");
    const finished = rows.state.data.filter((row) => row.status === "finished");
    body = (
      <>
        <WorkshopGroup title="In work" rows={inWork} names={names} empty="Nothing in work." />
        <WorkshopGroup title="Finished" rows={finished} names={names} empty="Nothing finished yet." />
      </>
    );
  }

  return (
    <article>
      <ScreenTitle screen={WORKSHOP} />
      <p className="purpose">{WORKSHOP.purpose}</p>
      {body}
      <PlannedSteps steps={WORKSHOP.steps} />
    </article>
  );
}

function WorkshopGroup({
  title,
  rows,
  names,
  empty,
}: {
  title: string;
  rows: WorkshopRow[];
  names: Map<number, string>;
  empty: string;
}) {
  return (
    <section className="section" aria-label={title}>
      <h2 className="section-title">{title}</h2>
      {rows.length === 0 ? (
        <p className="empty">{empty}</p>
      ) : (
        <ul className="idea-list">
          {rows.map((row) => {
            const facts = [
              row.subject_id === null ? "No Subject" : names.get(row.subject_id) ?? "",
              row.words === 1 ? "1 word" : `${row.words.toLocaleString()} words`,
              row.pieces === 0 ? "" : row.pieces === 1 ? "1 Piece" : `${row.pieces} Pieces`,
              `changed ${addedOn(row.updated_at)}`,
            ].filter(Boolean);
            return (
              <li key={row.idea_id} className="idea">
                <Link to={`/workshop/${row.idea_id}`} className="idea-head workshop-link">
                  <span className="idea-title">{row.title}</span>
                  <span className="idea-facts">{facts.join(", ")}</span>
                </Link>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
