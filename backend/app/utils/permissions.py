"""Role-based access control decorators."""

from functools import wraps

from flask_jwt_extended import get_current_user, jwt_required

from app.utils.errors import error_response


def admin_required(fn):
    """Verify JWT and confirm user.role == 'admin' in the database."""

    @wraps(fn)
    @jwt_required()
    def wrapper(*args, **kwargs):
        user = get_current_user()
        if user is None:
            return error_response("USER_NOT_FOUND", "User account not found.", 401)
        if user.role != "admin":
            return error_response("FORBIDDEN", "Admin access required.", 403)
        return fn(*args, **kwargs)

    return wrapper
