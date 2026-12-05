import { useCallback, useEffect, useState } from "react";
import { getCalendarMonthRequest } from "../api/periods";
import MonthCalendar from "../components/calendar/MonthCalendar";
import { Card, ErrorState, Spinner } from "../components/ui";

function currentMonthString() {
  const now = new Date();
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}`;
}

function shiftMonth(ym, delta) {
  const [y, m] = ym.split("-").map(Number);
  const d = new Date(y, m - 1 + delta, 1);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`;
}

function formatMonthLabel(ym) {
  const [y, m] = ym.split("-").map(Number);
  return new Date(y, m - 1, 1).toLocaleDateString(undefined, {
    month: "long",
    year: "numeric",
  });
}

export default function CalendarPage() {
  const [month, setMonth] = useState(currentMonthString);
  const [calendarData, setCalendarData] = useState(null);
  const [status, setStatus] = useState("loading");

  const loadMonth = useCallback(async () => {
    setStatus("loading");
    try {
      const data = await getCalendarMonthRequest(month);
      setCalendarData(data);
      setStatus("success");
    } catch {
      setStatus("error");
    }
  }, [month]);

  useEffect(() => {
    loadMonth();
  }, [loadMonth]);

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-ink sm:text-3xl">
          Cycle Calendar
        </h1>
        <p className="mt-1 text-sm text-muted">
          View recorded periods and estimated cycle windows by month.
        </p>
      </div>

      {status === "loading" && (
        <div className="flex min-h-[30vh] items-center justify-center">
          <Spinner label="Loading calendar…" />
        </div>
      )}

      {status === "error" && (
        <ErrorState
          title="Could not load calendar"
          message="Please try again."
          onRetry={loadMonth}
        />
      )}

      {status === "success" && calendarData && (
        <>
          <MonthCalendar
            monthLabel={formatMonthLabel(calendarData.month)}
            days={calendarData.days}
            onPrevMonth={() => setMonth((m) => shiftMonth(m, -1))}
            onNextMonth={() => setMonth((m) => shiftMonth(m, 1))}
            onToday={() => setMonth(currentMonthString())}
          />

          <Card className="space-y-1">
            <p className="text-sm font-medium text-ink">
              {calendarData.prediction?.message}
            </p>
            {calendarData.prediction?.notes?.length > 0 && (
              <p className="text-xs text-muted">
                {calendarData.prediction.notes.join(" • ")}
              </p>
            )}
          </Card>
        </>
      )}
    </div>
  );
}
