import { Component } from "react";

/**
 * Render-error boundary so one broken page never blanks the whole app.
 * Keeps the user's theme (CSS variables/classes) and offers a reload action.
 */
export class ErrorBoundary extends Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false };
  }

  static getDerivedStateFromError() {
    return { hasError: true };
  }

  componentDidCatch(error, info) {
    // Keep the detail in the console for debugging; never send user data anywhere.
    if (typeof console !== "undefined") {
      console.error("EcoLens UI error:", error, info?.componentStack);
    }
  }

  render() {
    if (this.state.hasError) {
      return (
        <div
          role="alert"
          className="eco-card mx-auto mt-10 max-w-lg border border-amber-200 bg-amber-50/60 p-6 text-center"
        >
          <h2 className="text-lg font-extrabold text-slate-900">Something went wrong on this screen</h2>
          <p className="mt-2 text-sm text-slate-700">
            Your data is safe. Reload the page to continue, or switch to another tab.
          </p>
          <button
            type="button"
            onClick={() => this.setState({ hasError: false })}
            className="eco-btn-primary mt-4 px-4 py-2 text-sm"
          >
            Try again
          </button>
        </div>
      );
    }
    return this.props.children;
  }
}
