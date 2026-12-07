import { useEffect, useLayoutEffect, useRef } from "react";

// Looks again every few seconds while `active`: for work running on the server that this
// screen is not waiting for itself, such as a draft asked for on another screen, or a
// Council round still answering after the page was reloaded.
export function usePoll(active: boolean, refresh: () => void, ms = 3000): void {
  const latest = useRef(refresh);
  useLayoutEffect(() => {
    latest.current = refresh;
  });
  useEffect(() => {
    if (!active) {
      return undefined;
    }
    const timer = window.setInterval(() => latest.current(), ms);
    return () => window.clearInterval(timer);
  }, [active, ms]);
}
