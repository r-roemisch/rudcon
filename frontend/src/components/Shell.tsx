import { useEffect, useState } from "react";
import { Outlet, useLocation } from "react-router";

import { LeaveGuard } from "../useLeaveGuard";
import { Logo } from "./Logo";
import { usePartFromAddress } from "./PageNav";
import { ScreenBoundary } from "./ScreenBoundary";
import { ServerStatus } from "./ServerStatus";
import { Sidebar } from "./Sidebar";

// The frame around every screen: the sidebar, and the screen itself. On a narrow window the
// sidebar becomes a menu that slides in.
export function Shell() {
  const location = useLocation();
  const [menuOpen, setMenuOpen] = useState(false);
  usePartFromAddress();

  useEffect(() => {
    if (!menuOpen) {
      return;
    }
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setMenuOpen(false);
      }
    };
    document.addEventListener("keydown", closeOnEscape);
    return () => document.removeEventListener("keydown", closeOnEscape);
  }, [menuOpen]);

  return (
    <div className="shell" data-menu={menuOpen ? "open" : "closed"}>
      <LeaveGuard />
      <a className="skip-link" href="#screen">
        Skip to the screen
      </a>
      <header className="topbar">
        <span className="wordmark">
          <Logo />
          Rudcon
        </span>
        <button
          type="button"
          className="button button-quiet"
          aria-expanded={menuOpen}
          aria-controls="sidebar"
          onClick={() => setMenuOpen((open) => !open)}
        >
          {menuOpen ? "Close menu" : "Menu"}
        </button>
      </header>
      <Sidebar id="sidebar" onNavigate={() => setMenuOpen(false)} />
      <div className="scrim" aria-hidden="true" onClick={() => setMenuOpen(false)} />
      <main id="screen" className="screen" tabIndex={-1}>
        <ServerStatus />
        <ScreenBoundary key={location.pathname}>
          <Outlet />
        </ScreenBoundary>
      </main>
    </div>
  );
}
