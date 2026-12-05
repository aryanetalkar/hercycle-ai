import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Calendar, HeartHandshake, PlusCircle, Settings, Sparkles } from "lucide-react";
import { getDashboardRequest } from "../api/users";
import CycleChart from "../components/charts/CycleChart";
import { Card, EmptyState, ErrorState, Spinner } from "../components/ui";

export default function Dashboard() {
  const [data, setData] = useState(null);
  const [status, setStatus] = useState("loading");
  const [errorMessage, setErrorMessage] = useState("");

  const loadDashboard = useCallback(async () => {
    setStatus("loading");
    setErrorMessage("");
    try {
      const result = await getDashboardRequest();
      setData(result);
      setStatus("success");
    } catch (err) {
      setErrorMessage(
        err.response?.data?.error?.message ||
          "Unable to load your dashboard right now."
      );
      setStatus("error");
    }
  }, []);

  useEffect(() => {
    loadDashboard();
  }, [loadDashboard]);

  if (status === "loading") {
    return (
      <div className="flex min-h-[40vh] items-center justify-center">
        <Spinner label="Loading your workspace…" />
      </div>
    );
  }

  if (status === "error") {
    return (
      <div className="mx-auto max-w-2xl">
        <ErrorState
          title="Could not load dashboard"
          message={errorMessage}
          onRetry={loadDashboard}
        />
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <div>
        <p className="text-xs font-semibold uppercase tracking-wider text-primary">
          Personal Workspace
        </p>
        <h1 className="mt-1 text-2xl font-semibold text-ink sm:text-3xl">
          Welcome, {data?.greeting_name}
        </h1>
        <p className="mt-1 text-sm text-muted">
          Your cycle summary, recent logs, and quick navigation.
        </p>
      </div>

      {/* Summary metrics */}
      <div className="grid gap-4 sm:grid-cols-3">
        <Card>
          <p className="text-xs font-medium text-muted">Current Cycle Day</p>
          <p className="mt-2 text-2xl font-semibold text-ink">
            {data?.cycle_day ? `Day ${data.cycle_day}` : "Not enough data yet"}
          </p>
        </Card>
        <Card>
          <p className="text-xs font-medium text-muted">Estimated Next Period</p>
          <p className="mt-2 text-2xl font-semibold text-ink">
            {data?.estimated_next_period ?? "Not enough data yet"}
          </p>
          <p className="mt-1 text-[11px] text-muted">
            Estimate, not a guarantee. Do not use for contraception.
          </p>
        </Card>
        <Card>
          <p className="text-xs font-medium text-muted">Average Cycle Length</p>
          <p className="mt-2 text-2xl font-semibold text-ink">
            {data?.average_cycle_length
              ? `${data.average_cycle_length} days`
              : "Not enough data yet"}
          </p>
        </Card>
      </div>

      <CycleChart
        cycleLengths={data?.stats?.recent_cycle_lengths || []}
        averageLength={data?.average_cycle_length}
      />

      {data?.counts?.periods === 0 && (
        <EmptyState
          icon={Calendar}
          title="No periods recorded yet"
          description="Record your period dates to see cycle history and estimates."
        />
      )}

      <EmptyState
        icon={HeartHandshake}
        title="Symptoms & mood logging"
        description="Daily symptom, mood, and journal logging arrive in Phase 6."
      />

      <Card className="space-y-3">
        <h2 className="text-lg font-semibold text-ink">Quick Navigation</h2>
        <div className="flex flex-wrap gap-3">
          <Link
            to="/periods"
            className="inline-flex items-center gap-2 rounded-xl border border-lavender/60 bg-cream px-4 py-2 text-sm font-medium text-ink hover:bg-lavender-light"
          >
            <PlusCircle className="h-4 w-4 text-primary" aria-hidden="true" />
            Log Period
          </Link>
          <Link
            to="/calendar"
            className="inline-flex items-center gap-2 rounded-xl border border-lavender/60 bg-cream px-4 py-2 text-sm font-medium text-ink hover:bg-lavender-light"
          >
            <Calendar className="h-4 w-4 text-primary" aria-hidden="true" />
            View Calendar
          </Link>
          <Link
            to="/settings"
            className="inline-flex items-center gap-2 rounded-xl border border-lavender/60 bg-cream px-4 py-2 text-sm font-medium text-ink hover:bg-lavender-light"
          >
            <Settings className="h-4 w-4 text-primary" aria-hidden="true" />
            Privacy &amp; Settings
          </Link>
          <Link
            to="/luna"
            className="inline-flex items-center gap-2 rounded-xl border border-lavender/60 bg-cream px-4 py-2 text-sm font-medium text-muted hover:bg-lavender-light"
          >
            <Sparkles className="h-4 w-4 text-primary" aria-hidden="true" />
            Luna AI (Coming soon)
          </Link>
        </div>
      </Card>
    </div>
  );
}
