"""Security hardening tests: auth, RBAC, ID isolation, tampering, headers, outages."""

from datetime import date, datetime, timedelta

import pytest
from sqlalchemy.exc import OperationalError

from app import create_app
from app.extensions import db, limiter
from app.models import ChatSession, HealthJournal, Mood, Period, Reminder, Symptom
from app.rag.vector_store import VectorStoreError


@pytest.fixture()
def env(tmp_path):
    app = create_app(
        "testing",
        config_overrides={
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            "STORAGE_DIR": str(tmp_path),
            "CHROMA_DIR": str(tmp_path / "chroma"),
            "GEMINI_API_KEY": "",
        },
    )
    with app.app_context():
        db.create_all()
        limiter.reset()
        client = app.test_client()

        u1 = client.post(
            "/api/v1/auth/register",
            json={
                "name": "User One",
                "email": "one@example.com",
                "password": "StrongPassword123!",
                "password_confirmation": "StrongPassword123!",
                "is_adult": True,
            },
        ).get_json()
        u2 = client.post(
            "/api/v1/auth/register",
            json={
                "name": "User Two",
                "email": "two@example.com",
                "password": "StrongPassword123!",
                "password_confirmation": "StrongPassword123!",
                "is_adult": True,
            },
        ).get_json()

        today = date.today()
        p = Period(user_id=u1["user"]["id"], start_date=today - timedelta(days=4))
        s = Symptom(user_id=u1["user"]["id"], log_date=today, symptom_type="cramps", intensity=3)
        m = Mood(user_id=u1["user"]["id"], log_date=today, mood="happy")
        j = HealthJournal(user_id=u1["user"]["id"], entry_date=today, title="T", content="C")
        r = Reminder(user_id=u1["user"]["id"], title="R", remind_at=datetime(2030, 1, 1, 9, 0))
        cs = ChatSession(user_id=u1["user"]["id"], title="Chat")
        db.session.add_all([p, s, m, j, r, cs])
        db.session.commit()

        ids = {"period": p.id, "symptom": s.id, "mood": m.id, "journal": j.id, "reminder": r.id, "chat": cs.id}
        yield app, client, u1, u2, ids
        db.session.remove()
        db.drop_all()


def test_security_headers_and_unauthenticated_access(env):
    _, client, _, _, _ = env
    health = client.get("/api/v1/health")
    assert health.headers.get("X-Content-Type-Options") == "nosniff"
    assert health.headers.get("X-Frame-Options") == "DENY"
    assert health.headers.get("Cache-Control") == "no-store"

    protected_gets = [
        "/api/v1/auth/me",
        "/api/v1/preferences",
        "/api/v1/dashboard",
        "/api/v1/periods",
        "/api/v1/calendar",
        "/api/v1/symptoms",
        "/api/v1/moods",
        "/api/v1/journal",
        "/api/v1/insights",
        "/api/v1/reminders",
        "/api/v1/notifications",
        "/api/v1/chat/sessions",
        "/api/v1/users/me/export",
        "/api/v1/admin/documents",
    ]
    for path in protected_gets:
        assert client.get(path).status_code == 401


def test_token_tampering_rejected(env):
    _, client, u1, _, _ = env
    tampered = u1["access_token"][:-4] + "XXXX"
    res = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {tampered}"})
    assert res.status_code == 401
    assert res.get_json()["error"]["code"] == "INVALID_TOKEN"


def test_two_user_attack_on_every_id_route_returns_404(env):
    _, client, _, u2, ids = env
    h2 = {"Authorization": f"Bearer {u2['access_token']}"}

    assert client.put(f"/api/v1/periods/{ids['period']}", headers=h2, json={"flow": "light"}).status_code == 404
    assert client.delete(f"/api/v1/periods/{ids['period']}", headers=h2).status_code == 404
    assert client.put(f"/api/v1/symptoms/{ids['symptom']}", headers=h2, json={"log_date": date.today().isoformat(), "symptom_type": "acne", "intensity": 1}).status_code == 404
    assert client.delete(f"/api/v1/symptoms/{ids['symptom']}", headers=h2).status_code == 404
    assert client.put(f"/api/v1/moods/{ids['mood']}", headers=h2, json={"log_date": date.today().isoformat(), "mood": "sad"}).status_code == 404
    assert client.delete(f"/api/v1/moods/{ids['mood']}", headers=h2).status_code == 404
    assert client.get(f"/api/v1/journal/{ids['journal']}", headers=h2).status_code == 404
    assert client.put(f"/api/v1/journal/{ids['journal']}", headers=h2, json={"entry_date": date.today().isoformat(), "title": "X", "content": "Y"}).status_code == 404
    assert client.delete(f"/api/v1/journal/{ids['journal']}", headers=h2).status_code == 404
    assert client.put(f"/api/v1/reminders/{ids['reminder']}", headers=h2, json={"title": "X", "remind_at": "2030-01-01T10:00"}).status_code == 404
    assert client.delete(f"/api/v1/reminders/{ids['reminder']}", headers=h2).status_code == 404
    assert client.post(f"/api/v1/reminders/{ids['reminder']}/dismiss", headers=h2).status_code == 404
    assert client.get(f"/api/v1/chat/sessions/{ids['chat']}/messages", headers=h2).status_code == 404
    assert client.post(f"/api/v1/chat/sessions/{ids['chat']}/messages", headers=h2, json={"content": "hi"}).status_code == 404
    assert client.delete(f"/api/v1/chat/sessions/{ids['chat']}", headers=h2).status_code == 404


def test_sqli_and_xss_strings_handled_safely(env):
    _, client, u1, _, _ = env
    h1 = {"Authorization": f"Bearer {u1['access_token']}"}
    sqli = "' OR 1=1; DROP TABLE users; -- <script>alert(1)</script>"
    res = client.post(
        "/api/v1/journal",
        headers=h1,
        json={"entry_date": date.today().isoformat(), "title": "Test", "content": sqli},
    )
    assert res.status_code == 201
    assert res.get_json()["entry"]["content"] == sqli


def test_outage_simulations_return_503_safely(env, monkeypatch):
    _, client, u1, _, ids = env
    h1 = {"Authorization": f"Bearer {u1['access_token']}"}

    # Simulate MySQL down
    def fail_db(*args, **kwargs):
        raise OperationalError("SELECT 1", {}, Exception("DB down"))

    monkeypatch.setattr(db.session, "execute", fail_db)
    assert client.get("/api/v1/health").status_code == 503
    monkeypatch.undo()

    # Simulate Chroma/Gemini outage on chat
    def fail_rag(*args, **kwargs):
        raise VectorStoreError("Chroma unreachable")

    monkeypatch.setattr("app.routes.chat.answer_personalized_question", fail_rag)
    res = client.post(
        f"/api/v1/chat/sessions/{ids['chat']}/messages",
        headers=h1,
        json={"content": "What is PCOS?"},
    )
    assert res.status_code == 503
    assert res.get_json()["error"]["code"] == "RAG_UNAVAILABLE"
