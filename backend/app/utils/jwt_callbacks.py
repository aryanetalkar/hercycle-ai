"""Flask-JWT-Extended callbacks for blocklist checking and standardized 401 errors."""

from flask_jwt_extended import JWTManager

from app.models.token import TokenBlocklist
from app.models.user import User
from app.utils.errors import error_response


def register_jwt_callbacks(jwt: JWTManager) -> None:
    """Configure token revocation checks and uniform JSON error responses."""

    @jwt.token_in_blocklist_loader
    def check_if_token_revoked(jwt_header: dict, jwt_payload: dict) -> bool:
        jti = jwt_payload.get("jti")
        if not jti:
            return True
        return TokenBlocklist.query.filter_by(jti=jti).first() is not None

    @jwt.user_lookup_loader
    def load_user_from_jwt(_jwt_header: dict, jwt_data: dict) -> User | None:
        identity = jwt_data.get("sub")
        if identity is None:
            return None
        try:
            user_id = int(identity)
        except (TypeError, ValueError):
            return None
        from app.extensions import db

        return db.session.get(User, user_id)

    @jwt.revoked_token_loader
    def revoked_token_callback(_jwt_header: dict, _jwt_payload: dict):
        return error_response("TOKEN_REVOKED", "Your session has been logged out.", 401)

    @jwt.expired_token_loader
    def expired_token_callback(_jwt_header: dict, _jwt_payload: dict):
        return error_response("TOKEN_EXPIRED", "Your session has expired. Please sign in again.", 401)

    @jwt.invalid_token_loader
    def invalid_token_callback(_reason: str):
        return error_response("INVALID_TOKEN", "Invalid authentication token.", 401)

    @jwt.unauthorized_loader
    def missing_token_callback(_reason: str):
        return error_response("AUTH_REQUIRED", "Authentication required.", 401)
