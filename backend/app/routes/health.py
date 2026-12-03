"""Health check endpoint verifying API and MySQL connectivity."""

import logging
from flask import Blueprint, Response, jsonify
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db
from app.utils.errors import error_response

logger = logging.getLogger(__name__)
health_bp = Blueprint("health", __name__)


@health_bp.get("/health")
def health_check() -> tuple[Response, int]:
    """Return app and database status; 503 if MySQL is unreachable."""
    try:
        db.session.execute(text("SELECT 1"))
    except SQLAlchemyError as err:
        # Log only the exception type so connection strings/credentials are never logged.
        logger.warning("Database health check failed (%s)", type(err).__name__)
        return error_response(
            "DATABASE_UNAVAILABLE",
            "Database is currently unavailable.",
            503,
        )

    return jsonify({"status": "ok", "app": "ok", "database": "ok"}), 200
