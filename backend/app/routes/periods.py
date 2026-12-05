"""Period tracking CRUD, stats, and prediction routes."""

from datetime import date

from flask import Blueprint, Response, jsonify, request
from flask_jwt_extended import get_current_user, jwt_required
from marshmallow import ValidationError

from app.extensions import db
from app.models.period import Period
from app.models.preference import UserPreference
from app.schemas.period import PeriodCreateSchema, PeriodUpdateSchema
from app.services.cycle_service import (
    PeriodEntry,
    calculate_cycle_stats,
    calculate_prediction,
    get_user_today,
    validate_period_dates,
)
from app.services.ownership import get_owned_or_none, scoped_select
from app.utils.errors import error_response

periods_bp = Blueprint("periods", __name__)
create_schema = PeriodCreateSchema()
update_schema = PeriodUpdateSchema()


def _user_today(user_id: int) -> date:
    pref = UserPreference.query.filter_by(user_id=user_id).first()
    tz_name = pref.timezone if pref else "Asia/Kolkata"
    return get_user_today(tz_name)


def _load_entries(user_id: int) -> list[PeriodEntry]:
    rows = db.session.execute(
        scoped_select(Period, user_id).order_by(Period.start_date.asc())
    ).scalars()
    return [PeriodEntry(id=r.id, start_date=r.start_date, end_date=r.end_date) for r in rows]


def _serialize_period(period: Period) -> dict:
    duration = (
        (period.end_date - period.start_date).days + 1
        if period.end_date is not None
        else None
    )
    return {
        "id": period.id,
        "start_date": period.start_date.isoformat(),
        "end_date": period.end_date.isoformat() if period.end_date else None,
        "flow": period.flow,
        "notes": period.notes,
        "duration_days": duration,
        "is_ongoing": period.end_date is None,
    }


@periods_bp.get("")
@jwt_required()
def list_periods() -> tuple[Response, int]:
    """List the authenticated user's periods with optional date range & pagination."""
    user = get_current_user()
    if user is None:
        return error_response("USER_NOT_FOUND", "User account not found.", 401)

    stmt = scoped_select(Period, user.id)
    from_str = request.args.get("from")
    to_str = request.args.get("to")
    try:
        if from_str:
            stmt = stmt.where(Period.start_date >= date.fromisoformat(from_str))
        if to_str:
            stmt = stmt.where(Period.start_date <= date.fromisoformat(to_str))
    except ValueError:
        return error_response(
            "VALIDATION_ERROR",
            "Invalid date filter. Use YYYY-MM-DD.",
            400,
        )

    page = max(1, request.args.get("page", default=1, type=int))
    per_page = min(100, max(1, request.args.get("per_page", default=20, type=int)))

    stmt = stmt.order_by(Period.start_date.desc())
    pagination = db.paginate(stmt, page=page, per_page=per_page, error_out=False)

    return (
        jsonify(
            {
                "items": [_serialize_period(p) for p in pagination.items],
                "page": pagination.page,
                "per_page": pagination.per_page,
                "total": pagination.total,
            }
        ),
        200,
    )


@periods_bp.post("")
@jwt_required()
def create_period() -> tuple[Response, int]:
    """Create a new period entry after validating Section 7 date rules."""
    user = get_current_user()
    if user is None:
        return error_response("USER_NOT_FOUND", "User account not found.", 401)

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return error_response("INVALID_JSON", "Request body must be valid JSON.", 400)

    try:
        data = create_schema.load(payload)
    except ValidationError as err:
        return error_response(
            "VALIDATION_ERROR",
            "Please fix the highlighted fields.",
            400,
            fields=err.messages,
        )

    today = _user_today(user.id)
    existing = _load_entries(user.id)
    date_err = validate_period_dates(
        start_date=data["start_date"],
        end_date=data.get("end_date"),
        existing_periods=existing,
        today=today,
    )
    if date_err:
        code, message = date_err
        return error_response(code, message, 400)

    period = Period(
        user_id=user.id,
        start_date=data["start_date"],
        end_date=data.get("end_date"),
        flow=data.get("flow"),
        notes=data.get("notes"),
    )
    db.session.add(period)
    db.session.commit()
    return jsonify({"period": _serialize_period(period)}), 201


@periods_bp.put("/<int:period_id>")
@jwt_required()
def update_period(period_id: int) -> tuple[Response, int]:
    """Update or finish an existing period owned by the current user."""
    user = get_current_user()
    if user is None:
        return error_response("USER_NOT_FOUND", "User account not found.", 401)

    period = get_owned_or_none(Period, period_id, user.id)
    if period is None:
        return error_response("NOT_FOUND", "Period record not found.", 404)

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return error_response("INVALID_JSON", "Request body must be valid JSON.", 400)

    try:
        data = update_schema.load(payload)
    except ValidationError as err:
        return error_response(
            "VALIDATION_ERROR",
            "Please fix the highlighted fields.",
            400,
            fields=err.messages,
        )

    new_start = data.get("start_date", period.start_date)
    new_end = data["end_date"] if "end_date" in data else period.end_date

    today = _user_today(user.id)
    existing = _load_entries(user.id)
    date_err = validate_period_dates(
        start_date=new_start,
        end_date=new_end,
        existing_periods=existing,
        today=today,
        editing_id=period.id,
    )
    if date_err:
        code, message = date_err
        return error_response(code, message, 400)

    period.start_date = new_start
    period.end_date = new_end
    if "flow" in data:
        period.flow = data["flow"]
    if "notes" in data:
        period.notes = data["notes"]

    db.session.commit()
    return jsonify({"period": _serialize_period(period)}), 200


@periods_bp.delete("/<int:period_id>")
@jwt_required()
def delete_period(period_id: int) -> tuple[Response, int]:
    """Delete a period owned by the current user."""
    user = get_current_user()
    if user is None:
        return error_response("USER_NOT_FOUND", "User account not found.", 401)

    period = get_owned_or_none(Period, period_id, user.id)
    if period is None:
        return error_response("NOT_FOUND", "Period record not found.", 404)

    db.session.delete(period)
    db.session.commit()
    return jsonify({"message": "Period deleted."}), 200


@periods_bp.get("/stats")
@jwt_required()
def period_stats() -> tuple[Response, int]:
    """Return server-computed cycle statistics."""
    user = get_current_user()
    if user is None:
        return error_response("USER_NOT_FOUND", "User account not found.", 401)

    today = _user_today(user.id)
    entries = _load_entries(user.id)
    return jsonify(calculate_cycle_stats(entries, today)), 200


@periods_bp.get("/prediction")
@jwt_required()
def period_prediction() -> tuple[Response, int]:
    """Return server-computed next period estimate."""
    user = get_current_user()
    if user is None:
        return error_response("USER_NOT_FOUND", "User account not found.", 401)

    today = _user_today(user.id)
    entries = _load_entries(user.id)
    return jsonify(calculate_prediction(entries, today)), 200
