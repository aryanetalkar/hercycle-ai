"""Tests for Phase D: large PDF batch ingestion, retries, resumption, and verification."""

import io
import time

from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
import pytest
from werkzeug.security import generate_password_hash

from app import create_app
from app.extensions import db, limiter
from app.models import HealthJournal, KnowledgeDocument, User
from app.models.user import utc_now
from app.rag.embeddings import BgeEmbeddings
from app.rag.vector_store import BGE_COLLECTION_NAME, MedicalVectorStore
from app.services.rag_service import (
    build_vector_store,
    get_rag_settings,
    reindex_document,
)


def _build_large_pdf_bytes(num_pages: int = 20) -> bytes:
    """Generate a multi-page PDF with ~700+ tokens per page for batching tests."""
    writer = PdfWriter()
    sentence = (
        "Menstrual health education covers cycle phases, period pain management, "
        "iron nutrition, and seeking clinical care for severe symptoms. "
    )
    paragraph = sentence * 12

    for p_idx in range(1, num_pages + 1):
        page = writer.add_blank_page(width=612, height=792)
        font_dict = DictionaryObject(
            {
                NameObject("/Type"): NameObject("/Font"),
                NameObject("/Subtype"): NameObject("/Type1"),
                NameObject("/BaseFont"): NameObject("/Helvetica"),
            }
        )
        font_ref = writer._add_object(font_dict)
        page[NameObject("/Resources")] = DictionaryObject(
            {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font_ref})}
        )

        ops = []
        y = 740

        for b_idx in range(3):
            line = f"Page {p_idx} section {b_idx + 1}: {paragraph}"
            safe = line.replace("(", "\\(").replace(")", "\\)")
            ops.append(f"BT /F1 9 Tf 40 {y} Td ({safe}) Tj ET")
            y -= 80

        stream = DecodedStreamObject()
        stream.set_data("\n".join(ops).encode("latin-1"))
        page[NameObject("/Contents")] = writer._add_object(stream)

    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


@pytest.fixture()
def bge_app(tmp_path, monkeypatch):
    """Create an isolated test app and use the dedicated TiDB test database."""

    # Never allow this test to write into the development database.
    monkeypatch.setenv("TIDB_DATABASE", "hercycle_test")

    app = create_app(
        "testing",
        config_overrides={
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            "STORAGE_DIR": str(tmp_path),
            "CHROMA_DIR": str(tmp_path / "chroma"),
            "EMBEDDING_PROVIDER": "bge",
            "BGE_OFFLINE_ONLY": "true",
            "INGEST_BATCH_SIZE": "16",
            "INGEST_MAX_RETRIES": "2",
        },
    )

    with app.app_context():
        db.create_all()
        limiter.reset()

        admin = User(
            name="Admin",
            email="admin.d@example.com",
            password_hash=generate_password_hash("AdminPass123!"),
            role="admin",
            adult_confirmed_at=utc_now(),
        )

        db.session.add(admin)
        db.session.flush()

        db.session.add(
            HealthJournal(
                user_id=admin.id,
                entry_date=utc_now().date(),
                title="Private",
                content="PRIVATE_USER_HEALTH_RECORD_SECRET",
            )
        )

        db.session.commit()

        client = app.test_client()
        tok = client.post(
            "/api/v1/auth/login",
            json={
                "email": "admin.d@example.com",
                "password": "AdminPass123!",
            },
        ).get_json()["access_token"]

        yield app, client, {"Authorization": f"Bearer {tok}"}, tmp_path

        db.session.remove()
        db.drop_all()


def test_large_pdf_batched_bge_ingestion_and_verification(bge_app):
    app, client, headers, tmp_path = bge_app
    pdf_bytes = _build_large_pdf_bytes(num_pages=20)

    t0 = time.perf_counter()

    res = client.post(
        "/api/v1/admin/documents",
        headers=headers,
        data={
            "title": "Large Menstrual Health Manual",
            "publisher": "WHO",
            "source_url": "https://www.who.int/",
            "publication_year": "2025",
            "file": (io.BytesIO(pdf_bytes), "large_manual.pdf"),
        },
        content_type="multipart/form-data",
    )

    elapsed = time.perf_counter() - t0

    assert res.status_code == 201

    doc = res.get_json()["document"]

    assert doc["status"] == "ready"
    assert doc["page_count"] == 20
    assert doc["chunk_count"] >= 40
    assert elapsed >= 0

    # Build the same provider-scoped TiDB store used by actual ingestion.
    settings = get_rag_settings(app.config)

    bge = BgeEmbeddings(
        model_name=settings["embedding_model"],
        revision=settings["model_revision"],
        device=settings["bge_device"],
        offline_only=True,
    )

    store = build_vector_store(settings, embeddings=bge)

    # Verify that every expected chunk exists in the test database.
    stored_count = store._count_document_chunks(doc["id"])

    assert stored_count == doc["chunk_count"]

    # Duplicate rejected.
    dup = client.post(
        "/api/v1/admin/documents",
        headers=headers,
        data={
            "title": "Duplicate Large Manual",
            "publisher": "WHO",
            "source_url": "https://www.who.int/",
            "file": (io.BytesIO(pdf_bytes), "dup.pdf"),
        },
        content_type="multipart/form-data",
    )

    assert dup.status_code == 409

    # Clean up this test document's vectors from hercycle_test.
    store.delete_document(doc["id"])


def test_transient_retry_and_partial_failure_resumption(bge_app, tmp_path):
    app, _, _, _ = bge_app
    settings = get_rag_settings(app.config)
    bge = BgeEmbeddings(offline_only=True)

    # 1. Transient failure on first attempt succeeds on retry.
    class FlakyEmbedder:
        def __init__(self) -> None:
            self.calls = 0

        def embed_documents(self, texts: list[str]) -> list[list[float]]:
            self.calls += 1

            if self.calls == 1:
                raise RuntimeError("Temporary hiccup")

            return bge.embed_documents(texts)

        def embed_query(self, text: str) -> list[float]:
            return bge.embed_query(text)

    flaky_store = MedicalVectorStore(
        chroma_dir=tmp_path / "chroma_retry",
        embeddings=FlakyEmbedder(),
        collection_name=BGE_COLLECTION_NAME,
        embedding_provider="bge",
        embedding_model=settings["embedding_model"],
        model_revision=settings["model_revision"],
        embedding_dimensions=768,
    )

    stats = flaky_store.upsert_chunks_batched(
        document_id=1,
        title="Retry Doc",
        publisher="NHS",
        source_url="https://www.nhs.uk/",
        embedding_model=settings["embedding_model"],
        chunks=[
            {"page": 1, "chunk_index": i, "text": f"Chunk {i} text."}
            for i in range(5)
        ],
        batch_size=5,
        max_retries=1,
    )

    assert stats["verified"] is True
    assert stats["stored_chunks"] == 5

    # 2. Mid-way partial failure -> failed status, then reindex resumes.
    uploads_dir = tmp_path / "uploads"
    uploads_dir.mkdir(parents=True, exist_ok=True)

    pdf_bytes = _build_large_pdf_bytes(num_pages=6)
    (uploads_dir / "partial.pdf").write_bytes(pdf_bytes)

    doc = KnowledgeDocument(
        title="Partial Doc",
        publisher="NHS",
        source_url="https://www.nhs.uk/",
        file_hash="c" * 64,
        stored_name="partial.pdf",
        status="processing",
    )

    db.session.add(doc)
    db.session.commit()

    class FailSecondBatchEmbedder:
        def __init__(self) -> None:
            self.batch_calls = 0

        def embed_documents(self, texts: list[str]) -> list[list[float]]:
            self.batch_calls += 1

            if self.batch_calls >= 2:
                raise RuntimeError("Simulated mid-way failure")

            return bge.embed_documents(texts)

        def embed_query(self, text: str) -> list[float]:
            return bge.embed_query(text)

    partial_store = MedicalVectorStore(
        chroma_dir=tmp_path / "chroma_resume",
        embeddings=FailSecondBatchEmbedder(),
        collection_name=BGE_COLLECTION_NAME,
        embedding_provider="bge",
        embedding_model=settings["embedding_model"],
        model_revision=settings["model_revision"],
        embedding_dimensions=768,
    )

    failed_doc = reindex_document(
        doc,
        uploads_dir,
        {**settings, "ingest_batch_size": 4, "ingest_max_retries": 0},
        vector_store=partial_store,
    )

    assert failed_doc.status == "failed"
    assert "Indexed 4/" in (failed_doc.error_message or "")
    assert partial_store._collection.count() == 4

    # Resume with a healthy embedder.
    class TrackingHealthyEmbedder:
        def __init__(self) -> None:
            self.embedded_count = 0

        def embed_documents(self, texts: list[str]) -> list[list[float]]:
            self.embedded_count += len(texts)
            return bge.embed_documents(texts)

        def embed_query(self, text: str) -> list[float]:
            return bge.embed_query(text)

    tracker = TrackingHealthyEmbedder()

    resume_store = MedicalVectorStore(
        chroma_dir=tmp_path / "chroma_resume",
        embeddings=tracker,
        collection_name=BGE_COLLECTION_NAME,
        embedding_provider="bge",
        embedding_model=settings["embedding_model"],
        model_revision=settings["model_revision"],
        embedding_dimensions=768,
    )

    resume_store.embeddings._model = (
        bge._model if hasattr(bge, "_model") else None
    )

    resumed_doc = reindex_document(
        failed_doc,
        uploads_dir,
        {**settings, "ingest_batch_size": 4, "ingest_max_retries": 1},
        vector_store=MedicalVectorStore(
            chroma_dir=tmp_path / "chroma_resume",
            embeddings=bge,
            collection_name=BGE_COLLECTION_NAME,
            embedding_provider="bge",
            embedding_model=settings["embedding_model"],
            model_revision=settings["model_revision"],
            embedding_dimensions=768,
        ),
    )

    assert resumed_doc.status == "ready"
    assert resumed_doc.error_message is None
    assert resume_store._collection.count() == resumed_doc.chunk_count