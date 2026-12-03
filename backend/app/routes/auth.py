"""Authentication HTTP routes."""

from flask import Blueprint, Response, jsonify, request
from flask_jwt_extended import get_current_user, get_jwt, jwt_required
from marshmallow import ValidationError

from app.extensions import limiter
from app.schemas.auth import LoginSchema, RegisterSchema
from app.services.auth_service import (
    DuplicateEmailError,
    InvalidCredentialsError,
    login_user,
    logout_token,
    register_user,
)
from app.utils.errors import error_response

auth_bp = Blueprint("auth", __name__, url_prefix="/auth")
register_schema = RegisterSchema()
login_schema = LoginSchema()


def _format_marshmallow_errors(messages: dict) -> dict[str, list[str]]:
    """Flatten marshmallow error messages into {field: [messages]}."""
    formatted: dict[str, list[str]] = {}
    for field, err in messages.items():
        if isinstance(err, list):
            formatted[str(field)] = [str(item) for item in err]
        else:
            formatted[str(field)] = [str(err)]
    return formatted


@auth_bp.post("/register")
@limiter.limit("10 per minute")
def register() -> tuple[Response, int]:
    """Register a new 18+ user account and return a JWT."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return error_response("INVALID_JSON", "Request body must be valid JSON.", 400)

    try:
        data = register_schema.load(payload)
    except ValidationError as err:
        return error_response(
            "VALIDATION_ERROR",
            "Please fix the highlighted fields.",
            400,
            fields=_format_marshmallow_errors(err.messages),
        )

    try:
        user, token = register_user(
            name=data["name"],
            email=data["email"],
            password=data["password"],
        )
    except DuplicateEmailError:
        return error_response(
            "EMAIL_EXISTS",
            "An account with this email already exists.",
            409,
            fields={"email": ["An account with this email already exists."]},
        )

    return jsonify({"access_token": token, "user": user.to_public_dict()}), 201


@auth_bp.post("/login")
@limiter.limit("10 per minute")
def login() -> tuple[Response, int]:
    """Authenticate an existing user and return a JWT."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return error_response("INVALID_JSON", "Request body must be valid JSON.", 400)

    try:
        data = login_schema.load(payload)
    except ValidationError as err:
        return error_response(
            "VALIDATION_ERROR",
            "Please fix the highlighted fields.",
            400,
            fields=_format_marshmallow_errors(err.messages),
        )

    try:
        user, token = login_user(email=data["email"], password=data["password"])
    except InvalidCredentialsError:
        return error_response(
            "INVALID_CREDENTIALS",
            "Invalid email or password.",
            401,
        )

    return jsonify({"access_token": token, "user": user.to_public_dict()}), 200


@auth_bp.post("/logout")
@jwt_required()
def logout() -> tuple[Response, int]:
    """Revoke the current JWT access token."""
    jwt_data = get_jwt()
    logout_token(jti=jwt_data["jti"], exp_timestamp=jwt_data["exp"])
    return jsonify({"message": "Successfully logged out."}), 200


@auth_bp.get("/me")
@jwt_required()
def me() -> tuple[Response, int]:
    """Return the currently authenticated user's public profile."""
    user = get_current_user()
    if user is None:
        return error_response("USER_NOT_FOUND", "User account not found.", 401)
    return jsonify({"user": user.to_public_dict()}), 200
