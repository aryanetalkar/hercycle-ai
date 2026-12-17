"""Persistent ChromaDB vector store for shared medical knowledge ONLY."""

from pathlib import Path

import chromadb
from chromadb.config import Settings

from app.rag.embeddings import BGE_DEFAULT_MODEL, BGE_DEFAULT_REVISION, BGE_DIMENSIONS

GEMINI_COLLECTION_NAME = "medical_knowledge"
BGE_COLLECTION_NAME = "medical_knowledge_bge_base_v1_5"
COLLECTION_NAME = GEMINI_COLLECTION_NAME  # Backwards-compatible alias


class VectorStoreError(Exception):
    """Raised when ChromaDB operations or metadata validation fail."""


def get_collection_name(provider: str, model_name: str = "") -> str:
    """Derive the ChromaDB collection name from the embedding provider and model."""
    prov = (provider or "gemini").strip().lower()
    if prov == "gemini":
        return GEMINI_COLLECTION_NAME
    if prov == "bge":
        if not model_name or model_name == BGE_DEFAULT_MODEL:
            return BGE_COLLECTION_NAME
        safe_suffix = "".join(c if c.isalnum() else "_" for c in model_name.lower()).strip("_")
        return f"medical_knowledge_{safe_suffix}"
    raise VectorStoreError(f"Unsupported embedding provider: '{provider}'.")


class MedicalVectorStore:
    """Manages a provider-scoped persistent Chroma collection (telemetry off)."""

    def __init__(
        self,
        chroma_dir: Path,
        embeddings,
        collection_name: str = GEMINI_COLLECTION_NAME,
        embedding_provider: str = "gemini",
        embedding_model: str = "gemini-embedding-2",
        model_revision: str = "",
        embedding_dimensions: int = BGE_DIMENSIONS,
    ) -> None:
        self.chroma_dir = Path(chroma_dir)
        self.chroma_dir.mkdir(parents=True, exist_ok=True)
        self.embeddings = embeddings
        self.collection_name = collection_name
        self.embedding_provider = embedding_provider.strip().lower()
        self.embedding_model = embedding_model
        self.model_revision = model_revision or "none"
        self.embedding_dimensions = int(embedding_dimensions)

        expected_meta = {
            "hnsw:space": "cosine",
            "embedding_provider": self.embedding_provider,
            "embedding_model": self.embedding_model,
            "model_revision": self.model_revision,
            "embedding_dimensions": self.embedding_dimensions,
        }

        try:
            self._client = chromadb.PersistentClient(
                path=str(self.chroma_dir),
                settings=Settings(anonymized_telemetry=False),
            )
            self._collection = self._client.get_or_create_collection(
                name=self.collection_name,
                metadata=expected_meta,
            )
        except Exception as exc:
            raise VectorStoreError("Could not initialize ChromaDB.") from exc

        self.validate_collection_metadata()

    def validate_collection_metadata(self) -> None:
        """Refuse to mix embedding spaces if recorded collection metadata differs."""
        meta = self._collection.metadata or {}
        if meta.get("hnsw:space") != "cosine":
            raise VectorStoreError(
                f"Collection '{self.collection_name}' uses incompatible distance metric '{meta.get('hnsw:space')}'."
            )

        # Legacy Gemini collection may only have hnsw:space; validate if provider keys exist
        checks = [
            ("embedding_provider", self.embedding_provider),
            ("embedding_model", self.embedding_model),
            ("model_revision", self.model_revision),
            ("embedding_dimensions", self.embedding_dimensions),
        ]
        mismatches = []
        for key, expected in checks:
            if key in meta and meta[key] != expected:
                mismatches.append(f"{key}: expected {expected!r}, found {meta[key]!r}")

        if mismatches:
            raise VectorStoreError(
                f"Collection '{self.collection_name}' metadata mismatch ({'; '.join(mismatches)}). "
                "Refusing to mix different embedding spaces."
            )

    def upsert_chunks(
        self,
        document_id: int,
        title: str,
        publisher: str,
        source_url: str,
        embedding_model: str,
        chunks: list[dict],
        publication_year: int | None = None,
    ) -> int:
        """Embed and upsert chunks with deterministic IDs for resumable indexing."""
        stats = self.upsert_chunks_batched(
            document_id=document_id,
            title=title,
            publisher=publisher,
            source_url=source_url,
            embedding_model=embedding_model,
            chunks=chunks,
            publication_year=publication_year,
            batch_size=max(1, len(chunks)),
            resume=False,
        )
        return stats["stored_chunks"]

    def upsert_chunks_batched(
        self,
        document_id: int,
        title: str,
        publisher: str,
        source_url: str,
        embedding_model: str,
        chunks: list[dict],
        publication_year: int | None = None,
        batch_size: int = 32,
        max_retries: int = 2,
        resume: bool = True,
    ) -> dict:
        """Embed and upsert chunks in configurable batches with retry, resume, and verification."""
        import time

        self.validate_collection_metadata()
        total_chunks = len(chunks)
        if total_chunks == 0:
            return {
                "total_chunks": 0,
                "stored_chunks": 0,
                "skipped_existing": 0,
                "failed_chunks": 0,
                "batches_processed": 0,
                "verified": True,
            }

        all_ids = [f"doc{document_id}-p{c['page']}-c{c['chunk_index']}" for c in chunks]
        existing_ids: set[str] = set()
        if resume:
            try:
                found = self._collection.get(ids=all_ids, include=[])
                existing_ids = set(found.get("ids") or [])
            except Exception:
                existing_ids = set()

        pending = [
            (cid, chunk)
            for cid, chunk in zip(all_ids, chunks)
            if cid not in existing_ids
        ]
        skipped_existing = len(existing_ids)
        stored_now = 0
        batches_processed = 0
        step = max(1, int(batch_size))

        for start in range(0, len(pending), step):
            batch = pending[start : start + step]
            batch_ids = [cid for cid, _ in batch]
            raw_texts = [c["text"] for _, c in batch]
            embed_inputs = (
                [f"title: {title} | text: {t}" for t in raw_texts]
                if self.embedding_provider == "gemini"
                else raw_texts
            )

            metadatas = []
            for _, c in batch:
                item_meta = {
                    "document_id": int(document_id),
                    "title": title,
                    "publisher": publisher,
                    "source_url": source_url,
                    "page": int(c["page"]),
                    "chunk_index": int(c["chunk_index"]),
                    "embedding_provider": self.embedding_provider,
                    "embedding_model": embedding_model,
                    "model_revision": self.model_revision,
                }
                if publication_year is not None:
                    item_meta["publication_year"] = int(publication_year)
                metadatas.append(item_meta)

            delay = 0.5
            last_exc: Exception | None = None
            for attempt in range(max_retries + 1):
                try:
                    vectors = self.embeddings.embed_documents(embed_inputs)
                    self._collection.upsert(
                        ids=batch_ids,
                        embeddings=vectors,
                        documents=raw_texts,
                        metadatas=metadatas,
                    )
                    stored_now += len(batch)
                    batches_processed += 1
                    last_exc = None
                    break
                except Exception as exc:
                    last_exc = exc
                    if attempt < max_retries:
                        time.sleep(delay)
                        delay *= 2

            if last_exc is not None:
                failed_count = total_chunks - (skipped_existing + stored_now)
                raise VectorStoreError(
                    f"Indexed {skipped_existing + stored_now}/{total_chunks} chunks "
                    f"({failed_count} remaining); batch failed: {last_exc}"
                ) from last_exc

        # Verify all expected chunk IDs are actually stored in ChromaDB
        try:
            verify = self._collection.get(ids=all_ids, include=[])
            verified_count = len(verify.get("ids") or [])
        except Exception as exc:
            raise VectorStoreError("Failed to verify stored vectors in ChromaDB.") from exc

        if verified_count != total_chunks:
            raise VectorStoreError(
                f"Vector verification failed: expected {total_chunks} chunks, found {verified_count}."
            )

        return {
            "total_chunks": total_chunks,
            "stored_chunks": skipped_existing + stored_now,
            "skipped_existing": skipped_existing,
            "failed_chunks": 0,
            "batches_processed": batches_processed,
            "verified": True,
        }

    def delete_document(self, document_id: int) -> None:
        """Remove all vectors belonging to a knowledge document from this collection."""
        try:
            self._collection.delete(where={"document_id": int(document_id)})
        except Exception as exc:
            raise VectorStoreError("Failed to delete vectors from ChromaDB.") from exc

    def query(
        self,
        question: str,
        n_results: int = 6,
        where: dict | None = None,
    ) -> list[dict]:
        """Return top-k matching chunks with cosine distances (optional metadata filter)."""
        self.validate_collection_metadata()
        query_vec = self.embeddings.embed_query(question)
        try:
            kwargs = {
                "query_embeddings": [query_vec],
                "n_results": n_results,
                "include": ["documents", "metadatas", "distances"],
            }
            if where:
                kwargs["where"] = where
            res = self._collection.query(**kwargs)
        except Exception as exc:
            raise VectorStoreError("Failed to query ChromaDB.") from exc

        docs = (res.get("documents") or [[]])[0]
        metas = (res.get("metadatas") or [[]])[0]
        dists = (res.get("distances") or [[]])[0]

        results: list[dict] = []
        for text, meta, dist in zip(docs, metas, dists):
            results.append(
                {
                    "text": text,
                    "metadata": meta or {},
                    "distance": float(dist),
                }
            )
        return results


def delete_document_from_all_collections(chroma_dir: Path, document_id: int) -> list[str]:
    """Remove a document's vectors from all existing ChromaDB collections without creating new ones."""
    chroma_path = Path(chroma_dir)
    if not chroma_path.exists():
        return []

    cleaned: list[str] = []
    try:
        client = chromadb.PersistentClient(
            path=str(chroma_path),
            settings=Settings(anonymized_telemetry=False),
        )
        for col in client.list_collections():
            col.delete(where={"document_id": int(document_id)})
            cleaned.append(col.name)
    except Exception as exc:
        raise VectorStoreError("Failed to delete vectors across ChromaDB collections.") from exc

    return cleaned
