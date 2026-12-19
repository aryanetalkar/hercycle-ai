"""Admin knowledge document upload, listing, reindexing, deletion, and retrieval test."""

from pathlib import Path

from flask import Blueprint, Response, current_app, jsonify, request
from flask_jwt_extended import get_current_user

from app.extensions import db
from app.models.document import KnowledgeDocument
from app.rag.embeddings import EmbeddingError
from app.rag.generate import GenerationError
from app.rag.ingest import IngestValidationError, ingest_pdf_upload
from app.rag.tidb_vector_store import TiDBVectorStore, VectorStoreError
from app.services.rag_service import (
    answer_general_question,
    get_rag_settings,
    reindex_document,
)
from app.utils.errors import error_response
from app.utils.permissions import admin_required

admin_bp = Blueprint("admin", __name__)


def _uploads_dir() -> Path:
    storage_root = Path(
        current_app.config.get(
            "STORAGE_DIR",
            Path(__file__).resolve().parent.parent.parent / "storage",
        )
    )
    return storage_root / "uploads"


@admin_bp.get("/documents")
@admin_required
def list_documents() -> tuple[Response, int]:
    """List uploaded medical knowledge documents."""
    docs = KnowledgeDocument.query.order_by(
        KnowledgeDocument.created_at.desc()
    ).all()

    return jsonify({"items": [d.to_dict() for d in docs]}), 200


@admin_bp.post("/documents")
@admin_required
def upload_document() -> tuple[Response, int]:
    """Upload, validate, extract, clean, chunk, and index a medical reference PDF."""
    user = get_current_user()
    title = (request.form.get("title") or "").strip()
    publisher = (request.form.get("publisher") or "").strip()
    source_url = (request.form.get("source_url") or "").strip()
    year_raw = (request.form.get("publication_year") or "").strip()

    fields: dict[str, list[str]] = {}

    if not title or len(title) > 200:
        fields["title"] = ["Title is required (max 200 characters)."]

    if not publisher or len(publisher) > 150:
        fields["publisher"] = ["Publisher is required (max 150 characters)."]

    if (
        not source_url
        or not source_url.startswith(("http://", "https://"))
        or len(source_url) > 500
    ):
        fields["source_url"] = ["A valid http(s) source URL is required."]

    publication_year = None

    if year_raw:
        try:
            publication_year = int(year_raw)

            if not (1900 <= publication_year <= 2100):
                raise ValueError

        except ValueError:
            fields["publication_year"] = ["Enter a valid 4-digit year."]

    if fields:
        return error_response(
            "VALIDATION_ERROR",
            "Please fix the highlighted fields.",
            400,
            fields=fields,
        )

    file_storage = request.files.get("file")
    settings = get_rag_settings(current_app.config)

    try:
        doc, preview = ingest_pdf_upload(
            file_storage=file_storage,
            title=title,
            publisher=publisher,
            source_url=source_url,
            publication_year=publication_year,
            uploaded_by=user.id,
            uploads_dir=_uploads_dir(),
            rag_settings=settings,
        )

    except IngestValidationError as exc:
        return error_response(exc.code, exc.message, exc.status_code)

    return jsonify(
        {
            "document": doc.to_dict(),
            "chunks_preview": preview,
        }
    ), 201


@admin_bp.post("/documents/<int:doc_id>/reindex")
@admin_required
def reindex_document_route(doc_id: int) -> tuple[Response, int]:
    """Re-extract, re-chunk, and re-embed a stored PDF document."""
    doc = db.session.get(KnowledgeDocument, doc_id)

    if doc is None:
        return error_response("NOT_FOUND", "Document not found.", 404)

    settings = get_rag_settings(current_app.config)

    updated = reindex_document(
        doc,
        _uploads_dir(),
        settings,
    )

    return jsonify({"document": updated.to_dict()}), 200


@admin_bp.delete("/documents/<int:doc_id>")
@admin_required
def delete_document(doc_id: int) -> tuple[Response, int]:
    """Delete a knowledge document, its stored PDF, and its TiDB vectors."""
    doc = db.session.get(KnowledgeDocument, doc_id)

    if doc is None:
        return error_response("NOT_FOUND", "Document not found.", 404)

    try:
        # Deletion does not need an embedding model or Gemini API key.
        vector_store = TiDBVectorStore(embeddings=None)
        vector_store.delete_document(doc.id)

    except VectorStoreError:
        current_app.logger.exception(
            "Could not delete TiDB vectors for document %s",
            doc.id,
        )
        return error_response(
            "VECTOR_DELETE_FAILED",
            "Could not delete the document's vectors. The document was not deleted.",
            503,
        )

    file_path = _uploads_dir() / doc.stored_name
    file_path.unlink(missing_ok=True)

    db.session.delete(doc)
    db.session.commit()

    return jsonify({"message": "Document deleted."}), 200


@admin_bp.post("/retrieval-test")
@admin_required
def retrieval_test() -> tuple[Response, int]:
    """Run a retrieval + cited generation test for admin evaluation."""
    payload = request.get_json(silent=True)

    if not isinstance(payload, dict):
        return error_response(
            "INVALID_JSON",
            "Request body must be valid JSON.",
            400,
        )

    question = (payload.get("question") or "").strip()

    if not question or len(question) > 1000:
        return error_response(
            "VALIDATION_ERROR",
            "Question must be between 1 and 1000 characters.",
            400,
            fields={
                "question": [
                    "Enter a question between 1 and 1000 characters."
                ]
            },
        )

    settings = get_rag_settings(current_app.config)

    try:
        result = answer_general_question(question, settings)

    except (EmbeddingError, VectorStoreError, GenerationError) as exc:
        return error_response(
            "RAG_UNAVAILABLE",
            str(exc),
            503,
        )

    return jsonify(result), 200