import { Component, type ErrorInfo, type ReactNode } from "react";

/**
 * Catches a render error anywhere below, so the page shows a way back instead of going blank.
 * React only offers this as a class component.
 */
export class ScreenGuard extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error("screen crashed", error, info.componentStack);
  }

  render() {
    if (!this.state.failed) return this.props.children;
    // Remounting keeps the query cache above, so the encounter on screen comes back as it was.
    return (
      <div
        className="grid min-h-dvh place-content-center justify-items-center gap-4 p-6 text-muted"
        role="alert"
      >
        <p>Algo quebrou na tela.</p>
        <button
          type="button"
          className="btn btn--secondary"
          onClick={() => this.setState({ failed: false })}
        >
          Tentar de novo
        </button>
      </div>
    );
  }
}
