"""User profile, password, and account deletion routes."""

from flask import Blueprint, Response, jsonify, request
from flask_jwt_extended import get_current_user, get_jwt, jwt_required
from marshmallow import ValidationError
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db
from app.schemas.user import (
    ChangePasswordSchema,
    DeleteAccountSchema,
    UpdateProfileSchema,
)
from app.services.auth_service import logout_token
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
