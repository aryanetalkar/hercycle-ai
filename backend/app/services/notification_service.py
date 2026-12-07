"""Reminder scheduling, timezone conversion, repeat rules, and due notifications."""

import calendar
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.extensions import db
from app.models.period import Period
from app.models.preference import UserPreference
from app.models.reminder import Reminder
from app.models.user import utc_now
from app.services.cycle_service import (
    PeriodEntry,
    calculate_prediction,
    get_user_today,
)
from app.services.ownership import scoped_select


def _get_tz(tz_name: str):
    try:
        return ZoneInfo(tz_name)
    except (ZoneInfoNotFoundError, KeyError, ValueError):
        return timezone.utc


def local_iso_to_utc_naive(dt_str: str, tz_name: str) -> datetime:
    """Parse an ISO datetime string (naive=user local tz, aware=converted) to naive UTC."""
    parsed = datetime.fromisoformat(dt_str.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=_get_tz(tz_name))
    return parsed.astimezone(timezone.utc).replace(tzinfo=None)


def utc_naive_to_local_iso(dt_utc: datetime, tz_name: str) -> str:
    """Convert stored naive UTC datetime to ISO string in user's timezone."""
    aware = dt_utc.replace(tzinfo=timezone.utc)
    return aware.astimezone(_get_tz(tz_name)).isoformat()


def advance_reminder_time(current_utc: datetime, repeat_rule: str) -> datetime:
    """Compute next reminder UTC datetime for daily, weekly, or monthly repeat rules."""
    if repeat_rule == "daily":
        return current_utc + timedelta(days=1)
    if repeat_rule == "weekly":
        return current_utc + timedelta(days=7)
    if repeat_rule == "monthly":
        year = current_utc.year + (1 if current_utc.month == 12 else 0)
        month = 1 if current_utc.month == 12 else current_utc.month + 1
        max_day = calendar.monthrange(year, month)[1]
        day = min(current_utc.day, max_day)
        return current_utc.replace(year=year, month=month, day=day)
    return current_utc


def compute_due_notifications(user_id: int, now_utc: datetime | None = None) -> list[dict]:
    """Compute due custom reminders and upcoming-period notifications on request."""
    now = now_utc or utc_now()
    pref = UserPreference.query.filter_by(user_id=user_id).first()
    tz_name = pref.timezone if pref else "Asia/Kolkata"
    notifications: list[dict] = []

    # 1. Custom reminders due now
    reminders = db.session.execute(
        scoped_select(Reminder, user_id)
        .where(Reminder.enabled.is_(True), Reminder.remind_at <= now)
        .order_by(Reminder.remind_at.asc())
    ).scalars().all()

    for r in reminders:
        if r.last_dismissed_at is not None and r.last_dismissed_at >= r.remind_at:
            continue
        notifications.append(
            {
                "id": f"reminder-{r.id}",
                "reminder_id": r.id,
                "type": "custom_reminder",
                "title": r.title,
                "due_at": utc_naive_to_local_iso(r.remind_at, tz_name),
                "repeat_rule": r.repeat_rule,
                # Generic browser notification wording with zero health details
                "generic_notice": "You have a scheduled HerCycle AI reminder.",
            }
        )

    # 2. Upcoming-period reminder (if enabled in preferences)
    if pref and pref.period_reminders:
        today = get_user_today(tz_name, now.replace(tzinfo=timezone.utc))
        period_rows = db.session.execute(
            scoped_select(Period, user_id).order_by(Period.start_date.asc())
        ).scalars().all()
        entries = [
            PeriodEntry(id=p.id, start_date=p.start_date, end_date=p.end_date)
            for p in period_rows
        ]
        pred = calculate_prediction(entries, today)
        if pred.get("predicted_start"):
            pred_date = date.fromisoformat(pred["predicted_start"])
            days_until = (pred_date - today).days
            if 0 <= days_until <= int(pref.reminder_days_before):
                notifications.append(
                    {
                        "id": f"period-upcoming-{pred['predicted_start']}",
                        "reminder_id": None,
                        "type": "period_reminder",
                        "title": (
                            "Your estimated cycle start is today."
                            if days_until == 0
                            else f"Estimated cycle start in {days_until} day(s)."
                        ),
                        "due_at": pred["predicted_start"],
                        "repeat_rule": "none",
                        "generic_notice": "You have an upcoming HerCycle AI calendar update.",
                    }
                )

    return notifications
