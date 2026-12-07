import { Component, type ErrorInfo, type ReactNode } from "react";

import { reportScreenError } from "../api";

// If a screen fails while it is drawn, this says so instead of leaving it blank, keeps the
// sidebar working, and sends the error to Rudcon's log.

interface State {
  failed: boolean;
}

export class ScreenBoundary extends Component<{ children: ReactNode }, State> {
  state: State = { failed: false };

  static getDerivedStateFromError(): State {
    return { failed: true };
  }

  componentDidCatch(error: Error, info: ErrorInfo): void {
    console.error(error);
    reportScreenError(error, info.componentStack ?? "");
  }

  render(): ReactNode {
    if (!this.state.failed) {
      return this.props.children;
    }
    return (
      <div className="notice notice-error" role="alert">
        <p>
          This screen failed to show. Try showing it again. If it keeps failing, the details are
          in Rudcon's log.
        </p>
        <div className="notice-actions">
          <button type="button" className="button" onClick={() => this.setState({ failed: false })}>
            Show the screen again
          </button>
        </div>
      </div>
    );
  }
}
