"""Unit and model tests for local BAAI/bge-base-en-v1.5 embeddings and token chunking."""

import math
from types import SimpleNamespace

import numpy as np
import pytest

from app.rag.chunk import chunk_pages_by_tokens
from app.rag.embeddings import (
    BGE_DEFAULT_MODEL,
    BGE_DEFAULT_REVISION,
    BGE_DIMENSIONS,
    BGE_MAX_TOKENS,
    BGE_QUERY_INSTRUCTION,
    BgeEmbeddings,
    EmbeddingError,
    format_bge_query,
    resolve_device,
)


def test_query_prefix_helper_and_document_separation():
    assert format_bge_query("PCOS?") == f"{BGE_QUERY_INSTRUCTION}PCOS?"
    assert format_bge_query("  What causes cramps?  ") == (
        f"{BGE_QUERY_INSTRUCTION}What causes cramps?"
    )

    recorded_inputs = []

    class FakeModel:
        def encode(self, texts, **kwargs):
            recorded_inputs.append((list(texts), kwargs.get("normalize_embeddings")))
            return np.array([[1.0] + [0.0] * (BGE_DIMENSIONS - 1) for _ in texts])

    emb = BgeEmbeddings(model=FakeModel())
    emb.embed_documents(["Menstrual cycle overview."])
    emb.embed_query("What is PCOS?")

    assert recorded_inputs[0] == (["Menstrual cycle overview."], True)
    assert recorded_inputs[1] == ([f"{BGE_QUERY_INSTRUCTION}What is PCOS?"], True)


def test_device_fallback_and_offline_error():
    assert resolve_device("cpu") == "cpu"
    assert resolve_device("auto") in ("cpu", "cuda")

    with pytest.raises(EmbeddingError, match="Offline mode enabled"):
        BgeEmbeddings(
            model_name="BAAI/nonexistent-offline-test-model",
            revision="0000000",
            offline_only=True,
        )


def test_real_bge_model_dimensions_norms_singleton_and_token_limit():
    emb1 = BgeEmbeddings(
        model_name=BGE_DEFAULT_MODEL,
        revision=BGE_DEFAULT_REVISION,
        device="cpu",
        offline_only=True,
    )
    emb2 = BgeEmbeddings(
        model_name=BGE_DEFAULT_MODEL,
        revision=BGE_DEFAULT_REVISION,
        device="cpu",
        offline_only=True,
    )
    # Singleton model reuse
    assert emb1._model is emb2._model

    doc_vecs = emb1.embed_documents(
        [
            "Prostaglandins cause uterine muscle contractions during menstruation.",
            "Polycystic ovary syndrome is a hormonal and metabolic condition.",
        ]
    )
    query_vec = emb1.embed_query("What causes period cramps?")

    assert len(doc_vecs) == 2
    for vec in [*doc_vecs, query_vec]:
        assert len(vec) == BGE_DIMENSIONS
        norm = math.sqrt(sum(x * x for x in vec))
        assert abs(norm - 1.0) < 1e-4

    # Token-aware chunking must stay strictly under 512 tokens and preserve page numbers
    long_page = " ".join(["Menstrual health education and cycle tracking."] * 180)
    chunks = chunk_pages_by_tokens(
        pages=[{"page": 4, "text": long_page}],
        tokenizer=emb1.tokenizer,
        target_tokens=350,
        overlap_tokens=50,
        max_tokens=BGE_MAX_TOKENS,
    )
    assert len(chunks) >= 3
    for chunk in chunks:
        assert chunk["page"] == 4
        assert emb1.count_tokens(chunk["text"]) <= BGE_MAX_TOKENS
