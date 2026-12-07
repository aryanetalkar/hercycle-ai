"""Tests for insights, reminders, repeat rules, timezone conversion, export, and selective deletion."""

from datetime import date, datetime, timedelta

import pytest

from app import create_app
from app.extensions import db, limiter
from app.models import Mood, Period, Reminder, Symptom
from app.services.notification_service import advance_reminder_time, local_iso_to_utc_naive


@pytest.fixture()
def app_client():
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


def _register(client, email: str):
    res = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Tester",
            "email": email,
            "password": "StrongPassword123!",
            "password_confirmation": "StrongPassword123!",
            "is_adult": True,
        },
    )
    assert res.status_code == 201
    data = res.get_json()
    return data["user"]["id"], {"Authorization": f"Bearer {data['access_token']}"}


def test_insights_hand_calculated_and_insufficient_data(app_client):
    app, client = app_client
    uid, headers = _register(client, "ins@example.com")

    # Insufficient data initially
    empty = client.get("/api/v1/insights", headers=headers).get_json()
    assert empty["cycle_variation"]["has_enough_data"] is False
    assert empty["symptoms_summary"]["has_enough_data"] is False
    assert empty["mood_summary"]["has_enough_data"] is False

    today = date.today()
    with app.app_context():
        # 3 periods -> 2 cycles of 25 and 35 days (variation = 10 > 7 -> irregular)
        db.session.add(Period(user_id=uid, start_date=today - timedelta(days=65)))
        db.session.add(Period(user_id=uid, start_date=today - timedelta(days=40)))
        db.session.add(Period(user_id=uid, start_date=today - timedelta(days=5)))
        db.session.add(Symptom(user_id=uid, log_date=today - timedelta(days=2), symptom_type="cramps", intensity=4))
        db.session.add(Symptom(user_id=uid, log_date=today - timedelta(days=1), symptom_type="cramps", intensity=2))
        db.session.add(Mood(user_id=uid, log_date=today - timedelta(days=2), mood="tired"))
        db.session.add(Mood(user_id=uid, log_date=today - timedelta(days=1), mood="tired"))
        db.session.commit()

    ins = client.get("/api/v1/insights", headers=headers).get_json()
    assert ins["cycle_variation"]["has_enough_data"] is True
    assert ins["cycle_variation"]["min_length"] == 25
    assert ins["cycle_variation"]["max_length"] == 35
    assert ins["cycle_variation"]["variation_days"] == 10
    assert ins["cycle_variation"]["is_irregular"] is True
    assert ins["symptoms_summary"]["top_symptoms"][0]["symptom"] == "cramps"
    assert ins["symptoms_summary"]["top_symptoms"][0]["count"] == 2
    assert ins["symptoms_summary"]["top_symptoms"][0]["avg_intensity"] == 3.0
    assert ins["mood_summary"]["patterns"][0] == {"mood": "tired", "count": 2}
    slugs = {s["slug"] for s in ins["suggestions"]}
    assert {"pcos-pcod", "period-pain", "exercise-and-yoga"}.issubset(slugs)


def test_reminders_timezone_repeat_rules_and_notifications(app_client):
    app, client = app_client
    uid, headers = _register(client, "rem@example.com")

    # Timezone conversion: 2026-06-01T10:00 in Asia/Kolkata (+05:30) == 04:30 UTC
    utc_dt = local_iso_to_utc_naive("2026-06-01T10:00", "Asia/Kolkata")
    assert utc_dt == datetime(2026, 6, 1, 4, 30)

    # Monthly repeat clamps Jan 31 -> Feb 28
    assert advance_reminder_time(datetime(2026, 1, 31, 9, 0), "monthly") == datetime(2026, 2, 28, 9, 0)
    assert advance_reminder_time(datetime(2026, 1, 31, 9, 0), "daily") == datetime(2026, 2, 1, 9, 0)
    assert advance_reminder_time(datetime(2026, 1, 31, 9, 0), "weekly") == datetime(2026, 2, 7, 9, 0)

    # Past reminder rejected
    past = client.post(
        "/api/v1/reminders",
        headers=headers,
        json={"title": "Past", "remind_at": "2020-01-01T09:00", "repeat_rule": "none"},
    )
    assert past.status_code == 400
    assert past.get_json()["error"]["code"] == "PAST_REMINDER_TIME"

    # Insert a due reminder directly to test /notifications & dismiss
    with app.app_context():
        r = Reminder(
            user_id=uid,
            title="Log symptom",
            remind_at=datetime.utcnow() - timedelta(minutes=5),
            repeat_rule="daily",
            enabled=True,
        )
        db.session.add(r)
        db.session.commit()
        rid = r.id

    notif = client.get("/api/v1/notifications", headers=headers).get_json()
    assert notif["count"] == 1
    assert notif["items"][0]["title"] == "Log symptom"

    dismissed = client.post(f"/api/v1/reminders/{rid}/dismiss", headers=headers)
    assert dismissed.status_code == 200

    notif_after = client.get("/api/v1/notifications", headers=headers).get_json()
    assert notif_after["count"] == 0


def test_export_and_selective_delete_isolated_by_user(app_client):
    app, client = app_client
    u1, h1 = _register(client, "exp1@example.com")
    u2, h2 = _register(client, "exp2@example.com")
    today = date.today()

    with app.app_context():
        db.session.add(Period(user_id=u1, start_date=today - timedelta(days=5)))
        db.session.add(Symptom(user_id=u1, log_date=today, symptom_type="cramps", intensity=3))
        db.session.add(Mood(user_id=u1, log_date=today, mood="happy"))
        db.session.add(Period(user_id=u2, start_date=today - timedelta(days=3)))
        db.session.commit()

    exp1 = client.get("/api/v1/users/me/export", headers=h1).get_json()
    assert exp1["user"]["email"] == "exp1@example.com"
    assert "password_hash" not in exp1["user"]
    assert len(exp1["periods"]) == 1
    assert len(exp1["symptoms"]) == 1
    assert len(exp1["moods"]) == 1

    # Delete only symptoms for User 1
    del_res = client.delete(
        "/api/v1/users/me/records",
        headers=h1,
        json={"categories": ["symptoms"]},
    )
    assert del_res.status_code == 200
    assert del_res.get_json()["deleted"]["symptoms"] == 1

    exp1_after = client.get("/api/v1/users/me/export", headers=h1).get_json()
    assert len(exp1_after["symptoms"]) == 0
    assert len(exp1_after["periods"]) == 1
    assert len(exp1_after["moods"]) == 1

    # User 2 untouched
    exp2 = client.get("/api/v1/users/me/export", headers=h2).get_json()
    assert len(exp2["periods"]) == 1
