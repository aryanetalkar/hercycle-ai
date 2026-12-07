"""End-to-end user journey test across all HerCycle AI modules."""

from datetime import date, timedelta

import pytest

from app import create_app
from app.extensions import db, limiter
from app.rag.vector_store import MedicalVectorStore


class _FakeEmbeddings:
    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [[1.0, 0.0, 0.0, 0.0] for _ in texts]

    def embed_query(self, text: str) -> list[float]:
        return [1.0, 0.0, 0.0, 0.0]


@pytest.fixture()
def e2e_env(tmp_path):
    app = create_app(
        "testing",
        config_overrides={
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            "STORAGE_DIR": str(tmp_path),
            "CHROMA_DIR": str(tmp_path / "chroma"),
            "GEMINI_API_KEY": "fake-key",
            "RAG_MAX_DISTANCE": "0.5",
        },
    )
    with app.app_context():
        db.create_all()
        limiter.reset()
        store = MedicalVectorStore(chroma_dir=tmp_path / "chroma", embeddings=_FakeEmbeddings())
        store.upsert_chunks(
            document_id=1,
            title="NHS Periods",
            publisher="NHS",
            source_url="https://www.nhs.uk/conditions/periods/",
            embedding_model="gemini-embedding-2",
            chunks=[{"page": 1, "chunk_index": 0, "text": "Normal cycles are 21 to 35 days."}],
        )
        yield app, app.test_client(), store
        db.session.remove()
        db.drop_all()


def test_full_user_journey_e2e(e2e_env, monkeypatch):
    _, client, store = e2e_env
    monkeypatch.setattr("app.services.rag_service.build_vector_store", lambda settings: store)
    monkeypatch.setattr(
        "app.services.rag_service.generate_grounded_answer",
        lambda **kwargs: "Cycles commonly range 21 to 35 days [S1].",
    )

    # 1. Register & update profile/preferences
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Asha",
            "email": "asha.e2e@example.com",
            "password": "StrongPassword123!",
            "password_confirmation": "StrongPassword123!",
            "is_adult": True,
        },
    )
    assert reg.status_code == 201
    headers = {"Authorization": f"Bearer {reg.get_json()['access_token']}"}
    assert client.put("/api/v1/preferences", headers=headers, json={"ai_consent": True}).status_code == 200

    # 2. Log periods & check prediction/calendar
    today = date.today()
    assert (
        client.post(
            "/api/v1/periods",
            headers=headers,
            json={
                "start_date": (today - timedelta(days=33)).isoformat(),
                "end_date": (today - timedelta(days=29)).isoformat(),
            },
        ).status_code
        == 201
    )
    assert client.post("/api/v1/periods", headers=headers, json={"start_date": (today - timedelta(days=5)).isoformat()}).status_code == 201
    assert client.get("/api/v1/periods/prediction", headers=headers).get_json()["predicted_start"] is not None
    assert client.get(f"/api/v1/calendar?month={today.strftime('%Y-%m')}", headers=headers).status_code == 200

    # 3. Log symptoms, mood, journal & check insights
    assert client.post("/api/v1/symptoms", headers=headers, json={"log_date": today.isoformat(), "symptom_type": "cramps", "intensity": 3}).status_code == 201
    assert client.post("/api/v1/moods", headers=headers, json={"log_date": today.isoformat(), "mood": "happy"}).status_code == 201
    assert client.post("/api/v1/journal", headers=headers, json={"entry_date": today.isoformat(), "title": "Note", "content": "Feeling okay"}).status_code == 201
    assert client.get("/api/v1/insights", headers=headers).status_code == 200

    # 4. Create reminder & chat with Luna
    assert client.post("/api/v1/reminders", headers=headers, json={"title": "Hydrate", "remind_at": "2030-01-01T09:00"}).status_code == 201
    sess = client.post("/api/v1/chat/sessions", headers=headers, json={}).get_json()["session"]
    chat_res = client.post(f"/api/v1/chat/sessions/{sess['id']}/messages", headers=headers, json={"content": "What is a normal cycle?"})
    assert chat_res.status_code == 201
    assert len(chat_res.get_json()["assistant_message"]["sources"]) == 1

    # 5. Export, selective delete, and account delete
    exp = client.get("/api/v1/users/me/export", headers=headers).get_json()
    assert len(exp["periods"]) == 2
    assert client.delete("/api/v1/users/me/records", headers=headers, json={"categories": ["moods"]}).status_code == 200
    assert client.delete("/api/v1/users/me", headers=headers, json={"password": "StrongPassword123!"}).status_code == 200
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 401
