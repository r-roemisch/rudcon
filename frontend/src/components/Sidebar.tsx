import type { MouseEvent } from "react";
import { NavLink } from "react-router";

import { ARCHIVE, CHANNELS, DECIDING, IDEAS, INSPIRATION, START, TOOLS, WORKSHOP, type Screen } from "../screens";
import { Logo } from "./Logo";
import { ThemeSwitch } from "./ThemeSwitch";

// The sidebar draws the pipeline as a route: a line from Inspiration through Ideas, Deciding
// and the Content Workshop to the Archive, with the four Channels branching off it, each in its own colour. The
// screens that are not on the route sit below it.

function Stop({ screen }: { screen: Screen }) {
  return (
    <li className="stop">
      <NavLink to={screen.path} className="nav-link">
        <span className="mark" aria-hidden="true" />
        <span className="label">{screen.name}</span>
      </NavLink>
    </li>
  );
}

function Plain({ screen }: { screen: Screen }) {
  return (
    <li>
      <NavLink to={screen.path} end={screen.path === "/"} className="nav-link">
        <span className="label">{screen.name}</span>
      </NavLink>
    </li>
  );
}

export function Sidebar({ id, onNavigate }: { id: string; onNavigate: () => void }) {
  const closeAfterLink = (event: MouseEvent<HTMLElement>) => {
    if ((event.target as HTMLElement).closest("a")) {
      onNavigate();
    }
  };

  return (
    <nav id={id} className="sidebar" aria-label="Screens" onClick={closeAfterLink}>
      <p className="wordmark">
        <Logo />
        Rudcon
      </p>

      <ul className="nav-list">
        <Plain screen={START} />
      </ul>

      <ol className="route" aria-label="The pipeline, from Inspiration to Archive">
        <Stop screen={INSPIRATION} />
        <Stop screen={IDEAS} />
        <Stop screen={DECIDING} />
        <Stop screen={WORKSHOP} />
        <li className="junction">
          <span className="junction-label" id="channels-label">
            Channels
          </span>
          <ul className="branches" aria-labelledby="channels-label">
            {CHANNELS.map((screen) => (
              <li key={screen.path} className="branch" data-channel={screen.channel}>
                <NavLink to={screen.path} className="nav-link">
                  <span className="spur" aria-hidden="true" />
                  <span className="label">{screen.name}</span>
                </NavLink>
              </li>
            ))}
          </ul>
        </li>
        <Stop screen={ARCHIVE} />
      </ol>

      <ul className="nav-list tools">
        {TOOLS.map((screen) => (
          <Plain key={screen.path} screen={screen} />
        ))}
      </ul>

      <ThemeSwitch />
    </nav>
  );
}
