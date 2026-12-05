"""User preferences and AI consent routes."""

from flask import Blueprint, Response, jsonify, request
from flask_jwt_extended import get_current_user, jwt_required
from marshmallow import ValidationError

from app.extensions import db
from app.models.preference import UserPreference
from app.models.user import utc_now
from app.schemas.preference import UpdatePreferencesSchema
from app.utils.errors import error_response

preferences_bp = Blueprint("preferences", __name__)
preferences_schema = UpdatePreferencesSchema()


def _serialize_preferences(pref: UserPreference) -> dict:
    return {
        "language": pref.language,
        "timezone": pref.timezone,
        "period_reminders": pref.period_reminders,
        "reminder_days_before": pref.reminder_days_before,
        "ai_consent": pref.ai_consent,
        "journal_ai_consent": pref.journal_ai_consent,
        "consent_updated_at": (
            pref.consent_updated_at.isoformat() + "Z"
            if pref.consent_updated_at
            else None
        ),
    }


@preferences_bp.get("")
@jwt_required()
def get_preferences() -> tuple[Response, int]:
    """Return the authenticated user's preferences."""
    user = get_current_user()
    if user is None:
        return error_response("USER_NOT_FOUND", "User account not found.", 401)

    pref = UserPreference.query.filter_by(user_id=user.id).first()
    if pref is None:
        pref = UserPreference(user_id=user.id)
        db.session.add(pref)
        db.session.commit()

    return jsonify({"preferences": _serialize_preferences(pref)}), 200


@preferences_bp.put("")
@jwt_required()
def update_preferences() -> tuple[Response, int]:
    """Update preferences and record consent_updated_at when consent changes."""
    user = get_current_user()
    if user is None:
        return error_response("USER_NOT_FOUND", "User account not found.", 401)

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return error_response("INVALID_JSON", "Request body must be valid JSON.", 400)

    try:
        data = preferences_schema.load(payload)
    except ValidationError as err:
        return error_response(
            "VALIDATION_ERROR",
            "Please fix the highlighted fields.",
            400,
            fields=err.messages,
        )

    pref = UserPreference.query.filter_by(user_id=user.id).first()
    if pref is None:
        pref = UserPreference(user_id=user.id)
        db.session.add(pref)

    consent_changed = False
    for key in ("ai_consent", "journal_ai_consent"):
        if key in data and getattr(pref, key) != data[key]:
            consent_changed = True

    for field, value in data.items():
        setattr(pref, field, value)

    if consent_changed:
        pref.consent_updated_at = utc_now()

    db.session.commit()
    return jsonify({"preferences": _serialize_preferences(pref)}), 200
