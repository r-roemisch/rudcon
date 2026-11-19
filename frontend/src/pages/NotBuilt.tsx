import { ScreenTitle } from "../components/ScreenTitle";
import type { Screen } from "../screens";

// What a screen shows until its step of the plan is built: what it is for, and which steps
// of docs/PLAN.md will build it.
export function NotBuilt({ screen }: { screen: Screen }) {
  return (
    <article>
      <ScreenTitle screen={screen} />
      <p className="purpose">{screen.purpose}</p>
      <section className="not-built" aria-labelledby="not-built-heading">
        <h2 id="not-built-heading">Not built yet</h2>
        <ul className="planned-steps">
          {screen.steps.map((planned) => (
            <li key={planned.step}>
              <span className="step-number">Step {planned.step}</span>
              <span>{planned.what}</span>
            </li>
          ))}
        </ul>
        {screen.note ? <p className="note">{screen.note}</p> : null}
      </section>
    </article>
  );
}
