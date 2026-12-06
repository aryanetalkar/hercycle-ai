"""LangChain Embeddings wrapper over google-genai for gemini-embedding-2."""

import time
from typing import Iterable

from google import genai
from google.genai import errors as genai_errors
from google.genai import types
from langchain_core.embeddings import Embeddings


class EmbeddingError(Exception):
    """Raised when Gemini embedding fails (missing key, quota, model not found)."""


def _chunks_of(items: list[str], size: int) -> Iterable[list[str]]:
    for i in range(0, len(items), size):
        yield items[i : i + size]


class GeminiEmbeddings(Embeddings):
    """Implements LangChain's Embeddings interface over the google-genai SDK."""

    def __init__(
        self,
        api_key: str,
        model: str = "gemini-embedding-2",
        dimensions: int = 768,
        batch_size: int = 20,
        max_retries: int = 3,
        client=None,
    ) -> None:
        self.api_key = (api_key or "").strip()
        if not self.api_key and client is None:
            raise EmbeddingError("GEMINI_API_KEY is not configured.")
        self.model = model
        self.dimensions = dimensions
        self.batch_size = batch_size
        self.max_retries = max_retries
        self._client = client or genai.Client(api_key=self.api_key)

    def _embed_batch(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []

        # Wrap each text in its own Content object so the SDK never merges them into 1 vector.
        contents = [
            types.Content(parts=[types.Part.from_text(text=t)]) for t in texts
        ]
        config = types.EmbedContentConfig(output_dimensionality=self.dimensions)

        delay = 1.0
        for attempt in range(self.max_retries + 1):
            try:
                result = self._client.models.embed_content(
                    model=self.model,
                    contents=contents,
                    config=config,
                )
                vectors = [list(emb.values) for emb in (result.embeddings or [])]
                if len(vectors) != len(texts):
                    raise EmbeddingError(
                        f"Expected {len(texts)} embedding vectors, got {len(vectors)}."
                    )
                return vectors
            except genai_errors.APIError as exc:
                status = getattr(exc, "code", None)
                if status == 429 and attempt < self.max_retries:
                    time.sleep(delay)
                    delay *= 2
                    continue
                if status in (401, 403):
                    raise EmbeddingError("Invalid or unauthorized GEMINI_API_KEY.") from exc
                if status == 404:
                    raise EmbeddingError(f"Embedding model '{self.model}' not found.") from exc
                if status == 429:
                    raise EmbeddingError("Gemini embedding quota exceeded. Please retry later.") from exc
                raise EmbeddingError(f"Gemini embedding request failed ({status}).") from exc
            except EmbeddingError:
                raise
            except Exception as exc:
                raise EmbeddingError("Gemini embedding service unavailable.") from exc

        raise EmbeddingError("Gemini embedding failed after retries.")

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Embed document texts in batches, verifying one vector per chunk."""
        all_vectors: list[list[float]] = []
        for batch in _chunks_of(list(texts), self.batch_size):
            all_vectors.extend(self._embed_batch(batch))
        return all_vectors

    def embed_query(self, text: str) -> list[float]:
        """Embed a search query using the retrieval query prefix."""
        formatted = f"task: search result | query: {text}"
        vectors = self._embed_batch([formatted])
        return vectors[0]
