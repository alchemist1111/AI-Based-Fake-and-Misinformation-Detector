import { Component } from "react";

/**
 * Catches a crash while drawing the page and shows a calm message instead of a blank screen.
 * The person's session is not touched: reloading brings them back where they were.
 */
export default class ErrorBoundary extends Component {
  state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  componentDidCatch(error) {
    console.error("The page crashed:", error); // the details stay in the browser console
  }

  render() {
    if (!this.state.failed) return this.props.children;
    return (
      <div role="alert" className="flex min-h-screen items-center justify-center bg-slate-50 p-6">
        <div className="max-w-md text-center">
          <h1 className="text-2xl font-bold text-slate-900">Something went wrong</h1>
          <p className="mt-2 text-sm text-slate-600">
            The page hit a problem it could not recover from. Reloading usually fixes it. You will
            stay signed in.
          </p>
          <button
            type="button"
            onClick={() => window.location.reload()}
            className="mt-6 rounded-lg bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700"
          >
            Reload the page
          </button>
        </div>
      </div>
    );
  }
}