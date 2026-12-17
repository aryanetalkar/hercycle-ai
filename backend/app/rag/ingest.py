"""Document ingestion orchestrator (extract, clean, chunk, embed, store)."""

import hashlib
from pathlib import Path
import uuid

from werkzeug.datastructures import FileStorage

from app.extensions import db
from app.models.document import KnowledgeDocument
from app.rag.chunk import chunk_pages
from app.rag.clean import clean_pages
from app.rag.extract import PdfExtractionError, extract_pdf_pages
from app.services.rag_service import chunk_pages_for_settings, index_document_chunks

MAX_PDF_BYTES = 20 * 1024 * 1024  # 20 MB


class IngestValidationError(Exception):
    """Raised when an uploaded file fails validation or extraction."""

    def __init__(self, code: str, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


def ingest_pdf_upload(
    file_storage: FileStorage,
    title: str,
    publisher: str,
    source_url: str,
    publication_year: int | None,
    uploaded_by: int,
    uploads_dir: Path,
    rag_settings: dict | None = None,
    vector_store=None,
) -> tuple[KnowledgeDocument, list[dict]]:
    """Validate, store, extract, clean, chunk, and optionally embed/index a PDF."""
    if not file_storage or not file_storage.filename:
        raise IngestValidationError("MISSING_FILE", "Please select a PDF file to upload.")

    raw_bytes = file_storage.read()
    if len(raw_bytes) == 0:
        raise IngestValidationError("EMPTY_FILE", "Uploaded file is empty.")
    if len(raw_bytes) > MAX_PDF_BYTES:
        raise IngestValidationError("FILE_TOO_LARGE", "PDF exceeds the 20 MB size limit.", 413)
    if not raw_bytes.startswith(b"%PDF-"):
        raise IngestValidationError("INVALID_FILE_TYPE", "Only valid PDF files are accepted.")

    file_hash = hashlib.sha256(raw_bytes).hexdigest()
    existing = KnowledgeDocument.query.filter_by(file_hash=file_hash).first()
    if existing is not None:
        raise IngestValidationError(
            "DUPLICATE_DOCUMENT",
            "This PDF has already been uploaded.",
            409,
        )

    uploads_dir.mkdir(parents=True, exist_ok=True)
    stored_name = f"{uuid.uuid4().hex}.pdf"
    dest_path = uploads_dir / stored_name
    dest_path.write_bytes(raw_bytes)

    try:
        pages = extract_pdf_pages(dest_path)
        cleaned = clean_pages(pages)
        if rag_settings is not None:
            emb = vector_store.embeddings if vector_store is not None else None
            chunks = chunk_pages_for_settings(cleaned, rag_settings, embeddings=emb)
        else:
            chunks = chunk_pages(cleaned)
        if not chunks:
            raise PdfExtractionError("scanned PDF, no extractable text")
    except PdfExtractionError as exc:
        dest_path.unlink(missing_ok=True)
        raise IngestValidationError("EXTRACTION_FAILED", str(exc), 400) from exc
    except Exception as exc:
        dest_path.unlink(missing_ok=True)
        raise IngestValidationError("INGEST_FAILED", "Could not process PDF file.", 400) from exc

    doc = KnowledgeDocument(
        title=title.strip(),
        publisher=publisher.strip(),
        source_url=source_url.strip(),
        publication_year=publication_year,
        file_hash=file_hash,
        stored_name=stored_name,
        page_count=len(pages),
        chunk_count=len(chunks),
        status="processing",
        uploaded_by=uploaded_by,
    )
    db.session.add(doc)
    db.session.commit()

    if rag_settings is not None:
        index_document_chunks(doc, chunks, rag_settings, vector_store=vector_store)

    return doc, chunks[:5]
