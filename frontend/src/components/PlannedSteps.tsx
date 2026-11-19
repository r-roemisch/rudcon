import type { PlannedStep } from "../screens";

// The part of a screen that a later step of docs/PLAN.md builds.
export function PlannedSteps({ steps, note }: { steps: PlannedStep[]; note?: string }) {
  if (steps.length === 0) {
    return null;
  }
  return (
    <section className="not-built" aria-labelledby="not-built-heading">
      <h2 id="not-built-heading">Not built yet</h2>
      <ul className="planned-steps">
        {steps.map((planned) => (
          <li key={planned.step}>
            <span className="step-number">Step {planned.step}</span>
            <span>{planned.what}</span>
          </li>
        ))}
      </ul>
      {note ? <p className="note">{note}</p> : null}
    </section>
  );
}
