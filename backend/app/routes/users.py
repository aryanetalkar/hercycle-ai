"""User profile, password, and account deletion routes."""

from flask import Blueprint, Response, jsonify, request
from flask_jwt_extended import get_current_user, get_jwt, jwt_required
from marshmallow import ValidationError
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db
from app.models.chat import ChatMessage, ChatSession
from app.models.journal import HealthJournal
from app.models.mood import Mood
from app.models.period import Period
from app.models.preference import UserPreference
from app.models.reminder import Reminder
from app.models.symptom import Symptom
from app.schemas.user import (
    ChangePasswordSchema,
    DeleteAccountSchema,
    UpdateProfileSchema,
)
from app.services.auth_service import logout_token
from app.services.ownership import scoped_select
from app.utils.errors import error_response

users_bp = Blueprint("users", __name__)
profile_schema = UpdateProfileSchema()
password_schema = ChangePasswordSchema()
delete_schema = DeleteAccountSchema()


@users_bp.put("/me")
@jwt_required()
def update_profile() -> tuple[Response, int]:
    """Update the authenticated user's name."""
    user = get_current_user()
    if user is None:
        return error_response("USER_NOT_FOUND", "User account not found.", 401)

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return error_response("INVALID_JSON", "Request body must be valid JSON.", 400)

    try:
        data = profile_schema.load(payload)
    except ValidationError as err:
        return error_response(
            "VALIDATION_ERROR",
            "Please fix the highlighted fields.",
            400,
            fields=err.messages,
        )

    user.name = data["name"]
    db.session.commit()
    return jsonify({"user": user.to_public_dict()}), 200


@users_bp.put("/me/password")
@jwt_required()
def change_password() -> tuple[Response, int]:
    """Change the authenticated user's password after verifying current password."""
    user = get_current_user()
    if user is None:
        return error_response("USER_NOT_FOUND", "User account not found.", 401)

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return error_response("INVALID_JSON", "Request body must be valid JSON.", 400)

    try:
        data = password_schema.load(payload)
    except ValidationError as err:
        return error_response(
            "VALIDATION_ERROR",
            "Please fix the highlighted fields.",
            400,
            fields=err.messages,
        )

    if not check_password_hash(user.password_hash, data["current_password"]):
        return error_response(
            "INVALID_PASSWORD",
            "Current password is incorrect.",
            400,
            fields={"current_password": ["Current password is incorrect."]},
        )

    user.password_hash = generate_password_hash(data["new_password"])
    db.session.commit()
    return jsonify({"message": "Password updated successfully."}), 200


@users_bp.delete("/me")
@jwt_required()
def delete_account() -> tuple[Response, int]:
    """Permanently delete the authenticated user and all owned records."""
    user = get_current_user()
    if user is None:
        return error_response("USER_NOT_FOUND", "User account not found.", 401)

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return error_response("INVALID_JSON", "Request body must be valid JSON.", 400)

    try:
        data = delete_schema.load(payload)
    except ValidationError as err:
        return error_response(
            "VALIDATION_ERROR",
            "Please enter your password to confirm account deletion.",
            400,
            fields=err.messages,
        )

    if not check_password_hash(user.password_hash, data["password"]):
        return error_response(
            "INVALID_PASSWORD",
            "Password is incorrect.",
            400,
            fields={"password": ["Password is incorrect."]},
        )

    jwt_data = get_jwt()
    db.session.delete(user)
    db.session.commit()
    logout_token(jti=jwt_data["jti"], exp_timestamp=jwt_data["exp"])
    return jsonify({"message": "Account and all associated records deleted."}), 200


@users_bp.get("/me/export")
@jwt_required()
def export_my_data() -> tuple[Response, int]:
    """Export all data owned by the authenticated user as JSON (no password_hash)."""
    user = get_current_user()
    if user is None:
        return error_response("USER_NOT_FOUND", "User account not found.", 401)

    pref = UserPreference.query.filter_by(user_id=user.id).first()
    periods = db.session.execute(scoped_select(Period, user.id).order_by(Period.start_date.asc())).scalars().all()
    symptoms = db.session.execute(scoped_select(Symptom, user.id).order_by(Symptom.log_date.asc())).scalars().all()
    moods = db.session.execute(scoped_select(Mood, user.id).order_by(Mood.log_date.asc())).scalars().all()
    journal = db.session.execute(scoped_select(HealthJournal, user.id).order_by(HealthJournal.entry_date.asc())).scalars().all()
    reminders = db.session.execute(scoped_select(Reminder, user.id).order_by(Reminder.remind_at.asc())).scalars().all()
    sessions = db.session.execute(scoped_select(ChatSession, user.id).order_by(ChatSession.created_at.asc())).scalars().all()
    messages = db.session.execute(scoped_select(ChatMessage, user.id).order_by(ChatMessage.created_at.asc())).scalars().all()

    export_payload = {
        "user": user.to_public_dict(),
        "preferences": {
            "language": pref.language,
            "timezone": pref.timezone,
            "period_reminders": pref.period_reminders,
            "reminder_days_before": pref.reminder_days_before,
            "ai_consent": pref.ai_consent,
            "journal_ai_consent": pref.journal_ai_consent,
        } if pref else None,
        "periods": [
            {
                "id": p.id,
                "start_date": p.start_date.isoformat(),
                "end_date": p.end_date.isoformat() if p.end_date else None,
                "flow": p.flow,
                "notes": p.notes,
            }
            for p in periods
        ],
        "symptoms": [
            {
                "id": s.id,
                "log_date": s.log_date.isoformat(),
                "symptom_type": s.symptom_type,
                "custom_name": s.custom_name,
                "intensity": s.intensity,
            }
            for s in symptoms
        ],
        "moods": [
            {
                "id": m.id,
                "log_date": m.log_date.isoformat(),
                "mood": m.mood,
                "note": m.note,
            }
            for m in moods
        ],
        "health_journal": [
            {
                "id": j.id,
                "entry_date": j.entry_date.isoformat(),
                "title": j.title,
                "content": j.content,
                "include_in_ai": j.include_in_ai,
            }
            for j in journal
        ],
        "reminders": [
            {
                "id": r.id,
                "title": r.title,
                "remind_at_utc": r.remind_at.isoformat() + "Z",
                "repeat_rule": r.repeat_rule,
                "enabled": r.enabled,
            }
            for r in reminders
        ],
        "chat_sessions": [
            {"id": s.id, "title": s.title}
            for s in sessions
        ],
        "chat_messages": [
            {
                "id": m.id,
                "session_id": m.session_id,
                "role": m.role,
                "content": m.content,
                "sources": m.sources or [],
                "used_personal_context": m.used_personal_context,
                "status": m.status,
            }
            for m in messages
        ],
    }
    return jsonify(export_payload), 200


@users_bp.delete("/me/records")
@jwt_required()
def delete_my_records() -> tuple[Response, int]:
    """Delete selected categories of records owned by the authenticated user."""
    user = get_current_user()
    if user is None:
        return error_response("USER_NOT_FOUND", "User account not found.", 401)

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return error_response("INVALID_JSON", "Request body must be valid JSON.", 400)

    categories = payload.get("categories")
    allowed = {"periods", "symptoms", "moods", "journal", "chats"}
    if not isinstance(categories, list) or not categories or not set(categories).issubset(allowed):
        return error_response(
            "VALIDATION_ERROR",
            "Select one or more valid categories: periods, symptoms, moods, journal, chats.",
            400,
            fields={"categories": ["Choose valid record categories."]},
        )

    deleted: dict[str, int] = {}
    if "periods" in categories:
        deleted["periods"] = Period.query.filter_by(user_id=user.id).delete()
    if "symptoms" in categories:
        deleted["symptoms"] = Symptom.query.filter_by(user_id=user.id).delete()
    if "moods" in categories:
        deleted["moods"] = Mood.query.filter_by(user_id=user.id).delete()
    if "journal" in categories:
        deleted["journal"] = HealthJournal.query.filter_by(user_id=user.id).delete()
    if "chats" in categories:
        msg_count = ChatMessage.query.filter_by(user_id=user.id).delete()
        sess_count = ChatSession.query.filter_by(user_id=user.id).delete()
        deleted["chats"] = sess_count + msg_count

    db.session.commit()
    return jsonify({"deleted": deleted}), 200
