import { Link, useLocation } from "react-router";

export function NoSuchScreen() {
  const { pathname } = useLocation();
  return (
    <article className="page page-read">
      <title>No such screen – Rudcon</title>
      <h1 className="screen-title">No such screen</h1>
      <p className="purpose">Rudcon has no screen at {pathname}.</p>
      <p>
        <Link className="button" to="/">
          Open the start page
        </Link>
      </p>
    </article>
  );
}
