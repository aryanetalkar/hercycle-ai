"""Mood logging CRUD routes."""

from flask import Blueprint, Response, jsonify, request
from flask_jwt_extended import get_current_user, jwt_required
from marshmallow import ValidationError
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models.mood import Mood
from app.schemas.tracking import MoodSchema
from app.services.ownership import get_owned_or_none
from app.services.tracking_service import get_today_for_user, paginate_date_scoped
from app.utils.errors import error_response

moods_bp = Blueprint("moods", __name__)
mood_schema = MoodSchema()


def _serialize_mood(m: Mood) -> dict:
    return {
        "id": m.id,
        "log_date": m.log_date.isoformat(),
        "mood": m.mood,
        "note": m.note,
    }


@moods_bp.get("")
@jwt_required()
def list_moods() -> tuple[Response, int]:
    user = get_current_user()
    if user is None:
        return error_response("USER_NOT_FOUND", "User account not found.", 401)
    try:
        pagination = paginate_date_scoped(Mood, Mood.log_date, user.id)
    except ValueError:
        return error_response("VALIDATION_ERROR", "Invalid date filter. Use YYYY-MM-DD.", 400)

    return (
        jsonify(
            {
                "items": [_serialize_mood(item) for item in pagination.items],
                "page": pagination.page,
                "per_page": pagination.per_page,
                "total": pagination.total,
            }
        ),
        200,
    )


@moods_bp.post("")
@jwt_required()
def create_mood() -> tuple[Response, int]:
    user = get_current_user()
    if user is None:
        return error_response("USER_NOT_FOUND", "User account not found.", 401)

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return error_response("INVALID_JSON", "Request body must be valid JSON.", 400)

    try:
        data = mood_schema.load(payload)
    except ValidationError as err:
        return error_response("VALIDATION_ERROR", "Please fix the highlighted fields.", 400, fields=err.messages)

    if data["log_date"] > get_today_for_user(user.id):
        return error_response("FUTURE_DATE", "Mood date cannot be in the future.", 400)

    mood_entry = Mood(
        user_id=user.id,
        log_date=data["log_date"],
        mood=data["mood"],
        note=data.get("note"),
    )
    db.session.add(mood_entry)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return error_response("DUPLICATE_MOOD", "This mood is already logged for that date.", 409)

    return jsonify({"mood": _serialize_mood(mood_entry)}), 201


@moods_bp.put("/<int:mood_id>")
@jwt_required()
def update_mood(mood_id: int) -> tuple[Response, int]:
    user = get_current_user()
    if user is None:
        return error_response("USER_NOT_FOUND", "User account not found.", 401)

    mood_entry = get_owned_or_none(Mood, mood_id, user.id)
    if mood_entry is None:
        return error_response("NOT_FOUND", "Mood record not found.", 404)

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return error_response("INVALID_JSON", "Request body must be valid JSON.", 400)

    try:
        data = mood_schema.load(payload)
    except ValidationError as err:
        return error_response("VALIDATION_ERROR", "Please fix the highlighted fields.", 400, fields=err.messages)

    if data["log_date"] > get_today_for_user(user.id):
        return error_response("FUTURE_DATE", "Mood date cannot be in the future.", 400)

    mood_entry.log_date = data["log_date"]
    mood_entry.mood = data["mood"]
    mood_entry.note = data.get("note")
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return error_response("DUPLICATE_MOOD", "This mood is already logged for that date.", 409)

    return jsonify({"mood": _serialize_mood(mood_entry)}), 200


@moods_bp.delete("/<int:mood_id>")
@jwt_required()
def delete_mood(mood_id: int) -> tuple[Response, int]:
    user = get_current_user()
    if user is None:
        return error_response("USER_NOT_FOUND", "User account not found.", 401)

    mood_entry = get_owned_or_none(Mood, mood_id, user.id)
    if mood_entry is None:
        return error_response("NOT_FOUND", "Mood record not found.", 404)

    db.session.delete(mood_entry)
    db.session.commit()
    return jsonify({"message": "Mood deleted."}), 200
