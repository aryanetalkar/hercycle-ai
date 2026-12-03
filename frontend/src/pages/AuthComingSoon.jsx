import { Link } from "react-router-dom";
import { Lock } from "lucide-react";
import { Card } from "../components/ui";

export default function AuthComingSoon({ mode = "login" }) {
  const isRegister = mode === "register";

  return (
    <div className="mx-auto flex max-w-md flex-col justify-center px-4 py-16 sm:px-6">
      <Card className="space-y-4">
        <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-lavender-light text-primary">
          <Lock className="h-5 w-5" aria-hidden="true" />
        </div>
        <h1 className="text-2xl font-semibold text-ink">
          {isRegister ? "Account Registration" : "Sign In"}
        </h1>
        <p className="text-sm leading-relaxed text-muted">
          {isRegister
            ? "Account registration—including 18+ confirmation and secure password hashing—arrives in Phase 3."
            : "JWT authentication and protected routes arrive in Phase 3."}
        </p>
        <div className="flex flex-wrap gap-3 pt-2">
          <Link
            to="/"
            className="rounded-xl bg-primary px-4 py-2.5 text-sm font-medium text-white hover:bg-primary-hover transition-colors"
          >
            Back to home
          </Link>
          <Link
            to="/privacy"
            className="rounded-xl border border-lavender/60 px-4 py-2.5 text-sm font-medium text-ink hover:bg-lavender-light transition-colors"
          >
            Privacy promise
          </Link>
        </div>
      </Card>
    </div>
  );
}
