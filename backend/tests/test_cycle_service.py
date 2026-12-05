"""Unit tests for pure cycle calculation, validation, and calendar logic."""

from datetime import date, datetime, timezone

from app.services.cycle_service import (
    PeriodEntry,
    build_calendar_month,
    calculate_cycle_stats,
    calculate_prediction,
    get_user_today,
    validate_period_dates,
)


def test_zero_and_one_period_return_not_enough_data():
    today = date(2026, 5, 10)
    assert calculate_prediction([], today)["message"] == "Not enough data yet"

    one = [PeriodEntry(id=1, start_date=date(2026, 5, 1), end_date=date(2026, 5, 5))]
    pred = calculate_prediction(one, today)
    stats = calculate_cycle_stats(one, today)
    assert pred["message"] == "Not enough data yet"
    assert pred["predicted_start"] is None
    assert stats["current_cycle_day"] == 10
    assert stats["average_period_length"] == 5


def test_two_periods_low_confidence():
    periods = [
        PeriodEntry(id=1, start_date=date(2026, 3, 1), end_date=date(2026, 3, 5)),
        PeriodEntry(id=2, start_date=date(2026, 3, 30), end_date=date(2026, 4, 3)),
    ]
    pred = calculate_prediction(periods, date(2026, 4, 10))
    assert pred["confidence"] == "low confidence"
    assert "low confidence" in pred["notes"]
    assert pred["predicted_start"] == "2026-04-28"


def test_many_periods_uses_most_recent_6_and_irregular_warning():
    # 8 periods -> 7 cycle lengths; oldest (40) should be ignored, recent 6 used
    starts = [
        date(2025, 9, 1),
        date(2025, 10, 11),  # 40 (7th oldest -> excluded from recent 6)
        date(2025, 11, 5),   # 25
        date(2025, 12, 10),  # 35 (diff > 7 -> uncertain)
        date(2026, 1, 7),    # 28
        date(2026, 2, 4),    # 28
        date(2026, 3, 4),    # 28
        date(2026, 4, 1),    # 28
    ]
    periods = [PeriodEntry(id=i, start_date=d) for i, d in enumerate(starts, 1)]
    stats = calculate_cycle_stats(periods, date(2026, 4, 10))
    assert stats["recent_cycle_lengths"] == [25, 35, 28, 28, 28, 28]
    assert stats["average_cycle_length"] == 29  # round(172/6) = 29

    pred = calculate_prediction(periods, date(2026, 4, 10))
    assert pred["confidence"] == "standard"
    assert "your cycles vary, so this estimate is uncertain" in pred["notes"]
    assert pred["predicted_start"] == "2026-04-30"
    assert pred["window_start"] == "2026-04-26"
    assert pred["window_end"] == "2026-05-06"


def test_missed_month_outlier_excluded_and_all_outliers():
    periods = [
        PeriodEntry(id=1, start_date=date(2026, 1, 1)),
        PeriodEntry(id=2, start_date=date(2026, 3, 15)),  # 73 days (> 60 outlier)
        PeriodEntry(id=3, start_date=date(2026, 4, 12)),  # 28 days
    ]
    stats = calculate_cycle_stats(periods, date(2026, 4, 20))
    assert stats["flagged_outliers"] == [73]
    assert stats["valid_cycle_lengths"] == [28]
    assert stats["average_cycle_length"] == 28

    only_outlier = [
        PeriodEntry(id=1, start_date=date(2026, 1, 1)),
        PeriodEntry(id=2, start_date=date(2026, 3, 15)),
    ]
    assert calculate_prediction(only_outlier, date(2026, 4, 1))["message"] == "Not enough data yet"


def test_late_period_does_not_roll_forward():
    periods = [
        PeriodEntry(id=1, start_date=date(2026, 3, 1)),
        PeriodEntry(id=2, start_date=date(2026, 3, 29)),
    ]
    pred = calculate_prediction(periods, date(2026, 4, 30))
    assert pred["status"] == "late"
    assert pred["is_late"] is True
    assert pred["days_late"] == 4  # predicted 2026-04-26, today 2026-04-30
    assert pred["predicted_start"] == "2026-04-26"


def test_leap_year_and_year_boundary():
    leap_periods = [
        PeriodEntry(id=1, start_date=date(2024, 2, 10)),
        PeriodEntry(id=2, start_date=date(2024, 3, 9)),  # 28 days across Feb 29
    ]
    stats_leap = calculate_cycle_stats(leap_periods, date(2024, 3, 10))
    assert stats_leap["cycle_lengths"] == [28]

    year_boundary = [
        PeriodEntry(id=1, start_date=date(2025, 12, 20)),
        PeriodEntry(id=2, start_date=date(2026, 1, 17)),
    ]
    stats_yb = calculate_cycle_stats(year_boundary, date(2026, 1, 20))
    assert stats_yb["cycle_lengths"] == [28]


def test_timezone_around_midnight():
    utc_instant = datetime(2026, 5, 1, 20, 0, tzinfo=timezone.utc)
    assert get_user_today("UTC", utc_instant) == date(2026, 5, 1)
    assert get_user_today("Asia/Kolkata", utc_instant) == date(2026, 5, 2)


def test_validation_rules_and_calendar_month():
    today = date(2026, 5, 15)
    existing = [
        PeriodEntry(id=1, start_date=date(2026, 4, 1), end_date=date(2026, 4, 5)),
        PeriodEntry(id=2, start_date=date(2026, 5, 10), end_date=None),
    ]

    assert validate_period_dates(date(2026, 5, 20), None, existing, today)[0] == "FUTURE_DATE"
    assert validate_period_dates(date(2026, 3, 10), date(2026, 3, 8), existing, today)[0] == "INVALID_DATE_RANGE"
    assert validate_period_dates(date(2026, 4, 1), date(2026, 4, 4), existing, today)[0] == "DUPLICATE_PERIOD"
    assert validate_period_dates(date(2026, 5, 12), None, existing, today)[0] == "ONGOING_PERIOD_EXISTS"
    assert validate_period_dates(date(2026, 4, 3), date(2026, 4, 7), existing, today)[0] == "OVERLAPPING_PERIOD"

    pred = calculate_prediction(existing, today)
    cal = build_calendar_month(2026, 5, existing, pred, today)
    day_10 = next(d for d in cal["days"] if d["date"] == "2026-05-10")
    day_15 = next(d for d in cal["days"] if d["date"] == "2026-05-15")
    assert day_10["is_recorded_period"] is True
    assert day_15["is_today"] is True
