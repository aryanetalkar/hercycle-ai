import {
  BarElement,
  CategoryScale,
  Chart as ChartJS,
  Legend,
  LinearScale,
  Tooltip,
} from "chart.js";
import { Bar } from "react-chartjs-2";
import { Card, EmptyState } from "../ui";

ChartJS.register(CategoryScale, LinearScale, BarElement, Tooltip, Legend);

export default function MoodChart({ moodOverview = {} }) {
  const entries = Object.entries(moodOverview);
  if (!entries.length) {
    return (
      <EmptyState
        title="No moods logged in the last 30 days"
        description="Log your daily mood to see patterns over time."
      />
    );
  }

  const labels = entries.map(([mood]) => mood.charAt(0).toUpperCase() + mood.slice(1));
  const counts = entries.map(([, count]) => count);

  const data = {
    labels,
    datasets: [
      {
        label: "Days logged",
        data: counts,
        backgroundColor: "#B7A6D9",
        borderColor: "#6D55A3",
        borderWidth: 1,
        borderRadius: 8,
      },
    ],
  };

  const options = {
    responsive: true,
    maintainAspectRatio: false,
    plugins: { legend: { display: false } },
    scales: {
      y: { beginAtZero: true, ticks: { stepSize: 1 } },
    },
  };

  return (
    <Card className="space-y-3">
      <h2 className="text-lg font-semibold text-ink">30-Day Mood Overview</h2>
      <div className="h-52 w-full">
        <Bar data={data} options={options} />
      </div>
      <p className="text-xs text-muted">
        Summary:{" "}
        {entries.map(([m, c]) => `${m} (${c})`).join(", ")}.
      </p>
    </Card>
  );
}
