"""Monthly calendar route returning period and estimated window statuses."""

from flask import Blueprint, Response, jsonify, request
from flask_jwt_extended import get_current_user, jwt_required

from app.extensions import db
from app.models.period import Period
from app.models.preference import UserPreference
from app.services.cycle_service import (
    PeriodEntry,
    build_calendar_month,
    calculate_prediction,
    get_user_today,
)
from app.services.ownership import scoped_select
from app.utils.errors import error_response

calendar_bp = Blueprint("calendar", __name__)


@calendar_bp.get("")
@jwt_required()
def get_calendar() -> tuple[Response, int]:
    """Return day-by-day status for ?month=YYYY-MM (defaults to current month)."""
    user = get_current_user()
    if user is None:
        return error_response("USER_NOT_FOUND", "User account not found.", 401)

    pref = UserPreference.query.filter_by(user_id=user.id).first()
    today = get_user_today(pref.timezone if pref else "Asia/Kolkata")

    month_param = request.args.get("month")
    if month_param:
        try:
            parts = month_param.split("-")
            if len(parts) != 2:
                raise ValueError
            year, month = int(parts[0]), int(parts[1])
            if not (1900 <= year <= 2100 and 1 <= month <= 12):
                raise ValueError
        except ValueError:
            return error_response(
                "VALIDATION_ERROR",
                "Invalid month format. Expected YYYY-MM.",
                400,
                fields={"month": ["Use YYYY-MM format."]},
            )
    else:
        year, month = today.year, today.month

    rows = db.session.execute(
        scoped_select(Period, user.id).order_by(Period.start_date.asc())
    ).scalars()
    entries = [PeriodEntry(id=r.id, start_date=r.start_date, end_date=r.end_date) for r in rows]
    prediction = calculate_prediction(entries, today)

    return jsonify(build_calendar_month(year, month, entries, prediction, today)), 200
