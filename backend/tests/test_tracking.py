"""Tests for symptoms, moods, journal CRUD, validation, isolation, and dashboard widgets."""

from datetime import date, timedelta

import pytest

from app import create_app
from app.extensions import db, limiter


@pytest.fixture()
def app_client():
    app = create_app(
        "testing",
        config_overrides={"SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:"},
    )
    with app.app_context():
        db.create_all()
        limiter.reset()
        yield app.test_client()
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
    return {"Authorization": f"Bearer {res.get_json()['access_token']}"}


def test_symptoms_crud_validation_and_isolation(app_client):
    h1 = _register(app_client, "u1@example.com")
    h2 = _register(app_client, "u2@example.com")
    today = date.today().isoformat()
    future = (date.today() + timedelta(days=2)).isoformat()

    # Invalid intensity & future date
    assert (
        app_client.post(
            "/api/v1/symptoms",
            headers=h1,
            json={"log_date": today, "symptom_type": "cramps", "intensity": 6},
        ).status_code
        == 400
    )
    assert (
        app_client.post(
            "/api/v1/symptoms",
            headers=h1,
            json={"log_date": future, "symptom_type": "cramps", "intensity": 3},
        ).status_code
        == 400
    )
    assert (
        app_client.post(
            "/api/v1/symptoms",
            headers=h1,
            json={"log_date": today, "symptom_type": "custom", "custom_name": "", "intensity": 3},
        ).status_code
        == 400
    )

    # Create & duplicate
    created = app_client.post(
        "/api/v1/symptoms",
        headers=h1,
        json={"log_date": today, "symptom_type": "cramps", "intensity": 4},
    )
    assert created.status_code == 201
    sid = created.get_json()["symptom"]["id"]

    dup = app_client.post(
        "/api/v1/symptoms",
        headers=h1,
        json={"log_date": today, "symptom_type": "cramps", "intensity": 2},
    )
    assert dup.status_code == 409

    # Update & two-user 404 isolation
    assert (
        app_client.put(
            f"/api/v1/symptoms/{sid}",
            headers=h2,
            json={"log_date": today, "symptom_type": "cramps", "intensity": 2},
        ).status_code
        == 404
    )
    assert app_client.delete(f"/api/v1/symptoms/{sid}", headers=h2).status_code == 404

    upd = app_client.put(
        f"/api/v1/symptoms/{sid}",
        headers=h1,
        json={"log_date": today, "symptom_type": "headache", "intensity": 2},
    )
    assert upd.status_code == 200
    assert upd.get_json()["symptom"]["symptom_type"] == "headache"

    # Dashboard reflects recent symptoms
    dash = app_client.get("/api/v1/dashboard", headers=h1).get_json()
    assert len(dash["recent_symptoms"]) == 1
    assert dash["recent_symptoms"][0]["symptom_type"] == "headache"


def test_moods_crud_validation_and_dashboard_chart(app_client):
    h1 = _register(app_client, "m1@example.com")
    h2 = _register(app_client, "m2@example.com")
    today = date.today().isoformat()

    assert (
        app_client.post(
            "/api/v1/moods",
            headers=h1,
            json={"log_date": today, "mood": "ecstatic"},
        ).status_code
        == 400
    )

    c1 = app_client.post(
        "/api/v1/moods",
        headers=h1,
        json={"log_date": today, "mood": "happy", "note": "Slept well"},
    )
    assert c1.status_code == 201
    mid = c1.get_json()["mood"]["id"]

    assert (
        app_client.post(
            "/api/v1/moods",
            headers=h1,
            json={"log_date": today, "mood": "happy"},
        ).status_code
        == 409
    )
    assert app_client.delete(f"/api/v1/moods/{mid}", headers=h2).status_code == 404

    dash = app_client.get("/api/v1/dashboard", headers=h1).get_json()
    assert dash["mood_overview"]["happy"] == 1


def test_journal_crud_default_consent_isolation_and_plain_text_script(app_client):
    h1 = _register(app_client, "j1@example.com")
    h2 = _register(app_client, "j2@example.com")
    today = date.today().isoformat()

    script_payload = "<script>alert('xss')</script> Mild cramps today."
    c1 = app_client.post(
        "/api/v1/journal",
        headers=h1,
        json={"entry_date": today, "title": "Day 1", "content": script_payload},
    )
    assert c1.status_code == 201
    entry = c1.get_json()["entry"]
    assert entry["include_in_ai"] is False
    assert entry["content"] == script_payload  # stored & returned as plain text, rendered safely by React

    eid = entry["id"]
    assert app_client.get(f"/api/v1/journal/{eid}", headers=h2).status_code == 404
    assert app_client.delete(f"/api/v1/journal/{eid}", headers=h2).status_code == 404

    upd = app_client.put(
        f"/api/v1/journal/{eid}",
        headers=h1,
        json={
            "entry_date": today,
            "title": "Day 1 updated",
            "content": "Feeling better.",
            "include_in_ai": True,
        },
    )
    assert upd.status_code == 200
    assert upd.get_json()["entry"]["include_in_ai"] is True
