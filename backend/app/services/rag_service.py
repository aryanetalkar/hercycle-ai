"""High-level RAG orchestration service (ingestion indexing, reindex, migration, Q&A)."""

import os
from pathlib import Path

from app.extensions import db
from app.models.document import KnowledgeDocument
from app.rag.chunk import chunk_pages, chunk_pages_by_tokens
from app.rag.clean import clean_pages
from app.rag.embeddings import (
    BGE_DEFAULT_MODEL,
    BGE_DEFAULT_REVISION,
    BGE_DIMENSIONS,
    BGE_MAX_TOKENS,
    BgeEmbeddings,
    EmbeddingError,
    GeminiEmbeddings,
)
from app.rag.extract import PdfExtractionError, extract_pdf_pages
from app.rag.generate import (
    INSUFFICIENT_INFO_MESSAGE,
    OUT_OF_DOMAIN_MESSAGE,
    GenerationError,
    build_user_prompt,
    generate_grounded_answer,
    load_system_prompt,
    verify_citations,
)
from app.rag.domain import (
    is_contextual_hercycle_followup,
    is_hercycle_question,
)
from app.rag.personal_context import build_personal_context, is_records_question
from app.rag.retrieve import retrieve_relevant_chunks
from app.rag.safety import check_emergency
from app.rag.vector_store import MedicalVectorStore, VectorStoreError, get_collection_name


def get_rag_settings(config: dict) -> dict:
    """Read RAG settings from Flask config / environment."""
    backend_dir = Path(__file__).resolve().parent.parent.parent
    chroma_rel = config.get("CHROMA_DIR") or os.getenv("CHROMA_DIR", "storage/chroma")
    chroma_path = Path(chroma_rel)
    if not chroma_path.is_absolute():
        chroma_path = backend_dir / chroma_path

    provider = (
        config.get("EMBEDDING_PROVIDER") or os.getenv("EMBEDDING_PROVIDER", "bge")
    ).strip().lower()
    if provider not in ("bge", "gemini"):
        raise VectorStoreError(
            f"Invalid EMBEDDING_PROVIDER '{provider}'. Expected 'bge' or 'gemini'."
        )

    bge_model = config.get("BGE_MODEL_NAME") or os.getenv("BGE_MODEL_NAME", BGE_DEFAULT_MODEL)
    bge_revision = config.get("BGE_MODEL_REVISION") or os.getenv(
        "BGE_MODEL_REVISION", BGE_DEFAULT_REVISION
    )
    bge_device = config.get("BGE_DEVICE") or os.getenv("BGE_DEVICE", "cpu")
    bge_offline = (
        str(config.get("BGE_OFFLINE_ONLY") or os.getenv("BGE_OFFLINE_ONLY", "false"))
        .strip()
        .lower()
        == "true"
    )

    gemini_emb_model = config.get("GEMINI_EMBEDDING_MODEL") or os.getenv(
        "GEMINI_EMBEDDING_MODEL", "gemini-embedding-2"
    )
    active_emb_model = bge_model if provider == "bge" else gemini_emb_model
    active_revision = bge_revision if provider == "bge" else "none"
    dimensions = int(
        config.get("EMBEDDING_DIMENSIONS")
        or os.getenv("EMBEDDING_DIMENSIONS", str(BGE_DIMENSIONS))
    )

    return {
        "embedding_provider": provider,
        "api_key": (config.get("GEMINI_API_KEY") or os.getenv("GEMINI_API_KEY", "")).strip(),
        "chat_model": config.get("GEMINI_CHAT_MODEL")
        or os.getenv("GEMINI_CHAT_MODEL", "gemini-3.8-flash"),
        "llm_provider": (config.get("LLM_PROVIDER") or os.getenv("LLM_PROVIDER", "gemini")).strip().lower(),
        "groq_api_key": (config.get("GROQ_API_KEY") or os.getenv("GROQ_API_KEY", "")).strip(),
        "groq_chat_model": config.get("GROQ_CHAT_MODEL") or os.getenv("GROQ_CHAT_MODEL", "openai/gpt-oss-20b"),
        "embedding_model": active_emb_model,
        "model_revision": active_revision,
        "bge_device": bge_device,
        "bge_offline_only": bge_offline,
        "dimensions": dimensions,
        "collection_name": get_collection_name(provider, active_emb_model),
        "chroma_dir": chroma_path,
        "max_distance": float(
            config.get("RAG_MAX_DISTANCE") or os.getenv("RAG_MAX_DISTANCE", "0.35")
        ),
        "top_k": int(config.get("RAG_TOP_K") or os.getenv("RAG_TOP_K", "6")),
        "max_keep": int(config.get("RAG_MAX_KEEP") or os.getenv("RAG_MAX_KEEP", "4")),
        "ingest_batch_size": int(
            config.get("INGEST_BATCH_SIZE") or os.getenv("INGEST_BATCH_SIZE", "32")
        ),
        "ingest_max_retries": int(
            config.get("INGEST_MAX_RETRIES") or os.getenv("INGEST_MAX_RETRIES", "2")
        ),
    }


def build_embeddings(settings: dict):
    """Instantiate the configured embeddings provider."""
    if settings["embedding_provider"] == "bge":
        return BgeEmbeddings(
            model_name=settings["embedding_model"],
            revision=settings["model_revision"],
            device=settings["bge_device"],
            offline_only=settings["bge_offline_only"],
        )
    return GeminiEmbeddings(
        api_key=settings["api_key"],
        model=settings["embedding_model"],
        dimensions=settings["dimensions"],
    )


def build_vector_store(settings: dict, embeddings=None) -> MedicalVectorStore:
    """Construct provider-scoped MedicalVectorStore with metadata validation."""
    emb = embeddings or build_embeddings(settings)
    return MedicalVectorStore(
        chroma_dir=settings["chroma_dir"],
        embeddings=emb,
        collection_name=settings["collection_name"],
        embedding_provider=settings["embedding_provider"],
        embedding_model=settings["embedding_model"],
        model_revision=settings["model_revision"],
        embedding_dimensions=settings["dimensions"],
    )


def chunk_pages_for_settings(pages: list[dict], settings: dict, embeddings=None) -> list[dict]:
    """Chunk pages using BGE's tokenizer (350 tokens, 50 overlap) or char splitter for Gemini."""
    if settings["embedding_provider"] == "bge":
        emb = embeddings if isinstance(embeddings, BgeEmbeddings) else build_embeddings(settings)
        return chunk_pages_by_tokens(
            pages,
            tokenizer=emb.tokenizer,
            target_tokens=350,
            overlap_tokens=50,
            max_tokens=BGE_MAX_TOKENS,
        )
    return chunk_pages(pages)


def index_document_chunks(
    doc: KnowledgeDocument,
    chunks: list[dict],
    settings: dict,
    vector_store: MedicalVectorStore | None = None,
) -> dict:
    """Embed and upsert document chunks in batches, verifying storage before marking ready."""
    stats = {
        "total_chunks": len(chunks),
        "stored_chunks": 0,
        "skipped_existing": 0,
        "failed_chunks": len(chunks),
        "batches_processed": 0,
        "verified": False,
        "embedding_model": settings["embedding_model"],
    }
    try:
        store = vector_store or build_vector_store(settings)
        batch_stats = store.upsert_chunks_batched(
            document_id=doc.id,
            title=doc.title,
            publisher=doc.publisher,
            source_url=doc.source_url,
            embedding_model=settings["embedding_model"],
            chunks=chunks,
            publication_year=doc.publication_year,
            batch_size=settings["ingest_batch_size"],
            max_retries=settings["ingest_max_retries"],
            resume=True,
        )
        stats.update(batch_stats)
        doc.status = "ready"
        doc.error_message = None
    except (EmbeddingError, VectorStoreError) as exc:
        doc.status = "failed"
        doc.error_message = str(exc)[:500]
    db.session.commit()
    return stats


def reindex_document(
    doc: KnowledgeDocument,
    uploads_dir: Path,
    settings: dict,
    vector_store: MedicalVectorStore | None = None,
) -> KnowledgeDocument:
    """Re-extract, clean, chunk, and resume or re-embed a document."""
    pdf_path = uploads_dir / doc.stored_name
    if not pdf_path.exists():
        doc.status = "failed"
        doc.error_message = "Stored PDF file is missing on disk."
        db.session.commit()
        return doc

    was_failed = doc.status == "failed"
    try:
        store = vector_store or build_vector_store(settings)
        pages = extract_pdf_pages(pdf_path)
        cleaned = clean_pages(pages)
        chunks = chunk_pages_for_settings(cleaned, settings, embeddings=store.embeddings)
        doc.page_count = len(pages)
        doc.chunk_count = len(chunks)

        if not was_failed:
            store.delete_document(doc.id)

        store.upsert_chunks_batched(
            document_id=doc.id,
            title=doc.title,
            publisher=doc.publisher,
            source_url=doc.source_url,
            embedding_model=settings["embedding_model"],
            chunks=chunks,
            publication_year=doc.publication_year,
            batch_size=settings["ingest_batch_size"],
            max_retries=settings["ingest_max_retries"],
            resume=was_failed,
        )
        doc.status = "ready"
        doc.error_message = None
    except (PdfExtractionError, EmbeddingError, VectorStoreError) as exc:
        doc.status = "failed"
        doc.error_message = str(exc)[:500]

    db.session.commit()
    return doc


def migrate_sample_documents(
    doc_ids: list[int],
    uploads_dir: Path,
    settings: dict,
    vector_store: MedicalVectorStore | None = None,
) -> dict:
    """Safely re-embed a limited sample of documents from original PDFs into the target collection."""
    store = vector_store or build_vector_store(settings)
    migrated: list[dict] = []
    failed: list[dict] = []

    for doc_id in doc_ids:
        doc = db.session.get(KnowledgeDocument, doc_id)
        if doc is None:
            failed.append({"document_id": doc_id, "error": "Document not found."})
            continue

        pdf_path = uploads_dir / doc.stored_name
        if not pdf_path.exists():
            failed.append({"document_id": doc_id, "error": "Original PDF missing on disk."})
            continue

        try:
            pages = extract_pdf_pages(pdf_path)
            cleaned = clean_pages(pages)
            chunks = chunk_pages_for_settings(cleaned, settings, embeddings=store.embeddings)
            count = store.upsert_chunks(
                document_id=doc.id,
                title=doc.title,
                publisher=doc.publisher,
                source_url=doc.source_url,
                embedding_model=settings["embedding_model"],
                chunks=chunks,
                publication_year=doc.publication_year,
            )
            migrated.append(
                {
                    "document_id": doc.id,
                    "title": doc.title,
                    "chunks_indexed": count,
                    "collection": store.collection_name,
                }
            )
        except (PdfExtractionError, EmbeddingError, VectorStoreError) as exc:
            failed.append({"document_id": doc.id, "error": str(exc)})

    return {"migrated": migrated, "failed": failed}


def answer_general_question(
    question: str,
    settings: dict,
    vector_store: MedicalVectorStore | None = None,
    gen_client=None,
) -> dict:
    """Run safety check -> retrieval -> distance filter -> configured LLM -> citation check."""
    emergency = check_emergency(question)
    if emergency is not None:
        return {
            "status": "emergency",
            "answer": emergency,
            "sources": [],
            "retrieved": [],
        }

    # Reject unrelated questions before accessing the medical knowledge base.
    if not is_hercycle_question(question):
        return {
            "status": "insufficient",
            "answer": OUT_OF_DOMAIN_MESSAGE,
            "sources": [],
            "retrieved": [],
        }

    store = vector_store or build_vector_store(settings)
    retrieval = retrieve_relevant_chunks(
        store,
        question,
        max_distance=settings["max_distance"],
        top_k=settings.get("top_k", 6),
        max_keep=settings.get("max_keep", 4),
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
    llm_provider = settings.get("llm_provider", "gemini")

    if llm_provider == "groq":
        raw_answer = generate_grounded_answer(
            api_key=settings["api_key"],
            model=settings["groq_chat_model"],
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            client=gen_client,
            provider="groq",
            groq_api_key=settings.get("groq_api_key", ""),
        )
    else:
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
    """Run safety check -> retrieval -> consent-gated personal context -> configured LLM -> citation check."""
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

    # Allow direct menstrual-health questions and clear follow-ups to the
    # immediately preceding HerCycle-domain user question.
    is_domain_question = (
        is_hercycle_question(question)
        or is_contextual_hercycle_followup(question, chat_history)
    )
    is_allowed_records_question = (
        personal_ctx["used_personal_context"] and is_records_question(question)
    )
    if not is_domain_question and not is_allowed_records_question:
        return {
            "status": "insufficient",
            "answer": OUT_OF_DOMAIN_MESSAGE,
            "sources": [],
            "used_personal_context": False,
            "personal_categories": [],
        }

    store = vector_store or build_vector_store(settings)

    # Add the previous HerCycle question to retrieval so pronouns like "it"
    # have enough context. The original question remains in the answer prompt.
    retrieval_question = question
    if is_domain_question and not is_hercycle_question(question) and chat_history:
        for message in reversed(chat_history):
            if (
                isinstance(message, dict)
                and message.get("role") == "user"
                and is_hercycle_question(message.get("content", ""))
            ):
                retrieval_question = (
                    f"{message['content']}\\nFollow-up question: {question}"
                )
                break

    retrieval = retrieve_relevant_chunks(
        store,
        retrieval_question,
        max_distance=settings["max_distance"],
        top_k=settings.get("top_k", 6),
        max_keep=settings.get("max_keep", 4),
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
    llm_provider = settings.get("llm_provider", "gemini")

    if llm_provider == "groq":
        raw_answer = generate_grounded_answer(
            api_key=settings["api_key"],
            model=settings["groq_chat_model"],
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            client=gen_client,
            provider="groq",
            groq_api_key=settings.get("groq_api_key", ""),
        )
    else:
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
