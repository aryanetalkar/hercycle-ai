"""Shared helpers for daily symptom, mood, and journal tracking."""

from datetime import date

from flask import request

from app.extensions import db
from app.models.preference import UserPreference
from app.services.cycle_service import get_user_today
from app.services.ownership import scoped_select


def get_today_for_user(user_id: int) -> date:
    """Return today's date in the user's configured timezone."""
    pref = UserPreference.query.filter_by(user_id=user_id).first()
    return get_user_today(pref.timezone if pref else "Asia/Kolkata")


def paginate_date_scoped(model, date_column, user_id: int):
    """Apply optional from/to date filters and pagination (max 100 per page)."""
    stmt = scoped_select(model, user_id)
    from_str = request.args.get("from")
    to_str = request.args.get("to")

    if from_str:
        stmt = stmt.where(date_column >= date.fromisoformat(from_str))
    if to_str:
        stmt = stmt.where(date_column <= date.fromisoformat(to_str))

    page = max(1, request.args.get("page", default=1, type=int))
    per_page = min(100, max(1, request.args.get("per_page", default=20, type=int)))
    stmt = stmt.order_by(date_column.desc(), model.id.desc())
    return db.paginate(stmt, page=page, per_page=per_page, error_out=False)
