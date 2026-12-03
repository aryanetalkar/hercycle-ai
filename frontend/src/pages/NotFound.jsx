import { Link } from "react-router-dom";
import { Compass } from "lucide-react";
import { Card } from "../components/ui";

export default function NotFound() {
  return (
    <div className="mx-auto flex max-w-md flex-col justify-center px-4 py-16 sm:px-6">
      <Card className="space-y-4 text-center">
        <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-lavender-light text-primary">
          <Compass className="h-6 w-6" aria-hidden="true" />
        </div>
        <h1 className="text-2xl font-semibold text-ink">Page not found</h1>
        <p className="text-sm text-muted">
          The page you are looking for does not exist or may have been moved.
        </p>
        <div className="pt-2">
          <Link
            to="/"
            className="inline-flex items-center justify-center rounded-xl bg-primary px-5 py-2.5 text-sm font-medium text-white hover:bg-primary-hover transition-colors"
          >
            Return to home
          </Link>
        </div>
      </Card>
    </div>
  );
}
