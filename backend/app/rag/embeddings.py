"""Embedding providers: local BGE, Cloudflare BGE, and Gemini (rollback)."""

import json
import logging
import math
import time
import urllib.error
import urllib.request
from typing import Iterable

from google import genai
from google.genai import errors as genai_errors
from google.genai import types
from langchain_core.embeddings import Embeddings

logger = logging.getLogger(__name__)

BGE_DEFAULT_MODEL = "BAAI/bge-base-en-v1.5"
BGE_DEFAULT_REVISION = "a5beb1e3e68b9ab74eb54cfd186867f64f240e1a"
BGE_MAX_TOKENS = 512
BGE_DIMENSIONS = 768
BGE_QUERY_INSTRUCTION = "Represent this sentence for searching relevant passages: "

CLOUDFLARE_BGE_MODEL = "@cf/baai/bge-base-en-v1.5"
CLOUDFLARE_BGE_URL = (
    "https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/run/"
    "{model}"
)

_BGE_MODEL_CACHE: dict[tuple[str, str, str, bool], object] = {}


class EmbeddingError(Exception):
    """Raised when embedding initialization or inference fails."""


def format_bge_query(question: str) -> str:
    """Prepend the official BGE retrieval instruction to user questions only."""
    return f"{BGE_QUERY_INSTRUCTION}{question.strip()}"


def resolve_device(device: str) -> str:
    """Resolve 'auto', 'cuda', or 'cpu' with a safe fallback to CPU."""
    requested = (device or "cpu").strip().lower()
    if requested == "cpu":
        return "cpu"
    try:
        import torch

        if requested in ("cuda", "auto") and torch.cuda.is_available():
            return "cuda"
    except Exception:
        pass
    if requested == "cuda":
        logger.warning(
            "CUDA requested for BGE embeddings but unavailable; falling back to CPU."
        )
    return "cpu"


def _load_bge_model(
    model_name: str,
    revision: str,
    device: str,
    offline_only: bool,
):
    """Load SentenceTransformer once per process and reuse from cache."""
    resolved_device = resolve_device(device)
    cache_key = (model_name, revision, resolved_device, offline_only)
    if cache_key in _BGE_MODEL_CACHE:
        return _BGE_MODEL_CACHE[cache_key]

    try:
        from sentence_transformers import SentenceTransformer

        logger.info(
            "Loading local BGE model=%s revision=%s device=%s offline_only=%s",
            model_name,
            revision,
            resolved_device,
            offline_only,
        )
        model = SentenceTransformer(
            model_name,
            revision=revision,
            device=resolved_device,
            trust_remote_code=False,
            local_files_only=offline_only,
        )
    except Exception as exc:
        if offline_only:
            raise EmbeddingError(
                f"Offline mode enabled, but local cache for '{model_name}' "
                f"(revision {revision}) was not found."
            ) from exc
        raise EmbeddingError(
            f"Failed to load local embedding model '{model_name}' "
            f"(revision {revision})."
        ) from exc

    _BGE_MODEL_CACHE[cache_key] = model
    return model


class BgeEmbeddings(Embeddings):
    """Local BAAI/bge-base-en-v1.5 embeddings."""

    def __init__(
        self,
        model_name: str = BGE_DEFAULT_MODEL,
        revision: str = BGE_DEFAULT_REVISION,
        device: str = "cpu",
        offline_only: bool = False,
        batch_size: int = 32,
        model=None,
    ) -> None:
        self.model_name = model_name
        self.revision = revision
        self.device = device
        self.offline_only = offline_only
        self.batch_size = batch_size
        self._model = model or _load_bge_model(
            model_name=model_name,
            revision=revision,
            device=device,
            offline_only=offline_only,
        )

    @property
    def tokenizer(self):
        return self._model.tokenizer

    def count_tokens(self, text: str) -> int:
        """Count tokens using BGE's tokenizer without special tokens."""
        encoded = self.tokenizer(
            text,
            add_special_tokens=False,
            truncation=False,
        )
        return len(encoded["input_ids"])

    def _encode(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        try:
            vectors = self._model.encode(
                texts,
                batch_size=self.batch_size,
                normalize_embeddings=True,
                convert_to_numpy=True,
                show_progress_bar=False,
            )
            return [vec.tolist() for vec in vectors]
        except Exception as exc:
            raise EmbeddingError("Local BGE embedding inference failed.") from exc

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Embed raw document passages without a query instruction prefix."""
        return self._encode(list(texts))

    def embed_query(self, text: str) -> list[float]:
        """Embed a user question with the official BGE query prefix."""
        return self._encode([format_bge_query(text)])[0]


class CloudflareBgeEmbeddings(Embeddings):
    """Remote BAAI BGE embeddings through Cloudflare Workers AI."""

    def __init__(
        self,
        account_id: str,
        api_token: str,
        model: str = CLOUDFLARE_BGE_MODEL,
        dimensions: int = BGE_DIMENSIONS,
        batch_size: int = 32,
        timeout: int = 30,
    ) -> None:
        self.account_id = (account_id or "").strip()
        self.api_token = (api_token or "").strip()
        self.model = model
        self.dimensions = dimensions
        self.batch_size = batch_size
        self.timeout = timeout

        if not self.account_id:
            raise EmbeddingError("CLOUDFLARE_ACCOUNT_ID is not configured.")

        if not self.api_token:
            raise EmbeddingError("CLOUDFLARE_API_TOKEN is not configured.")

        if self.dimensions != BGE_DIMENSIONS:
            raise EmbeddingError(
                f"Cloudflare BGE requires {BGE_DIMENSIONS} dimensions."
            )

        if self.batch_size < 1:
            raise EmbeddingError("Cloudflare BGE batch size must be positive.")

    def _normalize_vector(self, vector: list[float]) -> list[float]:
        """Normalize a vector to match local BGE normalization."""
        if len(vector) != self.dimensions:
            raise EmbeddingError(
                f"Expected {self.dimensions} embedding dimensions, "
                f"received {len(vector)}."
            )

        try:
            values = [float(value) for value in vector]

            if not all(math.isfinite(value) for value in values):
                raise ValueError("Non-finite embedding value.")

            norm = math.sqrt(sum(value * value for value in values))

            if norm == 0:
                raise ValueError("Zero-length embedding vector.")

            return [value / norm for value in values]

        except (TypeError, ValueError, OverflowError) as exc:
            raise EmbeddingError(
                "Cloudflare returned an invalid embedding vector."
            ) from exc

    def _embed_batch(self, texts: list[str]) -> list[list[float]]:
        """Request one embedding per input text from Cloudflare."""
        if not texts:
            return []

        url = CLOUDFLARE_BGE_URL.format(
            account_id=self.account_id,
            model=self.model,
        )

        payload = json.dumps(
            {
                "text": texts,
                "pooling": "cls",
            }
        ).encode("utf-8")

        request = urllib.request.Request(
            url,
            data=payload,
            headers={
                "Authorization": f"Bearer {self.api_token}",
                "Content-Type": "application/json",
            },
            method="POST",
        )

        try:
            with urllib.request.urlopen(
                request,
                timeout=self.timeout,
            ) as response:
                response_data = json.loads(response.read().decode("utf-8"))

        except urllib.error.HTTPError as exc:
            status = exc.code

            if status in (401, 403):
                raise EmbeddingError(
                    "Cloudflare authentication failed. Check the API token."
                ) from exc

            if status == 429:
                raise EmbeddingError(
                    "Cloudflare Workers AI rate or usage limit reached."
                ) from exc

            raise EmbeddingError(
                f"Cloudflare embedding request failed (HTTP {status})."
            ) from exc

        except urllib.error.URLError as exc:
            raise EmbeddingError(
                "Cloudflare embedding service is unreachable."
            ) from exc

        except (TimeoutError, OSError):
            raise EmbeddingError(
                "Cloudflare embedding request timed out or failed."
            )

        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            raise EmbeddingError(
                "Cloudflare returned an invalid response."
            ) from exc

        except Exception as exc:
            raise EmbeddingError(
                "Cloudflare embedding service unavailable."
            ) from exc

        if not isinstance(response_data, dict):
            raise EmbeddingError("Cloudflare returned an invalid response.")

        if response_data.get("success") is False:
            raise EmbeddingError("Cloudflare rejected the embedding request.")

        result = response_data.get("result") or {}
        vectors = result.get("data") if isinstance(result, dict) else None

        if not isinstance(vectors, list) or len(vectors) != len(texts):
            raise EmbeddingError(
                "Cloudflare returned an unexpected number of embedding vectors."
            )

        return [
            self._normalize_vector(vector)
            for vector in vectors
        ]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Embed raw document passages in batches without a query prefix."""
        all_vectors: list[list[float]] = []

        for batch in _chunks_of(list(texts), self.batch_size):
            all_vectors.extend(self._embed_batch(batch))

        return all_vectors

    def embed_query(self, text: str) -> list[float]:
        """Embed a search query with the official BGE instruction prefix."""
        vectors = self._embed_batch([format_bge_query(text)])
        return vectors[0]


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

        contents = [
            types.Content(parts=[types.Part.from_text(text=t)])
            for t in texts
        ]
        config = types.EmbedContentConfig(
            output_dimensionality=self.dimensions
        )

        delay = 1.0
        for attempt in range(self.max_retries + 1):
            try:
                result = self._client.models.embed_content(
                    model=self.model,
                    contents=contents,
                    config=config,
                )
                vectors = [
                    list(emb.values)
                    for emb in (result.embeddings or [])
                ]

                if len(vectors) != len(texts):
                    raise EmbeddingError(
                        f"Expected {len(texts)} embedding vectors, "
                        f"got {len(vectors)}."
                    )

                return vectors

            except genai_errors.APIError as exc:
                status = getattr(exc, "code", None)

                if status == 429 and attempt < self.max_retries:
                    time.sleep(delay)
                    delay *= 2
                    continue

                if status in (401, 403):
                    raise EmbeddingError(
                        "Invalid or unauthorized GEMINI_API_KEY."
                    ) from exc

                if status == 404:
                    raise EmbeddingError(
                        f"Embedding model '{self.model}' not found."
                    ) from exc

                if status == 429:
                    raise EmbeddingError(
                        "Gemini embedding quota exceeded. Please retry later."
                    ) from exc

                raise EmbeddingError(
                    f"Gemini embedding request failed ({status})."
                ) from exc

            except EmbeddingError:
                raise

            except Exception as exc:
                raise EmbeddingError(
                    "Gemini embedding service unavailable."
                ) from exc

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