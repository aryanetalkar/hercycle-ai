"""Integration tests for period CRUD, calendar, dashboard, and user isolation."""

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


def test_period_crud_finish_ongoing_stats_and_calendar(app_client):
    headers = _register(app_client, "asha@example.com")
    today = date.today()
    s1 = (today - timedelta(days=35)).isoformat()
    e1 = (today - timedelta(days=31)).isoformat()
    s2 = (today - timedelta(days=7)).isoformat()

    # Create completed period
    r1 = app_client.post(
        "/api/v1/periods",
        headers=headers,
        json={"start_date": s1, "end_date": e1, "flow": "medium"},
    )
    assert r1.status_code == 201
    assert r1.get_json()["period"]["duration_days"] == 5

    # Create ongoing period
    r2 = app_client.post(
        "/api/v1/periods",
        headers=headers,
        json={"start_date": s2, "flow": "heavy"},
    )
    assert r2.status_code == 201
    p2_id = r2.get_json()["period"]["id"]
    assert r2.get_json()["period"]["is_ongoing"] is True

    # Second ongoing period rejected
    r_second = app_client.post(
        "/api/v1/periods",
        headers=headers,
        json={"start_date": (today - timedelta(days=2)).isoformat()},
    )
    assert r_second.status_code == 400
    assert r_second.get_json()["error"]["code"] == "ONGOING_PERIOD_EXISTS"

    # Finish ongoing period
    e2 = (today - timedelta(days=3)).isoformat()
    r_finish = app_client.put(
        f"/api/v1/periods/{p2_id}",
        headers=headers,
        json={"end_date": e2},
    )
    assert r_finish.status_code == 200
    assert r_finish.get_json()["period"]["is_ongoing"] is False
    assert r_finish.get_json()["period"]["duration_days"] == 5

    # Stats, prediction, calendar, dashboard
    stats = app_client.get("/api/v1/periods/stats", headers=headers).get_json()
    assert stats["average_cycle_length"] == 28
    assert stats["current_cycle_day"] == 8

    pred = app_client.get("/api/v1/periods/prediction", headers=headers).get_json()
    assert pred["confidence"] == "low confidence"

    cal = app_client.get(
        f"/api/v1/calendar?month={today.strftime('%Y-%m')}", headers=headers
    )
    assert cal.status_code == 200
    assert len(cal.get_json()["days"]) >= 28

    dash = app_client.get("/api/v1/dashboard", headers=headers).get_json()
    assert dash["average_cycle_length"] == 28
    assert dash["cycle_day"] == 8

    # Delete period
    d = app_client.delete(f"/api/v1/periods/{p2_id}", headers=headers)
    assert d.status_code == 200


def test_period_isolation_returns_404(app_client):
    headers_a = _register(app_client, "usera@example.com")
    headers_b = _register(app_client, "userb@example.com")

    s1 = (date.today() - timedelta(days=10)).isoformat()
    created = app_client.post(
        "/api/v1/periods",
        headers=headers_a,
        json={"start_date": s1},
    )
    pid = created.get_json()["period"]["id"]

    assert (
        app_client.put(f"/api/v1/periods/{pid}", headers=headers_b, json={"flow": "light"}).status_code
        == 404
    )
    assert app_client.delete(f"/api/v1/periods/{pid}", headers=headers_b).status_code == 404
