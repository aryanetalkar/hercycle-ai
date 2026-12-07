"""Reminders CRUD, dismiss, and in-app due notifications routes."""

from flask import Blueprint, Response, jsonify, request
from flask_jwt_extended import get_current_user, jwt_required
from marshmallow import ValidationError

from app.extensions import db
from app.models.preference import UserPreference
from app.models.reminder import Reminder
from app.models.user import utc_now
from app.schemas.reminder import ReminderSchema
from app.services.notification_service import (
    advance_reminder_time,
    compute_due_notifications,
    local_iso_to_utc_naive,
    utc_naive_to_local_iso,
)
from app.services.ownership import get_owned_or_none, scoped_select
from app.utils.errors import error_response

reminders_bp = Blueprint("reminders", __name__)
notifications_bp = Blueprint("notifications", __name__)
reminder_schema = ReminderSchema()


def _user_tz(user_id: int) -> str:
    pref = UserPreference.query.filter_by(user_id=user_id).first()
    return pref.timezone if pref else "Asia/Kolkata"


def _serialize_reminder(r: Reminder, tz_name: str) -> dict:
    return {
        "id": r.id,
        "title": r.title,
        "remind_at_utc": r.remind_at.isoformat() + "Z",
        "remind_at_local": utc_naive_to_local_iso(r.remind_at, tz_name),
        "repeat_rule": r.repeat_rule,
        "enabled": r.enabled,
        "last_dismissed_at": (
            r.last_dismissed_at.isoformat() + "Z" if r.last_dismissed_at else None
        ),
    }


@reminders_bp.get("")
@jwt_required()
def list_reminders() -> tuple[Response, int]:
    user = get_current_user()
    if user is None:
        return error_response("USER_NOT_FOUND", "User account not found.", 401)

    tz_name = _user_tz(user.id)
    rows = db.session.execute(
        scoped_select(Reminder, user.id).order_by(Reminder.remind_at.asc())
    ).scalars().all()
    return jsonify({"items": [_serialize_reminder(r, tz_name) for r in rows], "timezone": tz_name}), 200


@reminders_bp.post("")
@jwt_required()
def create_reminder() -> tuple[Response, int]:
    user = get_current_user()
    if user is None:
        return error_response("USER_NOT_FOUND", "User account not found.", 401)

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return error_response("INVALID_JSON", "Request body must be valid JSON.", 400)

    try:
        data = reminder_schema.load(payload)
    except ValidationError as err:
        return error_response("VALIDATION_ERROR", "Please fix the highlighted fields.", 400, fields=err.messages)

    tz_name = _user_tz(user.id)
    try:
        remind_at_utc = local_iso_to_utc_naive(data["remind_at"], tz_name)
    except ValueError:
        return error_response("VALIDATION_ERROR", "Invalid reminder date/time format.", 400, fields={"remind_at": ["Use ISO datetime format."]})

    if remind_at_utc < utc_now():
        return error_response("PAST_REMINDER_TIME", "Reminder time cannot be in the past.", 400, fields={"remind_at": ["Choose a future date and time."]})

    reminder = Reminder(
        user_id=user.id,
        title=data["title"],
        remind_at=remind_at_utc,
        repeat_rule=data["repeat_rule"],
        enabled=bool(data["enabled"]),
    )
    db.session.add(reminder)
    db.session.commit()
    return jsonify({"reminder": _serialize_reminder(reminder, tz_name)}), 201


@reminders_bp.put("/<int:reminder_id>")
@jwt_required()
def update_reminder(reminder_id: int) -> tuple[Response, int]:
    user = get_current_user()
    if user is None:
        return error_response("USER_NOT_FOUND", "User account not found.", 401)

    reminder = get_owned_or_none(Reminder, reminder_id, user.id)
    if reminder is None:
        return error_response("NOT_FOUND", "Reminder not found.", 404)

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return error_response("INVALID_JSON", "Request body must be valid JSON.", 400)

    try:
        data = reminder_schema.load(payload)
    except ValidationError as err:
        return error_response("VALIDATION_ERROR", "Please fix the highlighted fields.", 400, fields=err.messages)

    tz_name = _user_tz(user.id)
    try:
        remind_at_utc = local_iso_to_utc_naive(data["remind_at"], tz_name)
    except ValueError:
        return error_response("VALIDATION_ERROR", "Invalid reminder date/time format.", 400)

    reminder.title = data["title"]
    reminder.remind_at = remind_at_utc
    reminder.repeat_rule = data["repeat_rule"]
    reminder.enabled = bool(data["enabled"])
    db.session.commit()
    return jsonify({"reminder": _serialize_reminder(reminder, tz_name)}), 200


@reminders_bp.delete("/<int:reminder_id>")
@jwt_required()
def delete_reminder(reminder_id: int) -> tuple[Response, int]:
    user = get_current_user()
    if user is None:
        return error_response("USER_NOT_FOUND", "User account not found.", 401)

    reminder = get_owned_or_none(Reminder, reminder_id, user.id)
    if reminder is None:
        return error_response("NOT_FOUND", "Reminder not found.", 404)

    db.session.delete(reminder)
    db.session.commit()
    return jsonify({"message": "Reminder deleted."}), 200


@reminders_bp.post("/<int:reminder_id>/dismiss")
@jwt_required()
def dismiss_reminder(reminder_id: int) -> tuple[Response, int]:
    user = get_current_user()
    if user is None:
        return error_response("USER_NOT_FOUND", "User account not found.", 401)

    reminder = get_owned_or_none(Reminder, reminder_id, user.id)
    if reminder is None:
        return error_response("NOT_FOUND", "Reminder not found.", 404)

    now = utc_now()
    reminder.last_dismissed_at = now
    if reminder.repeat_rule == "none":
        reminder.enabled = False
    else:
        reminder.remind_at = advance_reminder_time(reminder.remind_at, reminder.repeat_rule)

    db.session.commit()
    return jsonify({"reminder": _serialize_reminder(reminder, _user_tz(user.id))}), 200


@notifications_bp.get("")
@jwt_required()
def get_notifications() -> tuple[Response, int]:
    user = get_current_user()
    if user is None:
        return error_response("USER_NOT_FOUND", "User account not found.", 401)

    items = compute_due_notifications(user.id)
    return jsonify({"items": items, "count": len(items)}), 200
