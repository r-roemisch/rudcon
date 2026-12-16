// Rudcon's mark: the route of the sidebar in small. One line with a stop on it, and a branch
// leaving it in the accent colour, as a Core text leaves for its Channels. The favicon
// (public/favicon.svg) draws the same.
export function Logo() {
  return (
    <svg className="logo" viewBox="0 0 32 32" aria-hidden="true" focusable="false">
      <path className="logo-branch" d="M11 22h11" />
      <circle className="logo-end" cx="24" cy="22" r="4.5" />
      <path className="logo-line" d="M11 3v26" />
      <circle className="logo-stop" cx="11" cy="10" r="5" />
    </svg>
  );
}
