import json

import pytest

from app.rag.embeddings import (
    CLOUDFLARE_BGE_MODEL,
    CloudflareBgeEmbeddings,
    format_bge_query,
)


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return json.dumps(self.payload).encode("utf-8")


def make_vector():
    return [3.0, 4.0] + [0.0] * 766


def make_embedding_client():
    return CloudflareBgeEmbeddings(
        account_id="test-account",
        api_token="test-token",
        dimensions=768,
    )


def test_cloudflare_model_configuration():
    client = make_embedding_client()

    assert client.model == CLOUDFLARE_BGE_MODEL
    assert client.dimensions == 768


def test_cloudflare_embed_query(monkeypatch):
    captured = {}

    def fake_urlopen(request, timeout):
        captured["body"] = json.loads(request.data.decode("utf-8"))
        captured["url"] = request.full_url
        return FakeResponse({
            "success": True,
            "result": {
                "data": [make_vector()],
                "pooling": "cls",
            },
        })

    monkeypatch.setattr(
        "app.rag.embeddings.urllib.request.urlopen",
        fake_urlopen,
    )

    client = make_embedding_client()
    result = client.embed_query("What causes irregular periods?")

    assert len(result) == 768
    assert sum(x * x for x in result) == pytest.approx(1.0)
    assert captured["body"]["pooling"] == "cls"
    assert captured["body"]["text"] == [
        format_bge_query("What causes irregular periods?")
    ]
    assert "@cf/baai/bge-base-en-v1.5" in captured["url"]


def test_cloudflare_embed_documents(monkeypatch):
    captured = {}

    def fake_urlopen(request, timeout):
        captured["body"] = json.loads(request.data.decode("utf-8"))
        return FakeResponse({
            "success": True,
            "result": {
                "data": [make_vector(), make_vector()],
                "pooling": "cls",
            },
        })

    monkeypatch.setattr(
        "app.rag.embeddings.urllib.request.urlopen",
        fake_urlopen,
    )

    client = make_embedding_client()
    results = client.embed_documents([
        "Menstrual cycle basics",
        "Understanding period symptoms",
    ])

    assert len(results) == 2
    assert all(len(vector) == 768 for vector in results)
    assert captured["body"]["text"] == [
        "Menstrual cycle basics",
        "Understanding period symptoms",
    ]
    assert all(
        sum(x * x for x in vector) == pytest.approx(1.0)
        for vector in results
    )


def test_cloudflare_rejects_invalid_dimensions():
    from app.rag.embeddings import EmbeddingError

    with pytest.raises(EmbeddingError):
        CloudflareBgeEmbeddings(
            account_id="test-account",
            api_token="test-token",
            dimensions=384,
        )