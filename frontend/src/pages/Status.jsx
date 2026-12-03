import { useCallback, useEffect, useState } from "react";
import apiClient from "../api/client";
import { Button, Card, ErrorState, Spinner } from "../components/ui";

export default function Status() {
  const [status, setStatus] = useState("loading");
  const [healthData, setHealthData] = useState(null);
  const [errorMessage, setErrorMessage] = useState("");

  const checkHealth = useCallback(async () => {
    setStatus("loading");
    setErrorMessage("");
    try {
      const response = await apiClient.get("/health");
      setHealthData(response.data);
      setStatus("success");
    } catch (err) {
      const apiError = err.response?.data?.error?.message;
      setHealthData(null);
      setErrorMessage(
        apiError ||
          "Unable to reach the backend server. Please verify it is running."
      );
      setStatus("error");
    }
  }, []);

  useEffect(() => {
    checkHealth();
  }, [checkHealth]);

  return (
    <div className="mx-auto flex max-w-lg flex-col justify-center px-4 py-14 sm:px-6">
      <Card className="space-y-5">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wider text-primary">
            System Diagnostics
          </p>
          <h1 className="mt-1 text-2xl font-semibold text-ink">
            System Health Status
          </h1>
          <p className="mt-1 text-sm text-muted">
            Verifies React → Flask API → MySQL connectivity.
          </p>
        </div>

        {status === "loading" && (
          <div className="rounded-xl border border-lavender-light bg-cream p-4">
            <Spinner label="Checking backend and database connection…" />
          </div>
        )}

        {status === "success" && (
          <div className="space-y-2.5 rounded-xl border border-lavender-light bg-cream p-4 text-sm">
            <div className="flex items-center justify-between">
              <span className="text-muted">Flask API</span>
              <span className="rounded-full bg-success-bg px-2.5 py-0.5 font-medium text-success">
                {healthData?.app || "ok"}
              </span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-muted">MySQL Database</span>
              <span className="rounded-full bg-success-bg px-2.5 py-0.5 font-medium text-success">
                {healthData?.database || "ok"}
              </span>
            </div>
          </div>
        )}

        {status === "error" && (
          <ErrorState
            title="Connection Issue"
            message={errorMessage}
            onRetry={checkHealth}
            retryLabel="Retry check"
          />
        )}

        {status !== "error" && (
          <Button
            onClick={checkHealth}
            loading={status === "loading"}
            className="w-full"
          >
            {status === "loading" ? "Checking…" : "Refresh Status"}
          </Button>
        )}
      </Card>
    </div>
  );
}
