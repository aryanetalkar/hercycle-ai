"""Health journal CRUD routes (never logs journal text)."""

from flask import Blueprint, Response, jsonify, request
from flask_jwt_extended import get_current_user, jwt_required
from marshmallow import ValidationError

from app.extensions import db
from app.models.journal import HealthJournal
from app.schemas.tracking import JournalSchema
from app.services.ownership import get_owned_or_none
from app.services.tracking_service import get_today_for_user, paginate_date_scoped
from app.utils.errors import error_response

journal_bp = Blueprint("journal", __name__)
journal_schema = JournalSchema()


def _serialize_entry(entry: HealthJournal) -> dict:
    return {
        "id": entry.id,
        "entry_date": entry.entry_date.isoformat(),
        "title": entry.title,
        "content": entry.content,
        "include_in_ai": entry.include_in_ai,
        "updated_at": entry.updated_at.isoformat() + "Z" if entry.updated_at else None,
    }


@journal_bp.get("")
@jwt_required()
def list_entries() -> tuple[Response, int]:
    user = get_current_user()
    if user is None:
        return error_response("USER_NOT_FOUND", "User account not found.", 401)
    try:
        pagination = paginate_date_scoped(HealthJournal, HealthJournal.entry_date, user.id)
    except ValueError:
        return error_response("VALIDATION_ERROR", "Invalid date filter. Use YYYY-MM-DD.", 400)

    return (
        jsonify(
            {
                "items": [_serialize_entry(item) for item in pagination.items],
                "page": pagination.page,
                "per_page": pagination.per_page,
                "total": pagination.total,
            }
        ),
        200,
    )


@journal_bp.post("")
@jwt_required()
def create_entry() -> tuple[Response, int]:
    user = get_current_user()
    if user is None:
        return error_response("USER_NOT_FOUND", "User account not found.", 401)

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return error_response("INVALID_JSON", "Request body must be valid JSON.", 400)

    try:
        data = journal_schema.load(payload)
    except ValidationError as err:
        return error_response("VALIDATION_ERROR", "Please fix the highlighted fields.", 400, fields=err.messages)

    if data["entry_date"] > get_today_for_user(user.id):
        return error_response("FUTURE_DATE", "Journal entry date cannot be in the future.", 400)

    entry = HealthJournal(
        user_id=user.id,
        entry_date=data["entry_date"],
        title=data["title"],
        content=data["content"],
        include_in_ai=bool(data.get("include_in_ai", False)),
    )
    db.session.add(entry)
    db.session.commit()
    return jsonify({"entry": _serialize_entry(entry)}), 201


@journal_bp.get("/<int:entry_id>")
@jwt_required()
def get_entry(entry_id: int) -> tuple[Response, int]:
    user = get_current_user()
    if user is None:
        return error_response("USER_NOT_FOUND", "User account not found.", 401)

    entry = get_owned_or_none(HealthJournal, entry_id, user.id)
    if entry is None:
        return error_response("NOT_FOUND", "Journal entry not found.", 404)

    return jsonify({"entry": _serialize_entry(entry)}), 200


@journal_bp.put("/<int:entry_id>")
@jwt_required()
def update_entry(entry_id: int) -> tuple[Response, int]:
    user = get_current_user()
    if user is None:
        return error_response("USER_NOT_FOUND", "User account not found.", 401)

    entry = get_owned_or_none(HealthJournal, entry_id, user.id)
    if entry is None:
        return error_response("NOT_FOUND", "Journal entry not found.", 404)

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return error_response("INVALID_JSON", "Request body must be valid JSON.", 400)

    try:
        data = journal_schema.load(payload)
    except ValidationError as err:
        return error_response("VALIDATION_ERROR", "Please fix the highlighted fields.", 400, fields=err.messages)

    if data["entry_date"] > get_today_for_user(user.id):
        return error_response("FUTURE_DATE", "Journal entry date cannot be in the future.", 400)

    entry.entry_date = data["entry_date"]
    entry.title = data["title"]
    entry.content = data["content"]
    entry.include_in_ai = bool(data.get("include_in_ai", False))
    db.session.commit()
    return jsonify({"entry": _serialize_entry(entry)}), 200


@journal_bp.delete("/<int:entry_id>")
@jwt_required()
def delete_entry(entry_id: int) -> tuple[Response, int]:
    user = get_current_user()
    if user is None:
        return error_response("USER_NOT_FOUND", "User account not found.", 401)

    entry = get_owned_or_none(HealthJournal, entry_id, user.id)
    if entry is None:
        return error_response("NOT_FOUND", "Journal entry not found.", 404)

    db.session.delete(entry)
    db.session.commit()
    return jsonify({"message": "Journal entry deleted."}), 200
