import { useEffect } from "react";
import { useLocation, useNavigate } from "react-router";

// The parts of a long page, as one line of links at its top that stays in view while the
// page scrolls (docs/SPEC.md, section 4.9): Settings and Models are several screens long,
// and what the Author came for is one of their parts.

export function PageNav({ parts }: { parts: [id: string, name: string][] }) {
  const navigate = useNavigate();
  return (
    <nav className="page-nav" aria-label="On this page">
      <ul>
        {parts.map(([id, name]) => (
          <li key={id}>
            <a
              href={`#${id}`}
              onClick={(event) => {
                event.preventDefault();
                // The address names the part, so a reload or a copied link leads back to it.
                void navigate({ hash: `#${id}` }, { replace: true });
                goTo(id);
              }}
            >
              {name}
            </a>
          </li>
        ))}
      </ul>
    </nav>
  );
}

function goTo(id: string): boolean {
  const part = document.getElementById(id);
  if (!part) {
    return false;
  }
  part.scrollIntoView({ block: "start" });
  if (!part.hasAttribute("tabindex")) {
    part.setAttribute("tabindex", "-1");
  }
  part.focus({ preventScroll: true });
  return true;
}

// A link that names a part of a screen ("/settings#criteria") leads to that part, also when
// the part is put on the page only after its data has loaded. It is waited for a few
// seconds, no longer: an address may name a part that does not exist.
export function usePartFromAddress(): void {
  const { pathname, hash } = useLocation();
  useEffect(() => {
    const id = decodeURIComponent(hash.slice(1));
    if (!id || goTo(id)) {
      return undefined;
    }
    const watch = new MutationObserver(() => {
      if (goTo(id)) {
        watch.disconnect();
      }
    });
    watch.observe(document.body, { childList: true, subtree: true });
    const giveUp = window.setTimeout(() => watch.disconnect(), 4000);
    return () => {
      watch.disconnect();
      window.clearTimeout(giveUp);
    };
  }, [pathname, hash]);
}
