"""Dashboard summary route returning real user counts or null."""

from flask import Blueprint, Response, jsonify
from flask_jwt_extended import get_current_user, jwt_required

from app.extensions import db
from app.models.journal import HealthJournal
from app.models.mood import Mood
from app.models.period import Period
from app.models.reminder import Reminder
from app.models.symptom import Symptom
from app.utils.errors import error_response

dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.get("")
@jwt_required()
def get_dashboard() -> tuple[Response, int]:
    """Return real summary values or null for the authenticated user."""
    user = get_current_user()
    if user is None:
        return error_response("USER_NOT_FOUND", "User account not found.", 401)

    period_count = db.session.query(Period).filter_by(user_id=user.id).count()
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
                "cycle_day": None,
                "estimated_next_period": None,
                "average_cycle_length": None,
                "counts": {
                    "periods": period_count,
                    "symptoms": symptom_count,
                    "moods": mood_count,
                    "journal_entries": journal_count,
                    "active_reminders": reminder_count,
                },
            }
        ),
        200,
    )
