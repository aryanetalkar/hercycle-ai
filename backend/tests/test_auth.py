"""Tests for user registration, login, logout, JWT lifecycle, and rate limiting."""

from datetime import timedelta

import pytest
from flask_jwt_extended import create_access_token
from werkzeug.security import check_password_hash

from app import create_app
from app.extensions import db, limiter
from app.models import User, UserPreference


@pytest.fixture()
def app_client():
    """Create an isolated Flask app with an in-memory SQLite DB for auth unit tests."""
    app = create_app(
        "testing",
        config_overrides={"SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:"},
    )
    with app.app_context():
        db.create_all()
        limiter.reset()
        yield app, app.test_client()
        db.session.remove()
        db.drop_all()


def _register_payload(**overrides) -> dict:
    payload = {
        "name": "Asha Rao",
        "email": "Asha.Rao@Example.com",
        "password": "StrongPassword123!",
        "password_confirmation": "StrongPassword123!",
        "is_adult": True,
    }
    payload.update(overrides)
    return payload


def test_register_success_creates_preferences_and_hashes_password(app_client):
    app, client = app_client
    res = client.post("/api/v1/auth/register", json=_register_payload())

    assert res.status_code == 201
    data = res.get_json()
    assert "access_token" in data
    assert data["user"]["email"] == "asha.rao@example.com"
    assert data["user"]["role"] == "user"
    assert "password_hash" not in data["user"]

    with app.app_context():
        user = User.query.filter_by(email="asha.rao@example.com").first()
        assert user is not None
        assert user.password_hash != "StrongPassword123!"
        assert check_password_hash(user.password_hash, "StrongPassword123!")
        pref = UserPreference.query.filter_by(user_id=user.id).first()
        assert pref is not None
        assert pref.ai_consent is False
        assert pref.journal_ai_consent is False


def test_register_rejects_client_role_field(app_client):
    _, client = app_client
    res = client.post(
        "/api/v1/auth/register",
        json=_register_payload(role="admin"),
    )
    assert res.status_code == 400
    assert res.get_json()["error"]["code"] == "VALIDATION_ERROR"


def test_register_duplicate_email_returns_409(app_client):
    _, client = app_client
    first = client.post("/api/v1/auth/register", json=_register_payload())
    assert first.status_code == 201

    second = client.post(
        "/api/v1/auth/register",
        json=_register_payload(email="asha.rao@example.com"),
    )
    assert second.status_code == 409
    assert second.get_json()["error"]["code"] == "EMAIL_EXISTS"


def test_register_weak_password_rejected(app_client):
    _, client = app_client
    res = client.post(
        "/api/v1/auth/register",
        json=_register_payload(password="short", password_confirmation="short"),
    )
    assert res.status_code == 400
    err = res.get_json()["error"]
    assert err["code"] == "VALIDATION_ERROR"
    assert "password" in err["fields"]


def test_register_missing_age_confirmation_rejected(app_client):
    _, client = app_client
    res = client.post(
        "/api/v1/auth/register",
        json=_register_payload(is_adult=False),
    )
    assert res.status_code == 400
    err = res.get_json()["error"]
    assert err["code"] == "VALIDATION_ERROR"
    assert "is_adult" in err["fields"]


def test_login_success_and_wrong_password_generic_error(app_client):
    _, client = app_client
    client.post("/api/v1/auth/register", json=_register_payload())

    ok = client.post(
        "/api/v1/auth/login",
        json={"email": "  ASHA.RAO@example.com ", "password": "StrongPassword123!"},
    )
    assert ok.status_code == 200
    assert "access_token" in ok.get_json()
    assert "password_hash" not in ok.get_json()["user"]

    wrong_pw = client.post(
        "/api/v1/auth/login",
        json={"email": "asha.rao@example.com", "password": "WrongPassword999"},
    )
    wrong_email = client.post(
        "/api/v1/auth/login",
        json={"email": "nobody@example.com", "password": "WrongPassword999"},
    )
    assert wrong_pw.status_code == 401
    assert wrong_email.status_code == 401
    assert wrong_pw.get_json()["error"]["message"] == wrong_email.get_json()["error"]["message"]


def test_protected_me_requires_token_and_rejects_expired_token(app_client):
    app, client = app_client
    reg = client.post("/api/v1/auth/register", json=_register_payload())
    user_id = reg.get_json()["user"]["id"]

    unauth = client.get("/api/v1/auth/me")
    assert unauth.status_code == 401
    assert unauth.get_json()["error"]["code"] == "AUTH_REQUIRED"

    with app.app_context():
        expired = create_access_token(
            identity=str(user_id),
            expires_delta=timedelta(seconds=-5),
        )

    res = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {expired}"},
    )
    assert res.status_code == 401
    assert res.get_json()["error"]["code"] == "TOKEN_EXPIRED"


def test_logout_revokes_token(app_client):
    _, client = app_client
    reg = client.post("/api/v1/auth/register", json=_register_payload())
    token = reg.get_json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    me_before = client.get("/api/v1/auth/me", headers=headers)
    assert me_before.status_code == 200

    out = client.post("/api/v1/auth/logout", headers=headers)
    assert out.status_code == 200

    me_after = client.get("/api/v1/auth/me", headers=headers)
    assert me_after.status_code == 401
    assert me_after.get_json()["error"]["code"] == "TOKEN_REVOKED"


def test_login_rate_limit_returns_429(app_client):
    _, client = app_client
    for _ in range(10):
        res = client.post(
            "/api/v1/auth/login",
            json={"email": "nobody@example.com", "password": "Password123!"},
        )
        assert res.status_code == 401

    limited = client.post(
        "/api/v1/auth/login",
        json={"email": "nobody@example.com", "password": "Password123!"},
    )
    assert limited.status_code == 429
    assert limited.get_json()["error"]["code"] == "RATE_LIMITED"
