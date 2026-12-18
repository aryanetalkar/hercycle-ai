"""Mocked unit & integration tests for the Phase 9 RAG pipeline."""

from types import SimpleNamespace

import pytest
from werkzeug.security import generate_password_hash

from app import create_app
from app.extensions import db, limiter
from app.models import User
from app.models.user import utc_now
from app.rag.embeddings import EmbeddingError, GeminiEmbeddings
from app.rag.generate import INSUFFICIENT_INFO_MESSAGE, OUT_OF_DOMAIN_MESSAGE, verify_citations
from app.rag.safety import EMERGENCY_MESSAGE, check_emergency
from app.rag.vector_store import MedicalVectorStore
from app.services.rag_service import answer_general_question


class _FakeEmbeddings:
    """Deterministic local embeddings for ChromaDB tests (no external API)."""

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        vecs = []
        for t in texts:
            lower = t.lower()
            if "cramps" in lower or "prostaglandins" in lower:
                vecs.append([1.0, 0.0, 0.0, 0.0])
            elif "pcos" in lower:
                vecs.append([0.0, 1.0, 0.0, 0.0])
            else:
                vecs.append([0.0, 0.0, 1.0, 0.0])
        return vecs

    def embed_query(self, text: str) -> list[float]:
        return self.embed_documents([text])[0]


def test_gemini_embeddings_wraps_each_text_and_checks_vector_count():
    class FakeModels:
        def embed_content(self, model, contents, config):
            # Verify each item is a Content object, not a raw merged string
            assert len(contents) == 2
            return SimpleNamespace(
                embeddings=[
                    SimpleNamespace(values=[0.1, 0.2]),
                    SimpleNamespace(values=[0.3, 0.4]),
                ]
            )

    fake_client = SimpleNamespace(models=FakeModels())
    emb = GeminiEmbeddings(api_key="test-key", dimensions=2, client=fake_client)
    vecs = emb.embed_documents(["chunk 1", "chunk 2"])
    assert len(vecs) == 2

    # Mismatched vector count must raise EmbeddingError
    class BadModels:
        def embed_content(self, model, contents, config):
            return SimpleNamespace(embeddings=[SimpleNamespace(values=[0.1, 0.2])])

    bad_emb = GeminiEmbeddings(api_key="test-key", dimensions=2, client=SimpleNamespace(models=BadModels()))
    with pytest.raises(EmbeddingError, match="Expected 2"):
        bad_emb.embed_documents(["chunk 1", "chunk 2"])


def test_chroma_persistence_and_delete_vectors(tmp_path):
    chroma_dir = tmp_path / "chroma"
    store1 = MedicalVectorStore(chroma_dir=chroma_dir, embeddings=_FakeEmbeddings())
    store1.upsert_chunks(
        document_id=10,
        title="Period Pain Guide",
        publisher="NHS",
        source_url="https://www.nhs.uk/symptoms/period-pain/",
        embedding_model="gemini-embedding-2",
        chunks=[{"page": 2, "chunk_index": 0, "text": "Cramps are caused by prostaglandins."}],
    )

    # Simulate restart with a new MedicalVectorStore instance
    store2 = MedicalVectorStore(chroma_dir=chroma_dir, embeddings=_FakeEmbeddings())
    hits = store2.query("What causes cramps?", n_results=3)
    assert len(hits) == 1
    assert hits[0]["metadata"]["document_id"] == 10
    assert hits[0]["metadata"]["page"] == 2
    assert hits[0]["distance"] < 0.1

    # Deleting document removes its vectors
    store2.delete_document(10)
    assert store2.query("What causes cramps?", n_results=3) == []


def test_safety_rules_trigger_before_ai():
    assert check_emergency("I am soaking a pad every hour for 3 hours") == EMERGENCY_MESSAGE
    assert check_emergency("I fainted and feel dizzy") == EMERGENCY_MESSAGE
    assert check_emergency("Severe abdominal pain suddenly") == EMERGENCY_MESSAGE
    assert check_emergency("I might be pregnant with bleeding") == EMERGENCY_MESSAGE
    assert check_emergency("High fever after tampon use") == EMERGENCY_MESSAGE
    assert check_emergency("I want to hurt myself") == EMERGENCY_MESSAGE
    assert check_emergency("What is normal cycle length?") is None


def test_verify_citations_strips_invalid_and_rejects_uncited():
    kept = [
        {
            "label": "S1",
            "text": "Prostaglandins cause cramps.",
            "metadata": {
                "document_id": 1,
                "title": "NHS Pain",
                "publisher": "NHS",
                "source_url": "https://www.nhs.uk/symptoms/period-pain/",
                "page": 1,
            },
        }
    ]
    cleaned, sources, status = verify_citations(
        "Cramps come from prostaglandins [S1]. Ignore [S99].",
        kept,
    )
    assert status == "ok"
    assert "[S1]" in cleaned
    assert "[S99]" not in cleaned
    assert len(sources) == 1
    assert sources[0]["page"] == 1

    # Medical answer with zero valid citations is replaced
    fallback, fb_sources, fb_status = verify_citations("General answer without citations.", kept)
    assert fb_status == "insufficient"
    assert fallback == INSUFFICIENT_INFO_MESSAGE
    assert fb_sources == []


def test_out_of_scope_question_refused_and_emergency_short_circuits(tmp_path):
    store = MedicalVectorStore(chroma_dir=tmp_path / "chroma", embeddings=_FakeEmbeddings())
    store.upsert_chunks(
        document_id=1,
        title="NHS Pain",
        publisher="NHS",
        source_url="https://www.nhs.uk/symptoms/period-pain/",
        embedding_model="gemini-embedding-2",
        chunks=[{"page": 1, "chunk_index": 0, "text": "Cramps and prostaglandins."}],
    )
    settings = {
        "api_key": "fake",
        "chat_model": "gemini-3.8-flash",
        "embedding_model": "gemini-embedding-2",
        "dimensions": 4,
        "chroma_dir": tmp_path / "chroma",
        "max_distance": 0.45,
    }

    # Emergency short-circuits without calling Gemini
    em = answer_general_question("I fainted today", settings, vector_store=store, gen_client=None)
    assert em["status"] == "emergency"
    assert em["answer"] == EMERGENCY_MESSAGE

    # Out-of-scope question (orthogonal vector -> distance 1.0 > 0.45) is refused
    oos = answer_general_question("Who won the World Cup?", settings, vector_store=store, gen_client=None)
    assert oos["status"] == "insufficient"
    assert oos["answer"] == OUT_OF_DOMAIN_MESSAGE


def test_admin_retrieval_test_validation_and_missing_key(tmp_path):
    app = create_app(
        "testing",
        config_overrides={
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            "STORAGE_DIR": str(tmp_path),
            "CHROMA_DIR": str(tmp_path / "chroma"),
            "EMBEDDING_PROVIDER": "gemini",
            "GEMINI_API_KEY": "",
        },
    )
    with app.app_context():
        db.create_all()
        limiter.reset()
        admin = User(
            name="Admin",
            email="admin@example.com",
            password_hash=generate_password_hash("AdminPass123!"),
            role="admin",
            adult_confirmed_at=utc_now(),
        )
        db.session.add(admin)
        db.session.commit()
        client = app.test_client()
        tok = client.post(
            "/api/v1/auth/login",
            json={"email": "admin@example.com", "password": "AdminPass123!"},
        ).get_json()["access_token"]
        headers = {"Authorization": f"Bearer {tok}"}

        res = client.post("/api/v1/admin/retrieval-test", headers=headers, json={"question": "What is PCOS?"})
        assert res.status_code == 503
        assert "GEMINI_API_KEY" in res.get_json()["error"]["message"]

        db.session.remove()
        db.drop_all()
