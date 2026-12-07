import { useCallback, useEffect, useRef } from "react";
import { type BlockerFunction, useBlocker } from "react-router";

export const UNSAVED = "What you wrote here is not saved yet. Leave without saving it?";

// Asks before the Author leaves a form with unsaved text: for another screen of Rudcon, and
// for closing or reloading the tab. Typing that saves itself (the Core text, a Piece) needs
// none: it is kept as it is written.
//
// Each form says whether it holds unsaved text (useLeaveGuard); one LeaveGuard, in the
// Shell, does the asking, since a router supports only one blocker at a time.

const unsaved = new Set<symbol>();

// Returns `release`, for a form that has just saved its text and moves on at once, before
// it could say it holds nothing unsaved any more.
export function useLeaveGuard(isUnsaved: boolean): () => void {
  const mark = useRef<symbol | null>(null);
  useEffect(() => {
    if (!isUnsaved) {
      return undefined;
    }
    const own = Symbol("unsaved");
    mark.current = own;
    unsaved.add(own);
    return () => {
      unsaved.delete(own);
    };
  }, [isUnsaved]);
  return useCallback(() => {
    if (mark.current) {
      unsaved.delete(mark.current);
    }
  }, []);
}

// For a screen that swaps one form for another without leaving, such as opening another Idea.
export function mayDropUnsaved(): boolean {
  return unsaved.size === 0 || window.confirm(UNSAVED);
}

export function LeaveGuard(): null {
  useEffect(() => {
    const ask = (event: BeforeUnloadEvent) => {
      if (unsaved.size > 0) {
        event.preventDefault();
      }
    };
    window.addEventListener("beforeunload", ask);
    return () => window.removeEventListener("beforeunload", ask);
  }, []);

  // Only a move to another screen: a changed filter or anchor keeps the form on screen.
  const leaving = useCallback<BlockerFunction>(
    ({ currentLocation, nextLocation }) => unsaved.size > 0 && currentLocation.pathname !== nextLocation.pathname,
    [],
  );
  const blocker = useBlocker(leaving);
  useEffect(() => {
    if (blocker.state !== "blocked") {
      return;
    }
    if (window.confirm(UNSAVED)) {
      unsaved.clear();
      blocker.proceed();
    } else {
      blocker.reset();
    }
  }, [blocker]);
  return null;
}
