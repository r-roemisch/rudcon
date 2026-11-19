import { PlannedSteps } from "../components/PlannedSteps";
import { ScreenTitle } from "../components/ScreenTitle";
import type { Screen } from "../screens";

// What a screen shows until its step of the plan is built: what it is for, and which steps
// of docs/PLAN.md will build it.
export function NotBuilt({ screen }: { screen: Screen }) {
  return (
    <article>
      <ScreenTitle screen={screen} />
      <p className="purpose">{screen.purpose}</p>
      <PlannedSteps steps={screen.steps} note={screen.note} />
    </article>
  );
}
