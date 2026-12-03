import { Component } from "react";
import { Card, ErrorState } from "../ui";

export default class ErrorBoundary extends Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false };
  }

  static getDerivedStateFromError() {
    return { hasError: true };
  }

  componentDidCatch() {
    // Intentionally avoid logging component props or user state.
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="flex min-h-screen items-center justify-center bg-cream p-4">
          <Card className="w-full max-w-md">
            <ErrorState
              title="Something unexpected happened"
              message="The page ran into a display error. Reloading usually fixes this."
              retryLabel="Reload page"
              onRetry={() => window.location.reload()}
            />
          </Card>
        </div>
      );
    }

    return this.props.children;
  }
}
