"""Rule-based personal insights route."""

from flask import Blueprint, Response, jsonify
from flask_jwt_extended import get_current_user, jwt_required

from app.services.insight_service import build_user_insights
from app.utils.errors import error_response

insights_bp = Blueprint("insights", __name__)


@insights_bp.get("")
@jwt_required()
def get_insights() -> tuple[Response, int]:
    user = get_current_user()
    if user is None:
        return error_response("USER_NOT_FOUND", "User account not found.", 401)
    return jsonify(build_user_insights(user.id)), 200
