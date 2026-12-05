"""Symptom logging CRUD routes."""

from flask import Blueprint, Response, jsonify, request
from flask_jwt_extended import get_current_user, jwt_required
from marshmallow import ValidationError
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models.symptom import Symptom
from app.schemas.tracking import SymptomSchema
from app.services.ownership import get_owned_or_none
from app.services.tracking_service import get_today_for_user, paginate_date_scoped
from app.utils.errors import error_response

symptoms_bp = Blueprint("symptoms", __name__)
symptom_schema = SymptomSchema()


def _serialize_symptom(s: Symptom) -> dict:
    return {
        "id": s.id,
        "log_date": s.log_date.isoformat(),
        "symptom_type": s.symptom_type,
        "custom_name": s.custom_name,
        "intensity": s.intensity,
    }


@symptoms_bp.get("")
@jwt_required()
def list_symptoms() -> tuple[Response, int]:
    user = get_current_user()
    if user is None:
        return error_response("USER_NOT_FOUND", "User account not found.", 401)
    try:
        pagination = paginate_date_scoped(Symptom, Symptom.log_date, user.id)
    except ValueError:
        return error_response("VALIDATION_ERROR", "Invalid date filter. Use YYYY-MM-DD.", 400)

    return (
        jsonify(
            {
                "items": [_serialize_symptom(item) for item in pagination.items],
                "page": pagination.page,
                "per_page": pagination.per_page,
                "total": pagination.total,
            }
        ),
        200,
    )


@symptoms_bp.post("")
@jwt_required()
def create_symptom() -> tuple[Response, int]:
    user = get_current_user()
    if user is None:
        return error_response("USER_NOT_FOUND", "User account not found.", 401)

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return error_response("INVALID_JSON", "Request body must be valid JSON.", 400)

    try:
        data = symptom_schema.load(payload)
    except ValidationError as err:
        return error_response("VALIDATION_ERROR", "Please fix the highlighted fields.", 400, fields=err.messages)

    if data["log_date"] > get_today_for_user(user.id):
        return error_response("FUTURE_DATE", "Symptom date cannot be in the future.", 400)

    custom_name = data["custom_name"] if data["symptom_type"] == "custom" else ""
    symptom = Symptom(
        user_id=user.id,
        log_date=data["log_date"],
        symptom_type=data["symptom_type"],
        custom_name=custom_name,
        intensity=data["intensity"],
    )
    db.session.add(symptom)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return error_response("DUPLICATE_SYMPTOM", "This symptom is already logged for that date.", 409)

    return jsonify({"symptom": _serialize_symptom(symptom)}), 201


@symptoms_bp.put("/<int:symptom_id>")
@jwt_required()
def update_symptom(symptom_id: int) -> tuple[Response, int]:
    user = get_current_user()
    if user is None:
        return error_response("USER_NOT_FOUND", "User account not found.", 401)

    symptom = get_owned_or_none(Symptom, symptom_id, user.id)
    if symptom is None:
        return error_response("NOT_FOUND", "Symptom record not found.", 404)

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return error_response("INVALID_JSON", "Request body must be valid JSON.", 400)

    try:
        data = symptom_schema.load(payload)
    except ValidationError as err:
        return error_response("VALIDATION_ERROR", "Please fix the highlighted fields.", 400, fields=err.messages)

    if data["log_date"] > get_today_for_user(user.id):
        return error_response("FUTURE_DATE", "Symptom date cannot be in the future.", 400)

    symptom.log_date = data["log_date"]
    symptom.symptom_type = data["symptom_type"]
    symptom.custom_name = data["custom_name"] if data["symptom_type"] == "custom" else ""
    symptom.intensity = data["intensity"]
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return error_response("DUPLICATE_SYMPTOM", "This symptom is already logged for that date.", 409)

    return jsonify({"symptom": _serialize_symptom(symptom)}), 200


@symptoms_bp.delete("/<int:symptom_id>")
@jwt_required()
def delete_symptom(symptom_id: int) -> tuple[Response, int]:
    user = get_current_user()
    if user is None:
        return error_response("USER_NOT_FOUND", "User account not found.", 401)

    symptom = get_owned_or_none(Symptom, symptom_id, user.id)
    if symptom is None:
        return error_response("NOT_FOUND", "Symptom record not found.", 404)

    db.session.delete(symptom)
    db.session.commit()
    return jsonify({"message": "Symptom deleted."}), 200
