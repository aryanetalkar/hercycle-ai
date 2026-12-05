"""Pure cycle calculation, validation, and calendar logic (Section 7)."""

import calendar
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


DISCLAIMER_TEXT = "Estimate, not a guarantee. Do not use for contraception."


@dataclass(frozen=True)
class PeriodEntry:
    """Lightweight value object representing a recorded period."""

    id: int | None
    start_date: date
    end_date: date | None = None


def get_user_today(
    timezone_name: str = "Asia/Kolkata",
    now_utc: datetime | None = None,
) -> date:
    """Return today's calendar date in the user's configured timezone."""
    current_utc = now_utc or datetime.now(timezone.utc)
    if current_utc.tzinfo is None:
        current_utc = current_utc.replace(tzinfo=timezone.utc)

    try:
        tz = ZoneInfo(timezone_name)
    except (ZoneInfoNotFoundError, KeyError, ValueError):
        tz = timezone.utc

    return current_utc.astimezone(tz).date()


def validate_period_dates(
    start_date: date,
    end_date: date | None,
    existing_periods: list[PeriodEntry],
    today: date,
    editing_id: int | None = None,
) -> tuple[str, str] | None:
    """Validate period dates against Section 7 rules. Returns (code, message) or None."""
    if start_date > today:
        return ("FUTURE_DATE", "Start date cannot be in the future.")
    if end_date is not None and end_date > today:
        return ("FUTURE_DATE", "End date cannot be in the future.")
    if end_date is not None and end_date < start_date:
        return ("INVALID_DATE_RANGE", "End date cannot be before start date.")

    others = [p for p in existing_periods if p.id != editing_id]

    for p in others:
        if p.start_date == start_date:
            return ("DUPLICATE_PERIOD", "A period starting on this date already exists.")

    if end_date is None:
        for p in others:
            if p.end_date is None:
                return (
                    "ONGOING_PERIOD_EXISTS",
                    "You already have an ongoing period. Please finish it first.",
                )

    new_end = end_date if end_date is not None else date.max
    for p in others:
        other_end = p.end_date if p.end_date is not None else date.max
        if start_date <= other_end and p.start_date <= new_end:
            return (
                "OVERLAPPING_PERIOD",
                "This period overlaps with an existing recorded period.",
            )

    return None


def calculate_cycle_stats(periods: list[PeriodEntry], today: date) -> dict:
    """Compute period lengths, recent cycle lengths, outliers, and current cycle day."""
    sorted_periods = sorted(periods, key=lambda p: p.start_date)

    period_lengths: list[int] = []
    for p in sorted_periods:
        if p.end_date is not None:
            period_lengths.append((p.end_date - p.start_date).days + 1)

    all_cycle_lengths: list[int] = []
    for i in range(1, len(sorted_periods)):
        delta = (sorted_periods[i].start_date - sorted_periods[i - 1].start_date).days
        all_cycle_lengths.append(delta)

    recent_cycle_lengths = all_cycle_lengths[-6:]
    valid_cycle_lengths = [length for length in recent_cycle_lengths if 15 <= length <= 60]
    flagged_outliers = [
        length for length in recent_cycle_lengths if length < 15 or length > 60
    ]

    avg_cycle = (
        round(sum(valid_cycle_lengths) / len(valid_cycle_lengths))
        if valid_cycle_lengths
        else None
    )
    recent_period_lengths = period_lengths[-6:]
    avg_period = (
        round(sum(recent_period_lengths) / len(recent_period_lengths))
        if recent_period_lengths
        else None
    )

    current_cycle_day = None
    last_start = None
    if sorted_periods:
        last_start = sorted_periods[-1].start_date
        diff = (today - last_start).days + 1
        if diff >= 1:
            current_cycle_day = diff

    return {
        "period_count": len(sorted_periods),
        "cycle_lengths": all_cycle_lengths,
        "recent_cycle_lengths": recent_cycle_lengths,
        "valid_cycle_lengths": valid_cycle_lengths,
        "flagged_outliers": flagged_outliers,
        "average_cycle_length": avg_cycle,
        "average_period_length": avg_period,
        "current_cycle_day": current_cycle_day,
        "last_period_start": last_start.isoformat() if last_start else None,
    }


def calculate_prediction(periods: list[PeriodEntry], today: date) -> dict:
    """Compute next period estimate and confidence window per Section 7."""
    stats = calculate_cycle_stats(periods, today)
    sorted_periods = sorted(periods, key=lambda p: p.start_date)
    valid = stats["valid_cycle_lengths"]
    avg = stats["average_cycle_length"]

    if len(sorted_periods) < 2 or not valid or avg is None:
        return {
            "status": "insufficient_data",
            "message": "Not enough data yet",
            "predicted_start": None,
            "window_start": None,
            "window_end": None,
            "confidence": None,
            "notes": [],
            "is_late": False,
            "days_late": 0,
            "disclaimer": DISCLAIMER_TEXT,
        }

    last_start = sorted_periods[-1].start_date
    predicted_start = last_start + timedelta(days=avg)
    window_start = last_start + timedelta(days=min(valid))
    window_end = last_start + timedelta(days=max(valid))

    notes: list[str] = []
    if len(valid) < 3:
        confidence = "low confidence"
        notes.append("low confidence")
    else:
        confidence = "standard"

    if max(valid) - min(valid) > 7:
        notes.append("your cycles vary, so this estimate is uncertain")

    if stats["flagged_outliers"]:
        notes.append(
            "some cycle lengths under 15 or over 60 days were excluded as possible missed entries"
        )

    is_late = today > predicted_start
    days_late = (today - predicted_start).days if is_late else 0
    if is_late:
        message = f"Your period is {days_late} day(s) later than estimated."
    else:
        message = f"Estimated next period around {predicted_start.isoformat()}."

    return {
        "status": "late" if is_late else "estimated",
        "message": message,
        "predicted_start": predicted_start.isoformat(),
        "window_start": window_start.isoformat(),
        "window_end": window_end.isoformat(),
        "confidence": confidence,
        "notes": notes,
        "is_late": is_late,
        "days_late": days_late,
        "disclaimer": DISCLAIMER_TEXT,
    }


def build_calendar_month(
    year: int,
    month: int,
    periods: list[PeriodEntry],
    prediction: dict,
    today: date,
) -> dict:
    """Build day-by-day status flags for a YYYY-MM calendar view."""
    _, num_days = calendar.monthrange(year, month)

    window_start = (
        date.fromisoformat(prediction["window_start"])
        if prediction.get("window_start")
        else None
    )
    window_end = (
        date.fromisoformat(prediction["window_end"])
        if prediction.get("window_end")
        else None
    )

    days: list[dict] = []
    for day_num in range(1, num_days + 1):
        current = date(year, month, day_num)
        is_recorded = False
        for p in periods:
            eff_end = p.end_date if p.end_date is not None else max(p.start_date, today)
            if p.start_date <= current <= eff_end:
                is_recorded = True
                break

        is_estimated = bool(
            window_start and window_end and window_start <= current <= window_end
        )

        days.append(
            {
                "date": current.isoformat(),
                "day": day_num,
                "is_recorded_period": is_recorded,
                "is_estimated_window": is_estimated,
                "is_today": current == today,
            }
        )

    return {
        "month": f"{year:04d}-{month:02d}",
        "today": today.isoformat(),
        "days": days,
        "prediction": prediction,
    }
