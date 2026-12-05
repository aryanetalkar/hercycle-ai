"""Dashboard summary route returning real user stats and counts."""

from flask import Blueprint, Response, jsonify
from flask_jwt_extended import get_current_user, jwt_required

from app.extensions import db
from app.models.journal import HealthJournal
from app.models.mood import Mood
from app.models.period import Period
from app.models.preference import UserPreference
from app.models.reminder import Reminder
from app.models.symptom import Symptom
from app.services.cycle_service import (
    PeriodEntry,
    calculate_cycle_stats,
    calculate_prediction,
    get_user_today,
)
from app.services.ownership import scoped_select
from app.utils.errors import error_response

dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.get("")
@jwt_required()
def get_dashboard() -> tuple[Response, int]:
    """Return real summary values, cycle stats, and prediction for the user."""
    user = get_current_user()
    if user is None:
        return error_response("USER_NOT_FOUND", "User account not found.", 401)

    pref = UserPreference.query.filter_by(user_id=user.id).first()
    today = get_user_today(pref.timezone if pref else "Asia/Kolkata")

    period_rows = db.session.execute(
        scoped_select(Period, user.id).order_by(Period.start_date.asc())
    ).scalars().all()
    entries = [
        PeriodEntry(id=r.id, start_date=r.start_date, end_date=r.end_date)
        for r in period_rows
    ]

    stats = calculate_cycle_stats(entries, today)
    prediction = calculate_prediction(entries, today)

    symptom_count = db.session.query(Symptom).filter_by(user_id=user.id).count()
    mood_count = db.session.query(Mood).filter_by(user_id=user.id).count()
    journal_count = db.session.query(HealthJournal).filter_by(user_id=user.id).count()
    reminder_count = (
        db.session.query(Reminder).filter_by(user_id=user.id, enabled=True).count()
    )

    return (
        jsonify(
            {
                "greeting_name": user.name,
                "cycle_day": stats["current_cycle_day"],
                "estimated_next_period": prediction["predicted_start"],
                "average_cycle_length": stats["average_cycle_length"],
                "prediction": prediction,
                "stats": stats,
                "counts": {
                    "periods": len(entries),
                    "symptoms": symptom_count,
                    "moods": mood_count,
                    "journal_entries": journal_count,
                    "active_reminders": reminder_count,
                },
            }
        ),
        200,
    )
