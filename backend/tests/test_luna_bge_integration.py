"""Phase F tests: end-to-end Luna AI chat with real BGE retrieval and Gemini 3.8 Flash."""

from datetime import date, timedelta
from types import SimpleNamespace

from google.genai import errors as genai_errors
import pytest

from app import create_app
from app.extensions import db, limiter
from app.models import ChatMessage, HealthJournal, Period, Symptom
from app.rag.embeddings import BGE_DEFAULT_MODEL, BGE_DEFAULT_REVISION, BgeEmbeddings
from app.rag.generate import (
    INSUFFICIENT_INFO_MESSAGE,
    OUT_OF_DOMAIN_MESSAGE,
    generate_grounded_answer,
    GenerationError,
)
from app.rag.vector_store import BGE_COLLECTION_NAME, MedicalVectorStore


@pytest.fixture()
def luna_bge_env(tmp_path):
    app = create_app(
        "testing",
        config_overrides={
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            "STORAGE_DIR": str(tmp_path),
            "CHROMA_DIR": str(tmp_path / "chroma"),
            "EMBEDDING_PROVIDER": "bge",
            "BGE_OFFLINE_ONLY": "true",
            "LLM_PROVIDER": "gemini",
            "GEMINI_API_KEY": "secret-test-key-never-leak",
            "GEMINI_CHAT_MODEL": "gemini-3.8-flash",
            "RAG_MAX_DISTANCE": "0.45",
        },
    )

    with app.app_context():
        db.create_all()
        limiter.reset()

        bge = BgeEmbeddings(offline_only=True)

        store = MedicalVectorStore(
            chroma_dir=tmp_path / "chroma",
            embeddings=bge,
            collection_name=BGE_COLLECTION_NAME,
            embedding_provider="bge",
            embedding_model=BGE_DEFAULT_MODEL,
            model_revision=BGE_DEFAULT_REVISION,
            embedding_dimensions=768,
        )

        store.upsert_chunks_batched(
            document_id=1,
            title="NHS Period Pain Guide",
            publisher="NHS",
            source_url="https://www.nhs.uk/symptoms/period-pain/",
            embedding_model=BGE_DEFAULT_MODEL,
            publication_year=2025,
            chunks=[
                {
                    "page": 3,
                    "chunk_index": 0,
                    "text": (
                        "Primary dysmenorrhea is cramping caused by "
                        "prostaglandins making the uterus contract."
                    ),
                }
            ],
        )

        client = app.test_client()

        u1 = client.post(
            "/api/v1/auth/register",
            json={
                "name": "Asha",
                "email": "asha.f@example.com",
                "password": "StrongPassword123!",
                "password_confirmation": "StrongPassword123!",
                "is_adult": True,
            },
        ).get_json()

        u2 = client.post(
            "/api/v1/auth/register",
            json={
                "name": "Maya",
                "email": "maya.f@example.com",
                "password": "StrongPassword123!",
                "password_confirmation": "StrongPassword123!",
                "is_adult": True,
            },
        ).get_json()

        today = date.today()

        db.session.add(
            Period(
                user_id=u1["user"]["id"],
                start_date=today - timedelta(days=30),
            )
        )

        db.session.add(
            Symptom(
                user_id=u1["user"]["id"],
                log_date=today,
                symptom_type="cramps",
                intensity=4,
            )
        )

        db.session.add(
            HealthJournal(
                user_id=u1["user"]["id"],
                entry_date=today,
                title="Asha note",
                content="ASHA_OPTED_IN_NOTE",
                include_in_ai=True,
            )
        )

        db.session.add(
            HealthJournal(
                user_id=u2["user"]["id"],
                entry_date=today,
                title="Maya private note",
                content="MAYA_SECRET_NOTE",
                include_in_ai=True,
            )
        )

        db.session.commit()

        yield app, client, u1, u2, store

        db.session.remove()
        db.drop_all()


def test_luna_bge_retrieval_to_gemini_38_flash_cited_flow(
    luna_bge_env, monkeypatch
):
    app, client, u1, u2, store = luna_bge_env

    h1 = {"Authorization": f"Bearer {u1['access_token']}"}
    h2 = {"Authorization": f"Bearer {u2['access_token']}"}

    captured = []

    def fake_generate(
        api_key,
        model,
        system_prompt,
        user_prompt,
        client=None,
        **kwargs
    ):
        captured.append(
            {
                "model": model,
                "system": system_prompt,
                "user": user_prompt,
            }
        )
        return "Period cramps are commonly linked to prostaglandins [S1]. Fake [S88]."

    monkeypatch.setattr(
        "app.services.rag_service.generate_grounded_answer",
        fake_generate,
    )

    # Keep this test isolated from the production TiDB vector database.
    monkeypatch.setattr(
        "app.services.rag_service.build_vector_store",
        lambda settings, embeddings=None: store,
    )

    s1 = client.post(
        "/api/v1/chat/sessions",
        headers=h1,
        json={},
    ).get_json()["session"]["id"]

    # 1. Relevant question -> BGE retrieves NHS doc -> Gemini 3.8 Flash -> verified citation
    res = client.post(
        f"/api/v1/chat/sessions/{s1}/messages",
        headers=h1,
        json={"content": "What causes primary period cramps?"},
    )

    assert res.status_code == 201

    msg = res.get_json()["assistant_message"]

    assert msg["status"] == "ok"
    assert msg["used_personal_context"] is False
    assert "[S1]" in msg["content"]
    assert "[S88]" not in msg["content"]
    assert msg["sources"][0]["title"] == "NHS Period Pain Guide"
    assert msg["sources"][0]["publisher"] == "NHS"
    assert msg["sources"][0]["page"] == 3
    assert msg["sources"][0]["publication_year"] == 2025
    assert captured[-1]["model"] == "gemini-3.8-flash"
    assert "MEDICAL_SOURCES:" in captured[-1]["user"]

    # 2. Irrelevant question -> refused without calling Gemini
    calls_before = len(captured)

    oos = client.post(
        f"/api/v1/chat/sessions/{s1}/messages",
        headers=h1,
        json={"content": "How do I bake a chocolate cake?"},
    )

    assert oos.status_code == 201
    assert oos.get_json()["assistant_message"]["status"] == "insufficient"

    answer = oos.get_json()["assistant_message"]
    answer_content = answer["answer"] if "answer" in answer else answer["content"]

    assert answer_content == OUT_OF_DOMAIN_MESSAGE
    assert len(captured) == calls_before

    # 3. Consent-gated personal context + two-user isolation
    client.put(
        "/api/v1/preferences",
        headers=h1,
        json={
            "ai_consent": True,
            "journal_ai_consent": True,
        },
    )

    pers = client.post(
        f"/api/v1/chat/sessions/{s1}/messages",
        headers=h1,
        json={"content": "What do my notes say about period cramps?"},
    )

    assert pers.status_code == 201
    assert pers.get_json()["assistant_message"]["used_personal_context"] is True
    assert "ASHA_OPTED_IN_NOTE" in captured[-1]["user"]
    assert "MAYA_SECRET_NOTE" not in captured[-1]["user"]

    # User 2 cannot access User 1's session
    assert (
        client.get(
            f"/api/v1/chat/sessions/{s1}/messages",
            headers=h2,
        ).status_code
        == 404
    )

    # Personal data never enters the vector database.
    chroma_docs = " ".join(
        store._collection.get(include=["documents"])["documents"]
    )

    assert "ASHA_OPTED_IN_NOTE" not in chroma_docs
    assert "MAYA_SECRET_NOTE" not in chroma_docs


def test_gemini_quota_429_and_timeout_handled_safely(
    luna_bge_env, monkeypatch
):
    app, client, u1, _, store = luna_bge_env

    h1 = {"Authorization": f"Bearer {u1['access_token']}"}

    s1 = client.post(
        "/api/v1/chat/sessions",
        headers=h1,
        json={},
    ).get_json()["session"]["id"]

    # Keep this test isolated from the production TiDB vector database.
    monkeypatch.setattr(
        "app.services.rag_service.build_vector_store",
        lambda settings, embeddings=None: store,
    )

    # 1. Quota 429 mapped cleanly
    class QuotaModels:
        def generate_content(self, **kwargs):
            raise genai_errors.APIError(
                code=429,
                response_json={"error": {"message": "Quota"}},
            )

    with pytest.raises(GenerationError, match="quota exceeded"):
        generate_grounded_answer(
            api_key="secret-test-key-never-leak",
            model="gemini-3.8-flash",
            system_prompt="sys",
            user_prompt="usr",
            client=SimpleNamespace(models=QuotaModels()),
        )

    # 2. Timeout mapped cleanly
    class TimeoutModels:
        def generate_content(self, **kwargs):
            raise TimeoutError("timed out")

    with pytest.raises(GenerationError, match="timed out"):
        generate_grounded_answer(
            api_key="secret-test-key-never-leak",
            model="gemini-3.8-flash",
            system_prompt="sys",
            user_prompt="usr",
            client=SimpleNamespace(models=TimeoutModels()),
        )

    # 3. Chat endpoint returns 503 without saving a fake assistant reply
    # or leaking the API key.
    monkeypatch.setattr(
        "app.services.rag_service.generate_grounded_answer",
        lambda **kwargs: (
            _ for _ in ()
        ).throw(
            GenerationError(
                "Gemini quota exceeded. Please try again later."
            )
        ),
    )

    res = client.post(
        f"/api/v1/chat/sessions/{s1}/messages",
        headers=h1,
        json={"content": "What causes period cramps?"},
    )

    assert res.status_code == 503

    body = res.get_json()

    assert body["error"]["code"] == "RAG_UNAVAILABLE"
    assert "secret-test-key-never-leak" not in res.get_data(as_text=True)

    with app.app_context():
        assert ChatMessage.query.filter_by(session_id=s1).count() == 0
