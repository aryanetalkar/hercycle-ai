import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  BarElement,
  CategoryScale,
  Chart as ChartJS,
  Legend,
  LinearScale,
  Tooltip,
} from "chart.js";
import { Bar } from "react-chartjs-2";
import { BookOpen } from "lucide-react";
import { getInsightsRequest } from "../api/phase11";
import { Card, EmptyState, ErrorState, Spinner, Toast } from "../components/ui";

ChartJS.register(CategoryScale, LinearScale, BarElement, Tooltip, Legend);

export default function Insights() {
  const [data, setData] = useState(null);
  const [status, setStatus] = useState("loading");

  const loadInsights = useCallback(async () => {
    setStatus("loading");
    try {
      const res = await getInsightsRequest();
      setData(res);
      setStatus("success");
    } catch {
      setStatus("error");
    }
  }, []);

  useEffect(() => {
    loadInsights();
  }, [loadInsights]);

  if (status === "loading") {
    return (
      <div className="flex min-h-[40vh] items-center justify-center">
        <Spinner label="Computing insights…" />
      </div>
    );
  }

  if (status === "error" || !data) {
    return (
      <ErrorState
        title="Could not load insights"
        message="Please try again."
        onRetry={loadInsights}
      />
    );
  }

  const cv = data.cycle_variation;
  const sym = data.symptoms_summary;
  const mood = data.mood_summary;

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-ink sm:text-3xl">
          Personal Insights
        </h1>
        <p className="mt-1 text-sm text-muted">
          Rule-based summaries over your recorded history (last {data.window_days}{" "}
          days).
        </p>
      </div>

      <Toast
        tone="info"
        message="Observations, not a diagnosis. Consult a healthcare professional for medical advice."
      />

      {/* Cycle Variation */}
      <Card className="space-y-2">
        <h2 className="text-lg font-semibold text-ink">Cycle Length Variation</h2>
        {!cv.has_enough_data ? (
          <p className="text-sm text-muted">{cv.message}</p>
        ) : (
          <div className="grid gap-4 sm:grid-cols-4 text-sm">
            <div>
              <p className="text-muted">Average</p>
              <p className="text-xl font-semibold text-ink">{cv.average_length} days</p>
            </div>
            <div>
              <p className="text-muted">Shortest</p>
              <p className="text-xl font-semibold text-ink">{cv.min_length} days</p>
            </div>
            <div>
              <p className="text-muted">Longest</p>
              <p className="text-xl font-semibold text-ink">{cv.max_length} days</p>
            </div>
            <div>
              <p className="text-muted">Variation</p>
              <p className="text-xl font-semibold text-ink">{cv.variation_days} days</p>
            </div>
          </div>
        )}
      </Card>

      {/* Symptoms & Moods */}
      <div className="grid gap-6 lg:grid-cols-2">
        {!sym.has_enough_data ? (
          <EmptyState
            title="Not enough symptom logs yet"
            description="Log at least 2 symptoms in the last 90 days to see frequent patterns."
          />
        ) : (
          <Card className="space-y-3">
            <h2 className="text-lg font-semibold text-ink">
              Most Frequent Symptoms (90 Days)
            </h2>
            <div className="h-52">
              <Bar
                data={{
                  labels: sym.top_symptoms.map((s) => s.symptom.replace("_", " ")),
                  datasets: [
                    {
                      label: "Logs",
                      data: sym.top_symptoms.map((s) => s.count),
                      backgroundColor: "#6D55A3",
                      borderRadius: 8,
                    },
                  ],
                }}
                options={{
                  responsive: true,
                  maintainAspectRatio: false,
                  plugins: { legend: { display: false } },
                  scales: { y: { beginAtZero: true, ticks: { stepSize: 1 } } },
                }}
              />
            </div>
            <p className="text-xs text-muted">
              Summary:{" "}
              {sym.top_symptoms
                .map((s) => `${s.symptom.replace("_", " ")} (${s.count}x, avg ${s.avg_intensity}/5)`)
                .join(", ")}
              .
            </p>
          </Card>
        )}

        {!mood.has_enough_data ? (
          <EmptyState
            title="Not enough mood logs yet"
            description="Log at least 2 moods in the last 90 days to see mood patterns."
          />
        ) : (
          <Card className="space-y-3">
            <h2 className="text-lg font-semibold text-ink">
              Mood Patterns (90 Days)
            </h2>
            <div className="h-52">
              <Bar
                data={{
                  labels: mood.patterns.map((m) => m.mood),
                  datasets: [
                    {
                      label: "Logs",
                      data: mood.patterns.map((m) => m.count),
                      backgroundColor: "#B7A6D9",
                      borderRadius: 8,
                    },
                  ],
                }}
                options={{
                  responsive: true,
                  maintainAspectRatio: false,
                  plugins: { legend: { display: false } },
                  scales: { y: { beginAtZero: true, ticks: { stepSize: 1 } } },
                }}
              />
            </div>
            <p className="text-xs text-muted">
              Summary:{" "}
              {mood.patterns.map((m) => `${m.mood} (${m.count})`).join(", ")}.
            </p>
          </Card>
        )}
      </div>

      {/* Linked Education */}
      {data.suggestions?.length > 0 && (
        <Card className="space-y-3">
          <h2 className="text-lg font-semibold text-ink">
            Suggested Reading
          </h2>
          <div className="grid gap-3 sm:grid-cols-2">
            {data.suggestions.map((sug) => (
              <Link
                key={sug.slug}
                to={`/learn/${sug.slug}`}
                className="flex items-start gap-3 rounded-xl border border-lavender-light bg-cream p-3.5 hover:bg-lavender-light/50 transition-colors"
              >
                <BookOpen className="mt-0.5 h-4 w-4 shrink-0 text-primary" aria-hidden="true" />
                <div>
                  <p className="text-sm font-semibold text-ink">{sug.title}</p>
                  <p className="text-xs text-muted">{sug.reason}</p>
                </div>
              </Link>
            ))}
          </div>
        </Card>
      )}
    </div>
  );
}
