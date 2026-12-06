"""Application configuration loaded from environment variables."""

from datetime import timedelta
import os


def require_env(name: str) -> str:
    """Return a required environment variable or fail fast with a clear message."""
    value = os.getenv(name, "").strip()
    if not value:
        raise RuntimeError(
            f"Missing required environment variable: {name}. "
            "Set it in backend/.env or your shell environment before starting the server."
        )
    return value


class BaseConfig:
    """Shared SQLAlchemy, Flask, and JWT settings."""

    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}
    MAX_CONTENT_LENGTH = 21 * 1024 * 1024  # Allow up to 20 MB PDF uploads + metadata
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(minutes=60)
    RATELIMIT_STORAGE_URI = "memory://"
    RATELIMIT_HEADERS_ENABLED = True


class DevelopmentConfig(BaseConfig):
    """Local development configuration."""

    ENV_NAME = "development"
    DEBUG = True

    def __init__(self) -> None:
        self.SECRET_KEY = require_env("SECRET_KEY")
        self.JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "").strip() or self.SECRET_KEY
        self.SQLALCHEMY_DATABASE_URI = require_env("DATABASE_URL")
        origins = os.getenv("CORS_ORIGINS", "http://localhost:5173")
        self.CORS_ORIGINS = [o.strip() for o in origins.split(",") if o.strip()]


class TestingConfig(BaseConfig):
    """Automated testing configuration."""

    ENV_NAME = "testing"
    TESTING = True
    DEBUG = False

    def __init__(self, overrides: dict | None = None) -> None:
        overrides = overrides or {}
        self.SECRET_KEY = overrides.get("SECRET_KEY") or os.getenv(
            "SECRET_KEY", "testing-only-secret-key-min-32-bytes"
        )
        self.JWT_SECRET_KEY = (
            overrides.get("JWT_SECRET_KEY")
            or os.getenv("JWT_SECRET_KEY", "").strip()
            or self.SECRET_KEY
        )
        db_uri = overrides.get("SQLALCHEMY_DATABASE_URI") or os.getenv(
            "TEST_DATABASE_URL", ""
        ).strip()
        if not db_uri:
            raise RuntimeError(
                "Missing required environment variable: TEST_DATABASE_URL. "
                "Set it in backend/.env or your test environment."
            )
        self.SQLALCHEMY_DATABASE_URI = db_uri
        self.CORS_ORIGINS = ["http://localhost:5173"]


class ProductionConfig(BaseConfig):
    """Production configuration."""

    ENV_NAME = "production"
    DEBUG = False

    def __init__(self) -> None:
        self.SECRET_KEY = require_env("SECRET_KEY")
        self.JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "").strip() or self.SECRET_KEY
        self.SQLALCHEMY_DATABASE_URI = require_env("DATABASE_URL")
        origins = require_env("CORS_ORIGINS")
        self.CORS_ORIGINS = [o.strip() for o in origins.split(",") if o.strip()]


CONFIG_MAP = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}


def load_config(config_name: str, overrides: dict | None = None) -> BaseConfig:
    """Instantiate and validate configuration for the given environment name."""
    key = config_name.lower().strip()
    config_cls = CONFIG_MAP.get(key)
    if config_cls is None:
        valid = ", ".join(CONFIG_MAP.keys())
        raise RuntimeError(f"Invalid FLASK_ENV '{config_name}'. Expected one of: {valid}.")
    if key == "testing":
        return config_cls(overrides=overrides)
    return config_cls()
