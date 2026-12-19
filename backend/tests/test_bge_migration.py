"""Tests for Phase C: BGE collection isolation, metadata validation,
legacy migration, and TiDB document deletion.
"""

import io
from pathlib import Path

import chromadb
from chromadb.config import Settings
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
import pytest
from werkzeug.security import generate_password_hash

from app import create_app
from app.extensions import db, limiter
from app.models.document import KnowledgeDocument
from app.models.user import User, utc_now
from app.rag.embeddings import (
    BGE_DEFAULT_MODEL,
    BGE_DEFAULT_REVISION,
    BgeEmbeddings,
)
from app.rag.vector_store import (
    BGE_COLLECTION_NAME,
    GEMINI_COLLECTION_NAME,
    MedicalVectorStore,
    VectorStoreError,
    get_collection_name,
)
from app.services.rag_service import get_rag_settings, migrate_sample_documents


class _FakeEmbedder:
    def __init__(self, dim: int = 768) -> None:
        self.dim = dim
        self.seen_doc_texts: list[str] = []

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        self.seen_doc_texts.extend(texts)
        return [[1.0] + [0.0] * (self.dim - 1) for _ in texts]

    def embed_query(self, text: str) -> list[float]:
        return [1.0] + [0.0] * (self.dim - 1)


def _make_sample_pdf(path: Path, text: str) -> None:
    writer = PdfWriter()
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
        {
            NameObject("/Font"): DictionaryObject(
                {NameObject("/F1"): font_ref}
            )
        }
    )

    stream = DecodedStreamObject()
    stream.set_data(
        f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode("latin-1")
    )

    page[NameObject("/Contents")] = writer._add_object(stream)

    buf = io.BytesIO()
    writer.write(buf)
    path.write_bytes(buf.getvalue())


def test_collection_isolation_and_rollback_routing(tmp_path):
    chroma_dir = tmp_path / "chroma"

    gemini_emb = _FakeEmbedder()
    bge_emb = _FakeEmbedder()

    # Populate legacy Gemini collection.
    gemini_store = MedicalVectorStore(
        chroma_dir=chroma_dir,
        embeddings=gemini_emb,
        collection_name=GEMINI_COLLECTION_NAME,
        embedding_provider="gemini",
        embedding_model="gemini-embedding-2",
        model_revision="none",
        embedding_dimensions=768,
    )

    gemini_store.upsert_chunks(
        document_id=1,
        title="Legacy Doc",
        publisher="NHS",
        source_url="https://www.nhs.uk/conditions/periods/",
        embedding_model="gemini-embedding-2",
        chunks=[
            {
                "page": 1,
                "chunk_index": 0,
                "text": "Legacy Gemini text.",
            }
        ],
    )

    assert gemini_emb.seen_doc_texts[0].startswith(
        "title: Legacy Doc | text: "
    )

    # Create BGE collection alongside it.
    bge_store = MedicalVectorStore(
        chroma_dir=chroma_dir,
        embeddings=bge_emb,
        collection_name=BGE_COLLECTION_NAME,
        embedding_provider="bge",
        embedding_model=BGE_DEFAULT_MODEL,
        model_revision=BGE_DEFAULT_REVISION,
        embedding_dimensions=768,
    )

    bge_store.upsert_chunks(
        document_id=2,
        title="BGE Doc",
        publisher="WHO",
        source_url="https://www.who.int/",
        embedding_model=BGE_DEFAULT_MODEL,
        chunks=[
            {
                "page": 1,
                "chunk_index": 0,
                "text": "BGE raw passage text.",
            }
        ],
        publication_year=2025,
    )

    assert bge_emb.seen_doc_texts[0] == "BGE raw passage text."

    # Verify both legacy collections remain isolated.
    assert gemini_store._collection.count() == 1
    assert bge_store._collection.count() == 1

    # Verify legacy rollback configuration.
    assert get_collection_name("gemini") == GEMINI_COLLECTION_NAME
    assert get_collection_name("bge") == BGE_COLLECTION_NAME

    rb_settings = get_rag_settings(
        {
            "EMBEDDING_PROVIDER": "gemini",
            "CHROMA_DIR": str(chroma_dir),
        }
    )

    # TiDB uses provider-specific collection names.
    assert rb_settings["collection_name"] == "gemini_gemini_embedding_2"


def test_collection_metadata_mismatch_refused(tmp_path):
    chroma_dir = tmp_path / "chroma"
    emb = _FakeEmbedder()

    MedicalVectorStore(
        chroma_dir=chroma_dir,
        embeddings=emb,
        collection_name=BGE_COLLECTION_NAME,
        embedding_provider="bge",
        embedding_model=BGE_DEFAULT_MODEL,
        model_revision=BGE_DEFAULT_REVISION,
        embedding_dimensions=768,
    )

    with pytest.raises(
        VectorStoreError,
        match="Refusing to mix different embedding spaces",
    ):
        MedicalVectorStore(
            chroma_dir=chroma_dir,
            embeddings=emb,
            collection_name=BGE_COLLECTION_NAME,
            embedding_provider="bge",
            embedding_model=BGE_DEFAULT_MODEL,
            model_revision="wrong-revision-hash",
            embedding_dimensions=768,
        )


def test_sample_migration_idempotent_and_preserves_metadata(tmp_path):
    app = create_app(
        "testing",
        config_overrides={
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            "STORAGE_DIR": str(tmp_path),
            "CHROMA_DIR": str(tmp_path / "chroma"),
            "EMBEDDING_PROVIDER": "bge",
            "BGE_OFFLINE_ONLY": "true",
        },
    )

    uploads_dir = tmp_path / "uploads"
    uploads_dir.mkdir(parents=True, exist_ok=True)

    _make_sample_pdf(
        uploads_dir / "sample1.pdf",
        (
            "Menstrual health education overview with enough text "
            "for extraction and BGE chunking."
        ),
    )

    with app.app_context():
        db.create_all()

        doc = KnowledgeDocument(
            title="Sample Menstrual Guide",
            publisher="NHS",
            source_url="https://www.nhs.uk/conditions/periods/",
            publication_year=2025,
            file_hash="a" * 64,
            stored_name="sample1.pdf",
            page_count=1,
            chunk_count=1,
            status="ready",
        )

        db.session.add(doc)
        db.session.commit()

        settings = get_rag_settings(app.config)

        bge_emb = BgeEmbeddings(offline_only=True)

        store = MedicalVectorStore(
            chroma_dir=tmp_path / "chroma",
            embeddings=bge_emb,
            collection_name=BGE_COLLECTION_NAME,
            embedding_provider="bge",
            embedding_model=BGE_DEFAULT_MODEL,
            model_revision=BGE_DEFAULT_REVISION,
            embedding_dimensions=768,
        )

        # First migration.
        res1 = migrate_sample_documents(
            [doc.id],
            uploads_dir,
            settings,
            vector_store=store,
        )

        assert len(res1["migrated"]) == 1
        assert res1["failed"] == []

        count_after_first = store._collection.count()
        assert count_after_first >= 1

        # Second migration must not create duplicates.
        res2 = migrate_sample_documents(
            [doc.id],
            uploads_dir,
            settings,
            vector_store=store,
        )

        assert len(res2["migrated"]) == 1
        assert store._collection.count() == count_after_first

        stored_meta = store._collection.get(
            include=["metadatas"]
        )["metadatas"][0]

        assert stored_meta["document_id"] == doc.id
        assert stored_meta["title"] == "Sample Menstrual Guide"
        assert stored_meta["publisher"] == "NHS"
        assert stored_meta["publication_year"] == 2025
        assert stored_meta["page"] == 1
        assert stored_meta["embedding_provider"] == "bge"

        db.session.remove()
        db.drop_all()


def test_legacy_empty_gemini_collection_compatible_and_unmodified(tmp_path):
    chroma_dir = tmp_path / "chroma"

    # Pre-create a legacy empty collection.
    raw_client = chromadb.PersistentClient(
        path=str(chroma_dir),
        settings=Settings(anonymized_telemetry=False),
    )

    raw_client.get_or_create_collection(
        name=GEMINI_COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
    )

    emb = _FakeEmbedder()

    store = MedicalVectorStore(
        chroma_dir=chroma_dir,
        embeddings=emb,
        collection_name=GEMINI_COLLECTION_NAME,
        embedding_provider="gemini",
        embedding_model="gemini-embedding-2",
        model_revision="none",
        embedding_dimensions=768,
    )

    assert store._collection.count() == 0
    assert store._collection.metadata == {"hnsw:space": "cosine"}
    assert store.query("menstrual cycle", n_results=3) == []


def test_delete_document_removes_vectors_from_tidb(
    monkeypatch,
    tmp_path,
):
    """Verify admin deletion calls the TiDB vector store."""

    from app.routes import admin as admin_routes

    deleted_document_ids = []

    class FakeTiDBVectorStore:
        def delete_document(self, document_id):
            deleted_document_ids.append(document_id)
            return 2

    # Mock the TiDB store constructor used by the current admin route.
    monkeypatch.setattr(
        admin_routes,
        "TiDBVectorStore",
        lambda embeddings=None: FakeTiDBVectorStore(),
    )

    app = create_app(
        "testing",
        config_overrides={
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            "STORAGE_DIR": str(tmp_path),
        },
    )

    with app.app_context():
        db.create_all()
        limiter.reset()

        admin = User(
            name="Admin",
            email="admin.del@example.com",
            password_hash=generate_password_hash("AdminPass123!"),
            role="admin",
            adult_confirmed_at=utc_now(),
        )

        db.session.add(admin)
        db.session.flush()

        doc = KnowledgeDocument(
            title="TiDB Deletion Test",
            publisher="WHO",
            source_url="https://www.who.int/",
            file_hash="b" * 64,
            stored_name="tidb-test.pdf",
            page_count=1,
            chunk_count=2,
            status="ready",
            uploaded_by=admin.id,
        )

        db.session.add(doc)
        db.session.commit()

        document_id = doc.id

        client = app.test_client()

        login = client.post(
            "/api/v1/auth/login",
            json={
                "email": "admin.del@example.com",
                "password": "AdminPass123!",
            },
        )

        assert login.status_code == 200

        token = login.get_json()["access_token"]

        response = client.delete(
            f"/api/v1/admin/documents/{document_id}",
            headers={
                "Authorization": f"Bearer {token}",
            },
        )

        assert response.status_code == 200
        assert deleted_document_ids == [document_id]

        # Verify document metadata was also deleted.
        assert db.session.get(
            KnowledgeDocument,
            document_id,
        ) is None

        db.session.remove()
        db.drop_all()