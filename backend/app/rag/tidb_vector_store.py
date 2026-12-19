"""TiDB Cloud vector store for HerCycle AI medical knowledge."""

import json
import logging
import os
import time
from pathlib import Path

import pymysql
from dotenv import load_dotenv

logger = logging.getLogger(__name__)

TABLE_NAME = "medical_knowledge_chunks"
DEFAULT_BATCH_SIZE = 32
DEFAULT_MAX_RETRIES = 2
MAX_RETRY_DELAY = 10


class VectorStoreError(Exception):
    """Raised when TiDB vector storage operations fail."""


def get_collection_name(provider: str, model_name: str) -> str:
    """Create a provider-specific collection identifier."""
    safe_model = "".join(
        char if char.isalnum() else "_"
        for char in model_name.lower()
    )
    return f"{provider.lower()}_{safe_model}"


class TiDBVectorStore:
    """TiDB-backed vector store compatible with HerCycle RAG."""

    def __init__(
        self,
        embeddings,
        collection_name="medical_knowledge",
        embedding_provider="gemini",
        embedding_model="gemini-embedding-2",
        model_revision=None,
        embedding_dimensions=768,
        **kwargs,
    ):
        self.embeddings = embeddings
        self.collection_name = collection_name
        self.embedding_provider = embedding_provider
        self.embedding_model = embedding_model
        self.model_revision = model_revision
        self.embedding_dimensions = int(embedding_dimensions)

        if self.embedding_dimensions != 768:
            raise VectorStoreError(
                "This TiDB vector table is configured for 768 dimensions."
            )

        if not self.collection_name:
            raise VectorStoreError("Collection name cannot be empty.")

        if not self.embedding_provider or not self.embedding_model:
            raise VectorStoreError(
                "Embedding provider and model are required."
            )

        self._validate_environment()
        self.create_table()

    def _validate_environment(self):
        """Validate required TiDB environment settings."""
        load_dotenv()

        required = [
            "TIDB_HOST",
            "TIDB_PORT",
            "TIDB_USER",
            "TIDB_PASSWORD",
            "TIDB_DATABASE",
            "TIDB_CA_CERT",
        ]

        missing = [
            name for name in required
            if not os.getenv(name, "").strip()
        ]

        if missing:
            raise VectorStoreError(
                "Missing TiDB environment variables: "
                + ", ".join(missing)
            )

        try:
            port = int(os.getenv("TIDB_PORT"))
        except (TypeError, ValueError) as exc:
            raise VectorStoreError(
                "TIDB_PORT must be a valid integer."
            ) from exc

        if not 1 <= port <= 65535:
            raise VectorStoreError("TIDB_PORT is outside the valid range.")

    def _get_connection(self):
        """Create a secure TiDB Cloud connection."""
        backend_dir = Path(__file__).resolve().parents[2]
        ca_path = Path(os.getenv("TIDB_CA_CERT"))

        if not ca_path.is_absolute():
            ca_path = backend_dir / ca_path

        if not ca_path.is_file():
            raise VectorStoreError(
                f"TiDB CA certificate not found: {ca_path}"
            )

        try:
            return pymysql.connect(
                host=os.getenv("TIDB_HOST"),
                port=int(os.getenv("TIDB_PORT")),
                user=os.getenv("TIDB_USER"),
                password=os.getenv("TIDB_PASSWORD"),
                database=os.getenv("TIDB_DATABASE"),
                ssl={"ca": str(ca_path)},
                connect_timeout=15,
                read_timeout=60,
                write_timeout=60,
                charset="utf8mb4",
                autocommit=False,
            )
        except Exception as exc:
            raise VectorStoreError(
                f"Could not connect to TiDB: {exc}"
            ) from exc

    def create_table(self):
        """Create the medical knowledge vector table and index safely."""

        sql = f"""
        CREATE TABLE IF NOT EXISTS {TABLE_NAME} (
            id BIGINT NOT NULL AUTO_INCREMENT,
            chunk_id VARCHAR(255) NOT NULL,
            document_id BIGINT NOT NULL,
            text LONGTEXT NOT NULL,
            title VARCHAR(200) NOT NULL,
            publisher VARCHAR(150) NOT NULL,
            source_url VARCHAR(500) NOT NULL,
            page INT NOT NULL,
            chunk_index INT NOT NULL,
            publication_year SMALLINT NULL,
            collection_name VARCHAR(255) NOT NULL,
            embedding_provider VARCHAR(50) NOT NULL,
            embedding_model VARCHAR(150) NOT NULL,
            model_revision VARCHAR(150) NULL,
            embedding VECTOR(768) NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (id),
            UNIQUE KEY uq_medical_collection_chunk (
                collection_name,
                chunk_id
            ),
            KEY idx_medical_document_id (document_id)
        )
        """

        connection = self._get_connection()

        try:
            with connection.cursor() as cursor:
                cursor.execute(sql)
                connection.commit()

                cursor.execute(
                    """
                    SELECT COUNT(*)
                    FROM information_schema.statistics
                    WHERE TABLE_SCHEMA = DATABASE()
                    AND TABLE_NAME = %s
                    AND INDEX_NAME = 'idx_medical_embedding'
                    """,
                    (TABLE_NAME,),
                )

                index_exists = cursor.fetchone()[0] > 0

                if not index_exists:
                    try:
                        cursor.execute(
                            f"""
                            ALTER TABLE {TABLE_NAME}
                            ADD VECTOR INDEX idx_medical_embedding
                            ((VEC_COSINE_DISTANCE(embedding)))
                            ADD_COLUMNAR_REPLICA_ON_DEMAND
                            """
                        )
                        connection.commit()

                    except pymysql.err.OperationalError as exc:
                        if not exc.args or exc.args[0] != 1061:
                            raise

                        logger.info(
                            "TiDB vector index creation is already running."
                        )

                for attempt in range(60):
                    cursor.execute(
                        """
                        SELECT COUNT(*)
                        FROM information_schema.statistics
                        WHERE TABLE_SCHEMA = DATABASE()
                        AND TABLE_NAME = %s
                        AND INDEX_NAME = 'idx_medical_embedding'
                        """,
                        (TABLE_NAME,),
                    )

                    if cursor.fetchone()[0] > 0:
                        logger.info("TiDB vector index is ready.")
                        break

                    time.sleep(5)

                else:
                    raise VectorStoreError(
                        "TiDB vector index is still being created. "
                        "Please check the TiDB DDL jobs."
                    )

        except Exception as exc:
            connection.rollback()
            raise VectorStoreError(
                f"Could not initialize TiDB vector table: {exc}"
            ) from exc

        finally:
            connection.close()

        logger.info("TiDB vector table initialized.")

    def _embed_documents(self, texts):
        """Generate and validate document embeddings."""
        if self.embeddings is None:
            raise VectorStoreError(
                "An embedding provider is required for document ingestion."
            )

        vectors = self.embeddings.embed_documents(texts)
        normalized = []

        for vector in vectors:
            if hasattr(vector, "tolist"):
                vector = vector.tolist()

            vector = [float(value) for value in vector]

            if len(vector) != self.embedding_dimensions:
                raise VectorStoreError(
                    f"Embedding dimension mismatch: expected "
                    f"{self.embedding_dimensions}, received {len(vector)}."
                )

            normalized.append(vector)

        if len(normalized) != len(texts):
            raise VectorStoreError(
                "Embedding provider returned an unexpected number of vectors."
            )

        return normalized

    def _embed_query(self, question):
        """Generate and validate a question embedding."""
        if self.embeddings is None:
            raise VectorStoreError(
                "An embedding provider is required for vector search."
            )

        vector = self.embeddings.embed_query(question)

        if hasattr(vector, "tolist"):
            vector = vector.tolist()

        vector = [float(value) for value in vector]

        if len(vector) != self.embedding_dimensions:
            raise VectorStoreError(
                "Query embedding dimension mismatch."
            )

        return vector

    def upsert_chunks(
        self,
        chunks,
        document_id,
        title,
        publisher,
        source_url,
        publication_year=None,
        batch_size=DEFAULT_BATCH_SIZE,
        resume=False,
        **kwargs,
    ):
        """Insert chunks and return the verified stored count."""
        stats = self.upsert_chunks_batched(
            chunks=chunks,
            document_id=document_id,
            title=title,
            publisher=publisher,
            source_url=source_url,
            publication_year=publication_year,
            batch_size=batch_size,
            resume=resume,
            **kwargs,
        )

        return stats["stored_chunks"]

    def upsert_chunks_batched(
        self,
        chunks,
        document_id,
        title,
        publisher,
        source_url,
        publication_year=None,
        batch_size=DEFAULT_BATCH_SIZE,
        resume=True,
        max_retries=DEFAULT_MAX_RETRIES,
        embedding_model=None,
        **kwargs,
    ):
        """Embed and store chunks in resumable batches with retries."""

        if batch_size < 1:
            raise VectorStoreError("batch_size must be at least 1.")

        if max_retries < 0:
            raise VectorStoreError("max_retries cannot be negative.")

        if embedding_model and embedding_model != self.embedding_model:
            raise VectorStoreError(
                "The requested embedding model does not match "
                "the initialized vector store."
            )

        total_chunks = len(chunks)
        skipped_existing = 0
        batches_processed = 0

        for start in range(0, total_chunks, batch_size):
            batch = chunks[start:start + batch_size]

            chunk_ids = [
                f"doc{document_id}-p{item['page']}-c{item['chunk_index']}"
                for item in batch
            ]

            # Keep generated embeddings between database retries.
            prepared_vectors = None
            prepared_ids = None
            batch_completed = False

            for attempt in range(max_retries + 1):
                connection = None

                try:
                    connection = self._get_connection()

                    with connection.cursor() as cursor:
                        existing_ids = set()

                        if resume:
                            placeholders = ",".join(
                                ["%s"] * len(chunk_ids)
                            )

                            cursor.execute(
                                f"""
                                SELECT chunk_id
                                FROM {TABLE_NAME}
                                WHERE chunk_id IN ({placeholders})
                                AND collection_name = %s
                                AND embedding_provider = %s
                                AND embedding_model = %s
                                AND model_revision <=> %s
                                """,
                                (
                                    *chunk_ids,
                                    self.collection_name,
                                    self.embedding_provider,
                                    self.embedding_model,
                                    self.model_revision,
                                ),
                            )

                            existing_ids = {
                                row[0] for row in cursor.fetchall()
                            }

                        pending = [
                            (item, chunk_id)
                            for item, chunk_id in zip(batch, chunk_ids)
                            if chunk_id not in existing_ids
                        ]

                        if not pending:
                            skipped_existing += len(existing_ids)
                            connection.commit()
                            batch_completed = True
                            break

                        pending_ids = [
                            chunk_id for _, chunk_id in pending
                        ]

                        if prepared_ids != pending_ids:
                            texts = [
                                (
                                    f"title: {title} | text: {item['text']}"
                                    if self.embedding_provider.lower() == "gemini"
                                    else item["text"]
                                )
                                for item, _ in pending
                            ]

                            prepared_vectors = self._embed_documents(texts)
                            prepared_ids = pending_ids

                        insert_sql = f"""
                        INSERT INTO {TABLE_NAME} (
                            chunk_id,
                            document_id,
                            text,
                            title,
                            publisher,
                            source_url,
                            page,
                            chunk_index,
                            publication_year,
                            collection_name,
                            embedding_provider,
                            embedding_model,
                            model_revision,
                            embedding
                        )
                        VALUES (
                            %s, %s, %s, %s, %s, %s, %s,
                            %s, %s, %s, %s, %s, %s,
                            VEC_FROM_TEXT(%s)
                        )
                        ON DUPLICATE KEY UPDATE
                            text = VALUES(text),
                            embedding = VALUES(embedding),
                            title = VALUES(title),
                            publisher = VALUES(publisher),
                            source_url = VALUES(source_url),
                            publication_year = VALUES(publication_year),
                            embedding_provider = VALUES(embedding_provider),
                            embedding_model = VALUES(embedding_model),
                            model_revision = VALUES(model_revision)
                        """

                        for (item, chunk_id), vector in zip(
                            pending, prepared_vectors
                        ):
                            cursor.execute(
                                insert_sql,
                                (
                                    chunk_id,
                                    document_id,
                                    item["text"],
                                    title,
                                    publisher,
                                    source_url,
                                    item["page"],
                                    item["chunk_index"],
                                    publication_year,
                                    self.collection_name,
                                    self.embedding_provider,
                                    self.embedding_model,
                                    self.model_revision,
                                    json.dumps(vector),
                                ),
                            )

                        connection.commit()

                        skipped_existing += len(existing_ids)
                        batches_processed += 1
                        batch_completed = True
                        break

                except Exception as exc:
                    if connection:
                        try:
                            connection.rollback()
                        except Exception:
                            logger.warning(
                                "Could not roll back failed TiDB batch."
                            )

                    if attempt >= max_retries:
                        logger.exception(
                            "TiDB ingestion failed for batch starting at %s.",
                            start,
                        )

                        raise VectorStoreError(
                            f"TiDB ingestion failed after "
                            f"{max_retries + 1} attempts: {exc}"
                        ) from exc

                    wait_seconds = min(2 ** attempt, MAX_RETRY_DELAY)

                    logger.warning(
                        "TiDB batch failed at position %s. "
                        "Retrying in %s seconds (attempt %s of %s).",
                        start,
                        wait_seconds,
                        attempt + 1,
                        max_retries,
                    )

                    time.sleep(wait_seconds)

                finally:
                    if connection:
                        try:
                            connection.close()
                        except Exception:
                            logger.warning(
                                "Could not close TiDB connection cleanly."
                            )

            if not batch_completed:
                raise VectorStoreError(
                    f"Could not complete ingestion batch starting at {start}."
                )

        verified = self._count_document_chunks(document_id)

        return {
            "total_chunks": total_chunks,
            "stored_chunks": verified,
            "skipped_existing": skipped_existing,
            "failed_chunks": 0,
            "batches_processed": batches_processed,
            "verified": verified >= total_chunks,
        }

    def _count_document_chunks(self, document_id):
        """Count chunks for the active collection and model."""
        connection = self._get_connection()

        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    f"""
                    SELECT COUNT(*)
                    FROM {TABLE_NAME}
                    WHERE document_id = %s
                    AND collection_name = %s
                    AND embedding_provider = %s
                    AND embedding_model = %s
                    AND model_revision <=> %s
                    """,
                    (
                        document_id,
                        self.collection_name,
                        self.embedding_provider,
                        self.embedding_model,
                        self.model_revision,
                    ),
                )

                return cursor.fetchone()[0]

        except Exception as exc:
            raise VectorStoreError(
                f"Could not verify stored document chunks: {exc}"
            ) from exc

        finally:
            connection.close()

    def delete_document(self, document_id):
        """Delete all vectors belonging to a document across every collection."""
        connection = self._get_connection()

        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    f"""
                    DELETE FROM {TABLE_NAME}
                    WHERE document_id = %s
                    """,
                    (int(document_id),),
                )

                deleted = cursor.rowcount
                connection.commit()

                logger.info(
                    "Deleted %s vector chunks for document %s "
                    "across all collections.",
                    deleted,
                    document_id,
                )

                return deleted

        except Exception as exc:
            connection.rollback()
            logger.exception(
                "Could not delete vectors for document %s.",
                document_id,
            )

            raise VectorStoreError(
                f"Could not delete document vectors: {exc}"
            ) from exc

        finally:
            connection.close()

    def query(self, question, n_results=6, where=None):
        """Retrieve the closest medical knowledge chunks."""

        if not isinstance(question, str) or not question.strip():
            raise VectorStoreError("Search question cannot be empty.")

        if not isinstance(n_results, int) or n_results < 1:
            raise VectorStoreError(
                "n_results must be a positive integer."
            )

        vector = self._embed_query(question)

        conditions = [
            "collection_name = %s",
            "embedding_provider = %s",
            "embedding_model = %s",
            "model_revision <=> %s",
        ]

        parameters = [
            self.collection_name,
            self.embedding_provider,
            self.embedding_model,
            self.model_revision,
        ]

        allowed_filters = {
            "document_id",
            "publisher",
            "title",
            "page",
        }

        if where:
            if not isinstance(where, dict):
                raise VectorStoreError(
                    "Metadata filters must be provided as a dictionary."
                )

            for key, value in where.items():
                if key not in allowed_filters:
                    raise VectorStoreError(
                        f"Unsupported metadata filter: {key}"
                    )

                conditions.append(f"{key} = %s")
                parameters.append(value)

        sql = f"""
        SELECT
            text,
            document_id,
            title,
            publisher,
            source_url,
            page,
            chunk_index,
            publication_year,
            embedding_provider,
            embedding_model,
            model_revision,
            VEC_COSINE_DISTANCE(
                embedding,
                VEC_FROM_TEXT(%s)
            ) AS distance
        FROM {TABLE_NAME}
        WHERE {" AND ".join(conditions)}
        ORDER BY distance ASC
        LIMIT %s
        """

        query_parameters = (
            [json.dumps(vector)]
            + parameters
            + [n_results]
        )

        connection = self._get_connection()

        try:
            with connection.cursor(
                pymysql.cursors.DictCursor
            ) as cursor:
                cursor.execute(sql, query_parameters)
                rows = cursor.fetchall()

            results = []

            for row in rows:
                metadata = {
                    "document_id": row["document_id"],
                    "title": row["title"],
                    "publisher": row["publisher"],
                    "source_url": row["source_url"],
                    "page": row["page"],
                    "chunk_index": row["chunk_index"],
                    "embedding_provider": row["embedding_provider"],
                    "embedding_model": row["embedding_model"],
                    "model_revision": row["model_revision"],
                }

                if row["publication_year"] is not None:
                    metadata["publication_year"] = row[
                        "publication_year"
                    ]

                results.append({
                    "text": row["text"],
                    "metadata": metadata,
                    "distance": float(row["distance"]),
                })

            return results

        except Exception as exc:
            raise VectorStoreError(
                f"TiDB vector search failed: {exc}"
            ) from exc

        finally:
            connection.close()
