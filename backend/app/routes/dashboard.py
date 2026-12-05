"""Dashboard summary route returning real user stats, symptoms, moods, and counts."""

from datetime import timedelta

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
    """Return real summary values, cycle stats, prediction, symptoms, and mood counts."""
    user = get_current_user()
    if user is None:
        return error_response("USER_NOT_FOUND", "User account not found.", 401)

    pref = UserPreference.query.filter_by(user_id=user.id).first()
    today = get_user_today(pref.timezone if pref else "Asia/Kolkata")
    cutoff_30d = today - timedelta(days=30)

    period_rows = db.session.execute(
        scoped_select(Period, user.id).order_by(Period.start_date.asc())
    ).scalars().all()
    entries = [
        PeriodEntry(id=r.id, start_date=r.start_date, end_date=r.end_date)
        for r in period_rows
    ]

    stats = calculate_cycle_stats(entries, today)
    prediction = calculate_prediction(entries, today)

    recent_symptom_rows = db.session.execute(
        scoped_select(Symptom, user.id)
        .order_by(Symptom.log_date.desc(), Symptom.id.desc())
        .limit(5)
    ).scalars().all()
    recent_symptoms = [
        {
            "id": s.id,
            "log_date": s.log_date.isoformat(),
            "symptom_type": s.symptom_type,
            "custom_name": s.custom_name,
            "intensity": s.intensity,
        }
        for s in recent_symptom_rows
    ]

    mood_rows_30d = db.session.execute(
        scoped_select(Mood, user.id).where(Mood.log_date >= cutoff_30d)
    ).scalars().all()
    mood_overview: dict[str, int] = {}
    for m in mood_rows_30d:
        mood_overview[m.mood] = mood_overview.get(m.mood, 0) + 1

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
                "recent_symptoms": recent_symptoms,
                "mood_overview": mood_overview,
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
