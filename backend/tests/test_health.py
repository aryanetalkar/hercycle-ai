"""Tests for configuration validation and the /api/v1/health endpoint."""

import os
import pytest
from sqlalchemy.exc import OperationalError

from app import create_app
from app.extensions import db


def test_startup_fails_when_required_env_missing(monkeypatch):
    """App creation must fail clearly if SECRET_KEY or DATABASE_URL is missing."""
    monkeypatch.delenv("SECRET_KEY", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)

    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        create_app("development")


def test_health_returns_200_when_database_is_up(monkeypatch):
    """GET /api/v1/health returns 200 with app and database ok when DB responds."""
    live_test_db = os.getenv("TEST_DATABASE_URL", "").strip()
    overrides = (
        None
        if live_test_db
        else {"SQLALCHEMY_DATABASE_URI": "mysql+pymysql://user:pass@localhost:3306/hercycle_test"}
    )
    app = create_app("testing", config_overrides=overrides)

    if not live_test_db:
        monkeypatch.setattr(db.session, "execute", lambda *args, **kwargs: 1)

    client = app.test_client()
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.get_json() == {
        "status": "ok",
        "app": "ok",
        "database": "ok",
    }


def test_health_returns_503_when_database_is_down(monkeypatch):
    """GET /api/v1/health returns 503 with safe error envelope when DB is unreachable."""
    app = create_app(
        "testing",
        config_overrides={
            "SQLALCHEMY_DATABASE_URI": "mysql+pymysql://user:secretpass@localhost:3306/hercycle_test"
        },
    )

    def raise_db_error(*args, **kwargs):
        raise OperationalError("SELECT 1", {}, Exception("Connection refused"))

    monkeypatch.setattr(db.session, "execute", raise_db_error)

    client = app.test_client()
    response = client.get("/api/v1/health")

    assert response.status_code == 503
    data = response.get_json()
    assert data == {
        "error": {
            "code": "DATABASE_UNAVAILABLE",
            "message": "Database is currently unavailable.",
            "fields": {},
        }
    }
    raw_text = response.get_data(as_text=True)
    assert "secretpass" not in raw_text
    assert "Traceback" not in raw_text
