"""Persistent ChromaDB vector store for shared medical knowledge ONLY."""

from pathlib import Path

import chromadb
from chromadb.config import Settings

COLLECTION_NAME = "medical_knowledge"


class VectorStoreError(Exception):
    """Raised when ChromaDB operations fail."""


class MedicalVectorStore:
    """Manages the persistent 'medical_knowledge' Chroma collection (telemetry off)."""

    def __init__(self, chroma_dir: Path, embeddings) -> None:
        self.chroma_dir = Path(chroma_dir)
        self.chroma_dir.mkdir(parents=True, exist_ok=True)
        self.embeddings = embeddings
        try:
            self._client = chromadb.PersistentClient(
                path=str(self.chroma_dir),
                settings=Settings(anonymized_telemetry=False),
            )
            self._collection = self._client.get_or_create_collection(
                name=COLLECTION_NAME,
                metadata={"hnsw:space": "cosine"},
            )
        except Exception as exc:
            raise VectorStoreError("Could not initialize ChromaDB.") from exc

    def upsert_chunks(
        self,
        document_id: int,
        title: str,
        publisher: str,
        source_url: str,
        embedding_model: str,
        chunks: list[dict],
    ) -> int:
        """Embed and upsert chunks with deterministic IDs for resumable indexing."""
        if not chunks:
            return 0

        ids = [f"doc{document_id}-p{c['page']}-c{c['chunk_index']}" for c in chunks]
        raw_texts = [c["text"] for c in chunks]
        embed_inputs = [f"title: {title} | text: {t}" for t in raw_texts]
        vectors = self.embeddings.embed_documents(embed_inputs)

        metadatas = [
            {
                "document_id": int(document_id),
                "title": title,
                "publisher": publisher,
                "source_url": source_url,
                "page": int(c["page"]),
                "chunk_index": int(c["chunk_index"]),
                "embedding_model": embedding_model,
            }
            for c in chunks
        ]

        try:
            self._collection.upsert(
                ids=ids,
                embeddings=vectors,
                documents=raw_texts,
                metadatas=metadatas,
            )
        except Exception as exc:
            raise VectorStoreError("Failed to store vectors in ChromaDB.") from exc

        return len(chunks)

    def delete_document(self, document_id: int) -> None:
        """Remove all vectors belonging to a knowledge document."""
        try:
            self._collection.delete(where={"document_id": int(document_id)})
        except Exception as exc:
            raise VectorStoreError("Failed to delete vectors from ChromaDB.") from exc

    def query(self, question: str, n_results: int = 6) -> list[dict]:
        """Return top-k matching chunks with cosine distances."""
        query_vec = self.embeddings.embed_query(question)
        try:
            res = self._collection.query(
                query_embeddings=[query_vec],
                n_results=n_results,
                include=["documents", "metadatas", "distances"],
            )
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
