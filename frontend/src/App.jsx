import { useCallback, useEffect, useState } from "react";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import apiClient from "./api/client";

function HealthStatusPage() {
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
        apiError || "Unable to reach the backend server. Please verify it is running."
      );
      setStatus("error");
    }
  }, []);

  useEffect(() => {
    checkHealth();
  }, [checkHealth]);

  return (
    <main className="min-h-screen flex items-center justify-center p-4">
      <section className="w-full max-w-md rounded-2xl bg-white p-6 shadow-sm border border-[#EFEAF8]">
        <p className="text-xs font-semibold uppercase tracking-wider text-[#6D55A3]">
          HerCycle AI • Phase 1
        </p>
        <h1 className="mt-1 text-2xl font-semibold text-[#2B2438]">
          System Health Status
        </h1>
        <p className="mt-1 text-sm text-[#665F73]">
          Verifies React → Flask API → MySQL connectivity.
        </p>

        <div className="mt-6 rounded-xl bg-[#FBF7F2] p-4 border border-[#EFEAF8]">
          {status === "loading" && (
            <div role="status" className="flex items-center gap-3 text-sm text-[#665F73]">
              <span className="h-3 w-3 rounded-full bg-[#B7A6D9] animate-pulse" />
              <span>Checking backend and database connection…</span>
            </div>
          )}

          {status === "success" && (
            <div className="space-y-2 text-sm">
              <div className="flex items-center justify-between">
                <span className="text-[#665F73]">Flask API</span>
                <span className="rounded-full bg-[#EFEAF8] px-2.5 py-0.5 font-medium text-[#6D55A3]">
                  {healthData?.app || "ok"}
                </span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-[#665F73]">MySQL Database</span>
                <span className="rounded-full bg-[#EFEAF8] px-2.5 py-0.5 font-medium text-[#6D55A3]">
                  {healthData?.database || "ok"}
                </span>
              </div>
            </div>
          )}

          {status === "error" && (
            <div role="alert" className="space-y-1 text-sm text-[#B3261E]">
              <p className="font-semibold">Connection Issue</p>
              <p>{errorMessage}</p>
            </div>
          )}
        </div>

        <button
          type="button"
          onClick={checkHealth}
          disabled={status === "loading"}
          className="mt-5 w-full rounded-xl bg-[#6D55A3] px-4 py-2.5 text-sm font-medium text-white transition hover:opacity-95 disabled:opacity-50 cursor-pointer"
        >
          {status === "loading" ? "Checking…" : "Refresh Status"}
        </button>
      </section>
    </main>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<HealthStatusPage />} />
      </Routes>
    </BrowserRouter>
  );
}
