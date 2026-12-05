import { ChevronLeft, ChevronRight } from "lucide-react";
import { Button, Card } from "../ui";

const WEEKDAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];

export default function MonthCalendar({
  monthLabel,
  days = [],
  onPrevMonth,
  onNextMonth,
  onToday,
}) {
  const firstDayOffset = days.length
    ? new Date(`${days[0].date}T00:00:00`).getDay()
    : 0;

  return (
    <Card className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-xl font-semibold text-ink">{monthLabel}</h2>
        <div className="flex items-center gap-2">
          <Button
            variant="secondary"
            size="sm"
            onClick={onPrevMonth}
            aria-label="Previous month"
          >
            <ChevronLeft className="h-4 w-4" aria-hidden="true" />
          </Button>
          <Button variant="ghost" size="sm" onClick={onToday}>
            Today
          </Button>
          <Button
            variant="secondary"
            size="sm"
            onClick={onNextMonth}
            aria-label="Next month"
          >
            <ChevronRight className="h-4 w-4" aria-hidden="true" />
          </Button>
        </div>
      </div>

      {/* Legend */}
      <div className="flex flex-wrap gap-4 text-xs text-muted">
        <span className="inline-flex items-center gap-1.5">
          <span className="inline-block h-3.5 w-3.5 rounded bg-primary" />
          Recorded period
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="inline-block h-3.5 w-3.5 rounded border-2 border-dashed border-primary" />
          Estimated window
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="inline-block h-3.5 w-3.5 rounded ring-2 ring-ink" />
          Today
        </span>
      </div>

      {/* Calendar grid */}
      <div className="grid grid-cols-7 gap-1.5 text-center sm:gap-2">
        {WEEKDAYS.map((day) => (
          <div key={day} className="py-1 text-xs font-semibold text-muted">
            {day}
          </div>
        ))}

        {Array.from({ length: firstDayOffset }).map((_, idx) => (
          <div key={`empty-${idx}`} aria-hidden="true" />
        ))}

        {days.map((item) => {
          let cellClasses =
            "flex min-h-[48px] flex-col items-center justify-center rounded-xl p-1 text-sm transition-colors ";

          if (item.is_recorded_period) {
            cellClasses += "bg-primary text-white font-semibold ";
          } else if (item.is_estimated_window) {
            cellClasses +=
              "border-2 border-dashed border-primary bg-lavender-light/50 text-ink font-medium ";
          } else {
            cellClasses += "bg-cream text-ink ";
          }

          if (item.is_today) {
            cellClasses += "ring-2 ring-offset-2 ring-ink ";
          }

          return (
            <div key={item.date} className={cellClasses} title={item.date}>
              <span>{item.day}</span>
              {item.is_recorded_period && (
                <span className="text-[10px] leading-none opacity-90">
                  Period
                </span>
              )}
              {!item.is_recorded_period && item.is_estimated_window && (
                <span className="text-[10px] leading-none text-primary">
                  Est.
                </span>
              )}
            </div>
          );
        })}
      </div>

      <p className="text-xs text-muted">
        Estimate, not a guarantee. Do not use for contraception.
      </p>
    </Card>
  );
}
