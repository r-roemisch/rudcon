import type { Screen } from "../screens";

// A screen's name, marked the way the sidebar marks it: a stop on the route, or a Channel
// in its colour.
export function ScreenTitle({ screen }: { screen: Screen }) {
  let mark = null;
  if (screen.stop) {
    mark = <span className="title-mark title-mark-stop" aria-hidden="true" />;
  } else if (screen.channel) {
    mark = (
      <span
        className="title-mark title-mark-channel"
        data-channel={screen.channel}
        aria-hidden="true"
      />
    );
  }
  return (
    <>
      <title>{screen.path === "/" ? "Rudcon" : `${screen.name} – Rudcon`}</title>
      <h1 className="screen-title">
        {mark}
        {screen.name}
      </h1>
    </>
  );
}
