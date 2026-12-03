import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Button, Card } from "../components/ui";
import { useAuth } from "../context/AuthContext";

export default function Dashboard() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [loggingOut, setLoggingOut] = useState(false);

  async function handleLogout() {
    setLoggingOut(true);
    try {
      await logout();
      navigate("/login", { replace: true });
    } finally {
      setLoggingOut(false);
    }
  }

  return (
    <div className="mx-auto max-w-4xl px-4 py-12 sm:px-6">
      <Card className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-primary">
              Protected Workspace
            </p>
            <h1 className="mt-1 text-2xl font-semibold text-ink">
              Hello, {user?.name}
            </h1>
            <p className="text-sm text-muted">{user?.email}</p>
          </div>
          <Button
            variant="secondary"
            onClick={handleLogout}
            loading={loggingOut}
            disabled={loggingOut}
          >
            {loggingOut ? "Signing out…" : "Sign out"}
          </Button>
        </div>

        <div className="rounded-xl border border-lavender-light bg-cream p-4 text-sm text-muted">
          You are authenticated with a 60-minute JWT session stored in{" "}
          <code>sessionStorage</code>. Full profile, preferences, and the
          authenticated app shell arrive in Phase 4.
        </div>
      </Card>
    </div>
  );
}
