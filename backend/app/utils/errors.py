"""Standardized JSON error responses and global error handlers."""

import logging

from flask import Flask, Response, current_app, jsonify
from flask_limiter.errors import RateLimitExceeded
from werkzeug.exceptions import HTTPException

logger = logging.getLogger(__name__)


def error_response(
    code: str, message: str, status_code: int, fields: dict | None = None
) -> tuple[Response, int]:
    """Return a JSON error matching the blueprint's standard error envelope."""
    payload = {
        "error": {
            "code": code,
            "message": message,
            "fields": fields or {},
        }
    }
    return jsonify(payload), status_code


def register_error_handlers(app: Flask) -> None:
    """Attach safe JSON error handlers that never expose traces to users."""

    @app.errorhandler(RateLimitExceeded)
    def handle_rate_limit(err: RateLimitExceeded) -> tuple[Response, int]:
        return error_response(
            "RATE_LIMITED",
            "Too many requests. Please wait a moment and try again.",
            429,
        )

    @app.errorhandler(HTTPException)
    def handle_http_exception(err: HTTPException) -> tuple[Response, int]:
        code = err.name.upper().replace(" ", "_") if err.name else "HTTP_ERROR"
        return error_response(
            code,
            err.description or "Request error.",
            err.code or 400,
        )

    @app.errorhandler(Exception)
    def handle_unexpected_exception(err: Exception) -> tuple[Response, int]:
        # Detailed traceback is enabled only during local testing/debugging.
        if current_app.testing or current_app.debug:
            logger.exception(
                "Unhandled server error (%s)",
                type(err).__name__,
            )
        else:
            # Avoid exposing exception details that may contain sensitive data.
            logger.error(
                "Unhandled server error (%s)",
                type(err).__name__,
            )

        return error_response(
            "INTERNAL_ERROR",
            "An unexpected error occurred. Please try again later.",
            500,
        )