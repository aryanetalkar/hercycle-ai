"""Tests for Phase 4 models, constraints, cascade delete, profile, preferences, and dashboard."""

from datetime import date, datetime

import pytest
from sqlalchemy import event
from sqlalchemy.exc import IntegrityError

from app import create_app
from app.extensions import db, limiter
from app.models import (
    ChatMessage,
    ChatSession,
    HealthJournal,
    Mood,
    Period,
    Reminder,
    Symptom,
    User,
    UserPreference,
)


@pytest.fixture()
def app_client():
    """Isolated Flask app with SQLite foreign keys enabled."""
    app = create_app(
        "testing",
        config_overrides={"SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:"},
    )
    with app.app_context():
        @event.listens_for(db.engine, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        db.create_all()
        limiter.reset()
        yield app, app.test_client()
        db.session.remove()
        db.drop_all()


def _register_user(client, name: str, email: str, password: str = "StrongPass123!"):
    res = client.post(
        "/api/v1/auth/register",
        json={
            "name": name,
            "email": email,
            "password": password,
            "password_confirmation": password,
            "is_adult": True,
        },
    )
    assert res.status_code == 201
    return res.get_json()


def test_model_constraints_enforced(app_client):
    app, client = app_client
    reg = _register_user(client, "Asha", "asha@example.com")
    user_id = reg["user"]["id"]

    with app.app_context():
        bad_period = Period(
            user_id=user_id,
            start_date=date(2026, 5, 10),
            end_date=date(2026, 5, 5),
        )
        db.session.add(bad_period)
        with pytest.raises(IntegrityError):
            db.session.commit()
        db.session.rollback()

        bad_symptom = Symptom(
            user_id=user_id,
            log_date=date(2026, 5, 10),
            symptom_type="cramps",
            intensity=6,
        )
        db.session.add(bad_symptom)
        with pytest.raises(IntegrityError):
            db.session.commit()
        db.session.rollback()


def test_profile_password_preferences_and_dashboard(app_client):
    _, client = app_client
    reg = _register_user(client, "Asha", "asha@example.com")
    headers = {"Authorization": f"Bearer {reg['access_token']}"}

    # Update profile
    prof = client.put("/api/v1/users/me", headers=headers, json={"name": "Asha Rao"})
    assert prof.status_code == 200
    assert prof.get_json()["user"]["name"] == "Asha Rao"

    # Change password
    pw = client.put(
        "/api/v1/users/me/password",
        headers=headers,
        json={
            "current_password": "StrongPass123!",
            "new_password": "NewStrongPass456!",
            "new_password_confirmation": "NewStrongPass456!",
        },
    )
    assert pw.status_code == 200

    # Preferences default off, updating consent records timestamp
    pref_get = client.get("/api/v1/preferences", headers=headers)
    assert pref_get.status_code == 200
    assert pref_get.get_json()["preferences"]["ai_consent"] is False
    assert pref_get.get_json()["preferences"]["consent_updated_at"] is None

    pref_put = client.put(
        "/api/v1/preferences",
        headers=headers,
        json={"ai_consent": True, "reminder_days_before": 5},
    )
    assert pref_put.status_code == 200
    updated = pref_put.get_json()["preferences"]
    assert updated["ai_consent"] is True
    assert updated["reminder_days_before"] == 5
    assert updated["consent_updated_at"] is not None

    # Dashboard returns real values / null
    dash = client.get("/api/v1/dashboard", headers=headers)
    assert dash.status_code == 200
    dash_data = dash.get_json()
    assert dash_data["greeting_name"] == "Asha Rao"
    assert dash_data["cycle_day"] is None
    assert dash_data["counts"]["periods"] == 0


def test_delete_account_cascades_and_leaves_other_user_untouched(app_client):
    app, client = app_client
    user_a = _register_user(client, "User A", "a@example.com")
    user_b = _register_user(client, "User B", "b@example.com")
    id_a = user_a["user"]["id"]
    id_b = user_b["user"]["id"]

    with app.app_context():
        for uid in (id_a, id_b):
            db.session.add(Period(user_id=uid, start_date=date(2026, 5, 1)))
            db.session.add(Symptom(user_id=uid, log_date=date(2026, 5, 1), symptom_type="cramps", intensity=3))
            db.session.add(Mood(user_id=uid, log_date=date(2026, 5, 1), mood="happy"))
            db.session.add(HealthJournal(user_id=uid, entry_date=date(2026, 5, 1), title="Note", content="Body"))
            db.session.add(Reminder(user_id=uid, title="Drink water", remind_at=datetime(2026, 5, 2, 9, 0)))
            sess = ChatSession(user_id=uid, title="Question")
            db.session.add(sess)
            db.session.flush()
            db.session.add(ChatMessage(session_id=sess.id, user_id=uid, role="user", content="Hi"))
        db.session.commit()

    headers_a = {"Authorization": f"Bearer {user_a['access_token']}"}
    wrong_pw = client.delete("/api/v1/users/me", headers=headers_a, json={"password": "wrong"})
    assert wrong_pw.status_code == 400

    deleted = client.delete("/api/v1/users/me", headers=headers_a, json={"password": "StrongPass123!"})
    assert deleted.status_code == 200

    with app.app_context():
        assert db.session.get(User, id_a) is None
        assert db.session.get(User, id_b) is not None
        assert UserPreference.query.filter_by(user_id=id_a).count() == 0
        assert Period.query.filter_by(user_id=id_a).count() == 0
        assert Symptom.query.filter_by(user_id=id_a).count() == 0
        assert Mood.query.filter_by(user_id=id_a).count() == 0
        assert HealthJournal.query.filter_by(user_id=id_a).count() == 0
        assert Reminder.query.filter_by(user_id=id_a).count() == 0
        assert ChatSession.query.filter_by(user_id=id_a).count() == 0
        assert ChatMessage.query.filter_by(user_id=id_a).count() == 0

        # User B's data is completely untouched
        assert UserPreference.query.filter_by(user_id=id_b).count() == 1
        assert Period.query.filter_by(user_id=id_b).count() == 1
        assert ChatMessage.query.filter_by(user_id=id_b).count() == 1
