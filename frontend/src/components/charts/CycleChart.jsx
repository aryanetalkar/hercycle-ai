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

export default function CycleChart({ cycleLengths = [], averageLength = null }) {
  if (!cycleLengths.length) {
    return (
      <EmptyState
        title="Not enough cycle history for a chart"
        description="Record at least two period start dates to see your cycle length history."
      />
    );
  }

  const labels = cycleLengths.map((_, idx) => `Cycle ${idx + 1}`);
  const data = {
    labels,
    datasets: [
      {
        label: "Cycle length (days)",
        data: cycleLengths,
        backgroundColor: "#6D55A3",
        borderRadius: 8,
      },
    ],
  };

  const options = {
    responsive: true,
    maintainAspectRatio: false,
    plugins: {
      legend: { display: false },
    },
    scales: {
      y: {
        beginAtZero: true,
        suggestedMax: 45,
        ticks: { stepSize: 5 },
      },
    },
  };

  return (
    <Card className="space-y-3">
      <div className="flex items-center justify-between">
        <h2 className="text-lg font-semibold text-ink">Cycle Length History</h2>
        {averageLength && (
          <span className="rounded-full bg-lavender-light px-3 py-0.5 text-xs font-medium text-primary">
            Avg: {averageLength} days
          </span>
        )}
      </div>
      <div className="h-56 w-full">
        <Bar data={data} options={options} />
      </div>
      <p className="text-xs text-muted">
        Summary: {cycleLengths.length} recent cycle(s) recorded (
        {cycleLengths.join(", ")} days).
        {averageLength ? ` Average valid cycle length: ${averageLength} days.` : ""}
      </p>
    </Card>
  );
}
