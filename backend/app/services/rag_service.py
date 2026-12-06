"""High-level RAG orchestration service (ingestion indexing, reindex, Q&A)."""

import os
from pathlib import Path

from app.extensions import db
from app.models.document import KnowledgeDocument
from app.rag.chunk import chunk_pages
from app.rag.clean import clean_pages
from app.rag.embeddings import EmbeddingError, GeminiEmbeddings
from app.rag.extract import PdfExtractionError, extract_pdf_pages
from app.rag.generate import (
    INSUFFICIENT_INFO_MESSAGE,
    GenerationError,
    build_user_prompt,
    generate_grounded_answer,
    load_system_prompt,
    verify_citations,
)
from app.rag.personal_context import build_personal_context, is_records_question
from app.rag.retrieve import retrieve_relevant_chunks
from app.rag.safety import check_emergency
from app.rag.vector_store import MedicalVectorStore, VectorStoreError


def get_rag_settings(config: dict) -> dict:
    """Read RAG settings from Flask config / environment."""
    backend_dir = Path(__file__).resolve().parent.parent.parent
    chroma_rel = config.get("CHROMA_DIR") or os.getenv("CHROMA_DIR", "storage/chroma")
    chroma_path = Path(chroma_rel)
    if not chroma_path.is_absolute():
        chroma_path = backend_dir / chroma_path

    return {
        "api_key": (config.get("GEMINI_API_KEY") or os.getenv("GEMINI_API_KEY", "")).strip(),
        "chat_model": config.get("GEMINI_CHAT_MODEL") or os.getenv("GEMINI_CHAT_MODEL", "gemini-3.8-flash"),
        "embedding_model": config.get("GEMINI_EMBEDDING_MODEL")
        or os.getenv("GEMINI_EMBEDDING_MODEL", "gemini-embedding-2"),
        "dimensions": int(
            config.get("EMBEDDING_DIMENSIONS") or os.getenv("EMBEDDING_DIMENSIONS", "768")
        ),
        "chroma_dir": chroma_path,
        "max_distance": float(
            config.get("RAG_MAX_DISTANCE") or os.getenv("RAG_MAX_DISTANCE", "0.45")
        ),
    }


def build_vector_store(settings: dict, embeddings=None) -> MedicalVectorStore:
    """Construct MedicalVectorStore with GeminiEmbeddings."""
    emb = embeddings or GeminiEmbeddings(
        api_key=settings["api_key"],
        model=settings["embedding_model"],
        dimensions=settings["dimensions"],
    )
    return MedicalVectorStore(chroma_dir=settings["chroma_dir"], embeddings=emb)


def index_document_chunks(
    doc: KnowledgeDocument,
    chunks: list[dict],
    settings: dict,
    vector_store: MedicalVectorStore | None = None,
) -> None:
    """Embed and upsert document chunks into ChromaDB, updating document status."""
    try:
        store = vector_store or build_vector_store(settings)
        store.upsert_chunks(
            document_id=doc.id,
            title=doc.title,
            publisher=doc.publisher,
            source_url=doc.source_url,
            embedding_model=settings["embedding_model"],
            chunks=chunks,
        )
        doc.status = "ready"
        doc.error_message = None
    except (EmbeddingError, VectorStoreError) as exc:
        doc.status = "failed"
        doc.error_message = str(exc)[:500]
    db.session.commit()


def reindex_document(
    doc: KnowledgeDocument,
    uploads_dir: Path,
    settings: dict,
    vector_store: MedicalVectorStore | None = None,
) -> KnowledgeDocument:
    """Re-extract, clean, chunk, delete old vectors, and re-embed a document."""
    pdf_path = uploads_dir / doc.stored_name
    if not pdf_path.exists():
        doc.status = "failed"
        doc.error_message = "Stored PDF file is missing on disk."
        db.session.commit()
        return doc

    try:
        pages = extract_pdf_pages(pdf_path)
        cleaned = clean_pages(pages)
        chunks = chunk_pages(cleaned)
        doc.page_count = len(pages)
        doc.chunk_count = len(chunks)

        store = vector_store or build_vector_store(settings)
        store.delete_document(doc.id)
        store.upsert_chunks(
            document_id=doc.id,
            title=doc.title,
            publisher=doc.publisher,
            source_url=doc.source_url,
            embedding_model=settings["embedding_model"],
            chunks=chunks,
        )
        doc.status = "ready"
        doc.error_message = None
    except (PdfExtractionError, EmbeddingError, VectorStoreError) as exc:
        doc.status = "failed"
        doc.error_message = str(exc)[:500]

    db.session.commit()
    return doc


def answer_general_question(
    question: str,
    settings: dict,
    vector_store: MedicalVectorStore | None = None,
    gen_client=None,
) -> dict:
    """Run safety check -> retrieval -> distance filter -> Gemini -> citation check."""
    emergency = check_emergency(question)
    if emergency is not None:
        return {
            "status": "emergency",
            "answer": emergency,
            "sources": [],
            "retrieved": [],
        }

    store = vector_store or build_vector_store(settings)
    retrieval = retrieve_relevant_chunks(
        store,
        question,
        max_distance=settings["max_distance"],
    )
    kept = retrieval["kept"]
    candidates = retrieval["candidates"]

    if not kept:
        return {
            "status": "insufficient",
            "answer": INSUFFICIENT_INFO_MESSAGE,
            "sources": [],
            "retrieved": candidates,
        }

    system_prompt = load_system_prompt("en")
    user_prompt = build_user_prompt(kept_chunks=kept, question=question)
    raw_answer = generate_grounded_answer(
        api_key=settings["api_key"],
        model=settings["chat_model"],
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        client=gen_client,
    )
    verified_text, sources, status = verify_citations(raw_answer, kept)

    return {
        "status": status,
        "answer": verified_text,
        "sources": sources,
        "retrieved": candidates,
    }


def answer_personalized_question(
    user_id: int,
    question: str,
    settings: dict,
    chat_history: list[dict] | None = None,
    language: str = "en",
    vector_store: MedicalVectorStore | None = None,
    gen_client=None,
) -> dict:
    """Run safety check -> retrieval -> consent-gated personal context -> Gemini -> citation check."""
    emergency = check_emergency(question)
    if emergency is not None:
        return {
            "status": "emergency",
            "answer": emergency,
            "sources": [],
            "used_personal_context": False,
            "personal_categories": [],
        }

    personal_ctx = build_personal_context(user_id=user_id, question=question)
    store = vector_store or build_vector_store(settings)
    retrieval = retrieve_relevant_chunks(
        store,
        question,
        max_distance=settings["max_distance"],
    )
    kept = retrieval["kept"]

    allow_records_only = bool(
        not kept and personal_ctx["used_personal_context"] and is_records_question(question)
    )

    if not kept and not allow_records_only:
        return {
            "status": "insufficient",
            "answer": INSUFFICIENT_INFO_MESSAGE,
            "sources": [],
            "used_personal_context": False,
            "personal_categories": [],
        }

    system_prompt = load_system_prompt(language)
    user_prompt = build_user_prompt(
        kept_chunks=kept,
        question=question,
        user_records_text=personal_ctx["text"],
        chat_history=chat_history,
    )
    raw_answer = generate_grounded_answer(
        api_key=settings["api_key"],
        model=settings["chat_model"],
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        client=gen_client,
    )
    verified_text, sources, status = verify_citations(
        raw_answer,
        kept,
        allow_records_only=allow_records_only,
    )

    return {
        "status": status,
        "answer": verified_text,
        "sources": sources,
        "used_personal_context": personal_ctx["used_personal_context"] and status == "ok",
        "personal_categories": (
            personal_ctx["categories"]
            if (personal_ctx["used_personal_context"] and status == "ok")
            else []
        ),
        "_debug_prompt": user_prompt,
    }
