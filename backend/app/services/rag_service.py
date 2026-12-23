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
    CloudflareBgeEmbeddings,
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
from app.rag.tidb_vector_store import (
    TiDBVectorStore,
    VectorStoreError,
    get_collection_name,
)
from app.rag.vector_store import (
    VectorStoreError as ChromaVectorStoreError,
)


def _config_value(config: dict, key: str, default=None):
    """Read Flask configuration without overriding explicitly supplied empty values."""
    if key in config:
        return config[key]
    return os.getenv(key, default)


def get_rag_settings(config: dict) -> dict:
    """Read RAG settings from Flask config / environment."""

    provider = str(
        _config_value(config, "EMBEDDING_PROVIDER", "bge") or "bge"
    ).strip().lower()

    if provider not in ("bge", "gemini"):
        raise VectorStoreError(
            f"Invalid EMBEDDING_PROVIDER '{provider}'. Expected 'bge' or 'gemini'."
        )

    bge_model = (
        _config_value(config, "BGE_MODEL_NAME", BGE_DEFAULT_MODEL)
        or BGE_DEFAULT_MODEL
    )

    bge_revision = (
        _config_value(config, "BGE_MODEL_REVISION", BGE_DEFAULT_REVISION)
        or BGE_DEFAULT_REVISION
    )

    bge_device = _config_value(config, "BGE_DEVICE", "cpu") or "cpu"

    bge_offline = (
        str(_config_value(config, "BGE_OFFLINE_ONLY", "false"))
        .strip()
        .lower()
        == "true"
    )

    # The inference provider changes where BGE runs, not the logical
    # embedding provider or the identity of the existing TiDB collection.
    bge_inference_provider = str(
        _config_value(config, "BGE_INFERENCE_PROVIDER", "local") or "local"
    ).strip().lower()

    if bge_inference_provider not in ("local", "cloudflare"):
        raise VectorStoreError(
            "Invalid BGE_INFERENCE_PROVIDER. Expected 'local' or 'cloudflare'."
        )

    cloudflare_account_id = str(
        _config_value(config, "CLOUDFLARE_ACCOUNT_ID", "") or ""
    ).strip()

    cloudflare_api_token = str(
        _config_value(config, "CLOUDFLARE_API_TOKEN", "") or ""
    ).strip()

    if provider == "bge" and bge_inference_provider == "cloudflare":
        if not cloudflare_account_id:
            raise VectorStoreError(
                "CLOUDFLARE_ACCOUNT_ID is required for Cloudflare BGE."
            )

        if not cloudflare_api_token:
            raise VectorStoreError(
                "CLOUDFLARE_API_TOKEN is required for Cloudflare BGE."
            )

        if bge_model != BGE_DEFAULT_MODEL:
            raise VectorStoreError(
                "Cloudflare inference currently supports only "
                f"'{BGE_DEFAULT_MODEL}'."
            )

    gemini_emb_model = (
        _config_value(
            config, "GEMINI_EMBEDDING_MODEL", "gemini-embedding-2"
        )
        or "gemini-embedding-2"
    )

    active_emb_model = (
        bge_model if provider == "bge" else gemini_emb_model
    )

    active_revision = bge_revision if provider == "bge" else "none"

    dimensions = int(
        _config_value(
            config, "EMBEDDING_DIMENSIONS", str(BGE_DIMENSIONS)
        )
    )

    if provider == "bge" and dimensions != BGE_DIMENSIONS:
        raise VectorStoreError(
            f"BGE requires {BGE_DIMENSIONS} embedding dimensions."
        )

    return {
        "embedding_provider": provider,

        # BGE inference configuration.
        "bge_inference_provider": bge_inference_provider,
        "bge_device": bge_device,
        "bge_offline_only": bge_offline,

        # Cloudflare credentials remain server-side.
        "cloudflare_account_id": cloudflare_account_id,
        "cloudflare_api_token": cloudflare_api_token,

        # Gemini configuration.
        "api_key": str(
            _config_value(config, "GEMINI_API_KEY", "") or ""
        ).strip(),

        "chat_model": _config_value(
            config, "GEMINI_CHAT_MODEL", "gemini-3.8-flash"
        ) or "gemini-3.8-flash",

        # LLM configuration.
        "llm_provider": str(
            _config_value(config, "LLM_PROVIDER", "gemini") or "gemini"
        ).strip().lower(),

        "groq_api_key": str(
            _config_value(config, "GROQ_API_KEY", "") or ""
        ).strip(),

        "groq_chat_model": _config_value(
            config, "GROQ_CHAT_MODEL", "openai/gpt-oss-20b"
        ) or "openai/gpt-oss-20b",

        # Preserve the original logical embedding identity.
        "embedding_model": active_emb_model,
        "model_revision": active_revision,
        "dimensions": dimensions,

        # This must remain the same for existing BGE vectors.
        "collection_name": get_collection_name(
            provider, active_emb_model
        ),

        # Retrieval configuration.
        "max_distance": float(
            _config_value(config, "RAG_MAX_DISTANCE", "0.35")
        ),

        "top_k": int(_config_value(config, "RAG_TOP_K", "6")),
        "max_keep": int(_config_value(config, "RAG_MAX_KEEP", "4")),

        # Ingestion configuration.
        "ingest_batch_size": int(
            _config_value(config, "INGEST_BATCH_SIZE", "32")
        ),

        "ingest_max_retries": int(
            _config_value(config, "INGEST_MAX_RETRIES", "2")
        ),
    }


def build_embeddings(settings: dict):
    """Instantiate the configured embeddings provider."""

    if settings["embedding_provider"] == "bge":

        if settings.get("bge_inference_provider", "local") == "cloudflare":
            return CloudflareBgeEmbeddings(
                account_id=settings["cloudflare_account_id"],
                api_token=settings["cloudflare_api_token"],
                dimensions=settings["dimensions"],
            )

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


def build_vector_store(
    settings: dict,
    embeddings=None,
) -> TiDBVectorStore:
    """Construct a provider-scoped TiDB vector store."""

    emb = embeddings if embeddings is not None else build_embeddings(settings)

    return TiDBVectorStore(
        embeddings=emb,
        collection_name=settings["collection_name"],
        embedding_provider=settings["embedding_provider"],
        embedding_model=settings["embedding_model"],
        model_revision=settings["model_revision"],
        embedding_dimensions=settings["dimensions"],
    )


def chunk_pages_for_settings(
    pages: list[dict],
    settings: dict,
    embeddings=None,
) -> list[dict]:
    """Chunk pages using the local BGE tokenizer or Gemini character splitter."""

    if settings["embedding_provider"] == "bge":

        # Cloudflare provides embeddings, not the local BGE tokenizer.
        # Avoid silently loading SentenceTransformer/PyTorch on Render.
        if settings.get("bge_inference_provider", "local") == "cloudflare":
            raise VectorStoreError(
                "PDF ingestion and reindexing require the local BGE tokenizer. "
                "Run these operations in the local development environment."
            )

        emb = (
            embeddings
            if isinstance(embeddings, BgeEmbeddings)
            else build_embeddings(settings)
        )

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
    vector_store: TiDBVectorStore | None = None,
) -> dict:
    """Embed and upsert document chunks in batches, verifying storage."""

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
        store = (
            vector_store
            if vector_store is not None
            else build_vector_store(settings)
        )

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

    except (
        EmbeddingError,
        VectorStoreError,
        ChromaVectorStoreError,
    ) as exc:
        doc.status = "failed"
        doc.error_message = str(exc)[:500]

        message = str(exc)
        if "Indexed " in message:
            stats["verified"] = False

    db.session.commit()

    return stats


def reindex_document(
    doc: KnowledgeDocument,
    uploads_dir: Path,
    settings: dict,
    vector_store: TiDBVectorStore | None = None,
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
        store = (
            vector_store
            if vector_store is not None
            else build_vector_store(settings)
        )

        pages = extract_pdf_pages(pdf_path)
        cleaned = clean_pages(pages)

        chunks = chunk_pages_for_settings(
            cleaned,
            settings,
            embeddings=store.embeddings,
        )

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

    except (
        PdfExtractionError,
        EmbeddingError,
        VectorStoreError,
        ChromaVectorStoreError,
    ) as exc:
        doc.status = "failed"
        doc.error_message = str(exc)[:500]

    db.session.commit()

    return doc


def migrate_sample_documents(
    doc_ids: list[int],
    uploads_dir: Path,
    settings: dict,
    vector_store: TiDBVectorStore | None = None,
) -> dict:
    """Re-embed a limited sample of documents from original PDFs into TiDB."""

    store = (
        vector_store
        if vector_store is not None
        else build_vector_store(settings)
    )

    migrated: list[dict] = []
    failed: list[dict] = []

    for doc_id in doc_ids:
        doc = db.session.get(KnowledgeDocument, doc_id)

        if doc is None:
            failed.append({
                "document_id": doc_id,
                "error": "Document not found.",
            })
            continue

        pdf_path = uploads_dir / doc.stored_name

        if not pdf_path.exists():
            failed.append({
                "document_id": doc_id,
                "error": "Original PDF missing on disk.",
            })
            continue

        try:
            pages = extract_pdf_pages(pdf_path)
            cleaned = clean_pages(pages)

            chunks = chunk_pages_for_settings(
                cleaned,
                settings,
                embeddings=store.embeddings,
            )

            count = store.upsert_chunks(
                document_id=doc.id,
                title=doc.title,
                publisher=doc.publisher,
                source_url=doc.source_url,
                embedding_model=settings["embedding_model"],
                chunks=chunks,
                publication_year=doc.publication_year,
            )

            migrated.append({
                "document_id": doc.id,
                "title": doc.title,
                "chunks_indexed": count,
                "collection": store.collection_name,
            })

        except (
            PdfExtractionError,
            EmbeddingError,
            VectorStoreError,
            ChromaVectorStoreError,
        ) as exc:
            failed.append({
                "document_id": doc.id,
                "error": str(exc),
            })

    return {
        "migrated": migrated,
        "failed": failed,
    }


def answer_general_question(
    question: str,
    settings: dict,
    vector_store: TiDBVectorStore | None = None,
    gen_client=None,
) -> dict:
    """Run safety check, TiDB retrieval, LLM generation, and citation verification."""

    emergency = check_emergency(question)

    if emergency is not None:
        return {
            "status": "emergency",
            "answer": emergency,
            "sources": [],
            "retrieved": [],
        }

    if not is_hercycle_question(question):
        return {
            "status": "insufficient",
            "answer": OUT_OF_DOMAIN_MESSAGE,
            "sources": [],
            "retrieved": [],
        }

    store = (
        vector_store
        if vector_store is not None
        else build_vector_store(settings)
    )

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

    user_prompt = build_user_prompt(
        kept_chunks=kept,
        question=question,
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
    vector_store: TiDBVectorStore | None = None,
    gen_client=None,
) -> dict:
    """Run safety, consent-gated personal context, TiDB retrieval, and LLM generation."""

    emergency = check_emergency(question)

    if emergency is not None:
        return {
            "status": "emergency",
            "answer": emergency,
            "sources": [],
            "used_personal_context": False,
            "personal_categories": [],
        }

    personal_ctx = build_personal_context(
        user_id=user_id,
        question=question,
    )

    is_domain_question = (
        is_hercycle_question(question)
        or is_contextual_hercycle_followup(question, chat_history)
    )

    is_allowed_records_question = (
        personal_ctx["used_personal_context"]
        and is_records_question(question)
    )

    if not is_domain_question and not is_allowed_records_question:
        return {
            "status": "insufficient",
            "answer": OUT_OF_DOMAIN_MESSAGE,
            "sources": [],
            "used_personal_context": False,
            "personal_categories": [],
        }

    store = (
        vector_store
        if vector_store is not None
        else build_vector_store(settings)
    )

    retrieval_question = question

    if is_domain_question and not is_hercycle_question(question) and chat_history:
        for message in reversed(chat_history):
            if (
                isinstance(message, dict)
                and message.get("role") == "user"
                and is_hercycle_question(message.get("content", ""))
            ):
                retrieval_question = (
                    f"{message['content']}\nFollow-up question: {question}"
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
        not kept
        and personal_ctx["used_personal_context"]
        and is_records_question(question)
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
        "used_personal_context": (
            personal_ctx["used_personal_context"] and status == "ok"
        ),
        "personal_categories": (
            personal_ctx["categories"]
            if personal_ctx["used_personal_context"] and status == "ok"
            else []
        ),
        "_debug_prompt": user_prompt,
    }