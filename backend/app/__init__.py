"""Flask application factory for HerCycle AI."""

import logging
import os
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask

from app.cli import register_cli_commands
from app.config import load_config
from app.extensions import cors, db, jwt, limiter, migrate
from app.routes.admin import admin_bp
from app.routes.auth import auth_bp
from app.routes.calendar import calendar_bp
from app.routes.chat import chat_bp
from app.routes.dashboard import dashboard_bp
from app.routes.education import education_bp
from app.routes.health import health_bp
from app.routes.insights import insights_bp
from app.routes.journal import journal_bp
from app.routes.moods import moods_bp
from app.routes.periods import periods_bp
from app.routes.preferences import preferences_bp
from app.routes.reminders import notifications_bp, reminders_bp
from app.routes.symptoms import symptoms_bp
from app.routes.users import users_bp
from app.services.education_service import load_articles
from app.utils.errors import register_error_handlers
from app.utils.jwt_callbacks import register_jwt_callbacks


def _configure_logging(app: Flask) -> None:
    """Configure minimal, safe logging that avoids leaking sensitive data."""
    level = logging.WARNING if app.config.get("TESTING") else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )


def create_app(
    config_name: str | None = None,
    config_overrides: dict | None = None,
    load_env: bool = True,
) -> Flask:
    """Create and configure the Flask application instance."""
    if load_env and not os.getenv("PYTEST_CURRENT_TEST"):
        backend_dir = Path(__file__).resolve().parent.parent
        env_path = backend_dir / ".env"
        if env_path.exists():
            load_dotenv(env_path)

    env_name = config_name or os.getenv("FLASK_ENV", "development")
    config_obj = load_config(env_name, overrides=config_overrides)

    app = Flask(__name__)
    app.config.from_object(config_obj)
    if config_overrides:
        app.config.update(config_overrides)

    _configure_logging(app)

    # Import models so Flask-Migrate / SQLAlchemy registers all tables.
    from app import models as _models  # noqa: F401

    db.init_app(app)
    migrate.init_app(app, db)
    cors.init_app(
        app,
        resources={r"/api/*": {"origins": app.config.get("CORS_ORIGINS", [])}},
    )
    jwt.init_app(app)
    register_jwt_callbacks(jwt)
    limiter.init_app(app)

    content_dir = Path(__file__).resolve().parent / "content"
    app.config["EDUCATION_ARTICLES"] = load_articles(content_dir)

    register_cli_commands(app)
    register_error_handlers(app)

    @app.after_request
    def add_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        response.headers.setdefault("Cache-Control", "no-store")
        return response
    app.register_blueprint(health_bp, url_prefix="/api/v1")
    app.register_blueprint(auth_bp, url_prefix="/api/v1/auth")
    app.register_blueprint(users_bp, url_prefix="/api/v1/users")
    app.register_blueprint(preferences_bp, url_prefix="/api/v1/preferences")
    app.register_blueprint(dashboard_bp, url_prefix="/api/v1/dashboard")
    app.register_blueprint(periods_bp, url_prefix="/api/v1/periods")
    app.register_blueprint(calendar_bp, url_prefix="/api/v1/calendar")
    app.register_blueprint(symptoms_bp, url_prefix="/api/v1/symptoms")
    app.register_blueprint(moods_bp, url_prefix="/api/v1/moods")
    app.register_blueprint(journal_bp, url_prefix="/api/v1/journal")
    app.register_blueprint(education_bp, url_prefix="/api/v1/education")
    app.register_blueprint(admin_bp, url_prefix="/api/v1/admin")
    app.register_blueprint(chat_bp, url_prefix="/api/v1/chat")
    app.register_blueprint(insights_bp, url_prefix="/api/v1/insights")
    app.register_blueprint(reminders_bp, url_prefix="/api/v1/reminders")
    app.register_blueprint(notifications_bp, url_prefix="/api/v1/notifications")

    return app
