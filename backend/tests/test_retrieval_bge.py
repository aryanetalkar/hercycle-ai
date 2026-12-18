"""Phase E tests: BGE semantic retrieval, deduplication, thresholds, and citation accuracy."""

import pytest

from app.rag.embeddings import BGE_DEFAULT_MODEL, BGE_DEFAULT_REVISION, BgeEmbeddings
from app.rag.retrieve import retrieve_relevant_chunks
from app.rag.generate import INSUFFICIENT_INFO_MESSAGE, OUT_OF_DOMAIN_MESSAGE, verify_citations
from app.rag.vector_store import BGE_COLLECTION_NAME, GEMINI_COLLECTION_NAME, MedicalVectorStore
from app.services.rag_service import answer_general_question


@pytest.fixture(scope="module")
def bge_store(tmp_path_factory):
    """Build a persistent BGE ChromaDB store with multi-document medical passages."""
    chroma_dir = tmp_path_factory.mktemp("chroma_phase_e")
    emb = BgeEmbeddings(
        model_name=BGE_DEFAULT_MODEL,
        revision=BGE_DEFAULT_REVISION,
        device="cpu",
        offline_only=True,
    )
    store = MedicalVectorStore(
        chroma_dir=chroma_dir,
        embeddings=emb,
        collection_name=BGE_COLLECTION_NAME,
        embedding_provider="bge",
        embedding_model=BGE_DEFAULT_MODEL,
        model_revision=BGE_DEFAULT_REVISION,
        embedding_dimensions=768,
    )
    store.upsert_chunks_batched(
        document_id=1,
        title="NHS Period Pain Guide",
        publisher="NHS",
        source_url="https://www.nhs.uk/symptoms/period-pain/",
        embedding_model=BGE_DEFAULT_MODEL,
        publication_year=2025,
        chunks=[
            {
                "page": 2,
                "chunk_index": 0,
                "text": "Primary dysmenorrhea is period cramping caused by prostaglandins making uterine muscles contract.",
            },
            {
                "page": 2,
                "chunk_index": 1,
                "text": "Primary dysmenorrhea is period cramping caused by prostaglandins making uterine muscles contract.",
            },  # intentional duplicate text to test deduplication
        ],
    )
    store.upsert_chunks_batched(
        document_id=2,
        title="WHO PCOS Fact Sheet",
        publisher="WHO",
        source_url="https://www.who.int/news-room/fact-sheets/detail/polycystic-ovary-syndrome",
        embedding_model=BGE_DEFAULT_MODEL,
        publication_year=2025,
        chunks=[
            {
                "page": 1,
                "chunk_index": 0,
                "text": "Polycystic ovary syndrome (PCOS) is a hormonal and metabolic condition causing irregular periods and elevated androgens.",
            }
        ],
    )
    store.upsert_chunks_batched(
        document_id=3,
        title="OWH Iron & Nutrition",
        publisher="Office on Women's Health",
        source_url="https://womenshealth.gov/a-z-topics/iron-deficiency-anemia",
        embedding_model=BGE_DEFAULT_MODEL,
        publication_year=2024,
        chunks=[
            {
                "page": 4,
                "chunk_index": 0,
                "text": "Heavy menstrual bleeding can deplete iron stores and lead to iron-deficiency anemia, fatigue, and dizziness.",
            }
        ],
    )
    return store


def test_relevant_question_retrieves_exact_doc_and_page_and_deduplicates(bge_store):
    res = retrieve_relevant_chunks(
        bge_store,
        "What causes primary period cramps?",
        max_distance=0.45,
        top_k=6,
        max_keep=4,
    )
    kept = res["kept"]
    assert len(kept) >= 1
    top = kept[0]
    assert top["metadata"]["document_id"] == 1
    assert top["metadata"]["title"] == "NHS Period Pain Guide"
    assert top["metadata"]["page"] == 2
    assert top["metadata"]["publication_year"] == 2025
    assert top["distance"] <= 0.45

    # Duplicate passage on doc 1 page 2 must be deduplicated
    doc1_texts = [k["text"] for k in kept if k["metadata"]["document_id"] == 1]
    assert len(doc1_texts) == 1


def test_out_of_domain_question_rejected_before_retrieval(bge_store):
    settings = {
        "api_key": "fake",
        "chat_model": "gemini-3.8-flash",
        "embedding_model": BGE_DEFAULT_MODEL,
        "dimensions": 768,
        "chroma_dir": bge_store.chroma_dir,
        "max_distance": 0.45,
        "top_k": 6,
        "max_keep": 4,
    }
    res = answer_general_question(
        "How do I bake a chocolate cake with buttercream?",
        settings,
        vector_store=bge_store,
        gen_client=None,
    )
    assert res["status"] == "insufficient"
    assert res["answer"] == OUT_OF_DOMAIN_MESSAGE
    assert res["sources"] == []
    # The domain gate rejects unrelated questions before vector retrieval.
    assert res["retrieved"] == []


def test_multitopic_and_metadata_filter_and_citation_accuracy(bge_store, monkeypatch):
    # Multi-topic question should retrieve both Period Pain (doc 1) and Iron (doc 3)
    multi = retrieve_relevant_chunks(
        bge_store,
        "What causes period cramps and iron-deficiency fatigue from heavy bleeding?",
        max_distance=0.45,
        top_k=6,
        max_keep=4,
    )
    doc_ids = {k["metadata"]["document_id"] for k in multi["kept"]}
    assert {1, 3}.issubset(doc_ids)

    # Metadata filter restricts search to PCOS doc (document_id == 2)
    filtered = retrieve_relevant_chunks(
        bge_store,
        "irregular periods",
        max_distance=0.55,
        top_k=4,
        where={"document_id": 2},
    )
    assert all(k["metadata"]["document_id"] == 2 for k in filtered["kept"])

    # Citation verification strips fabricated citations and preserves real metadata
    monkeypatch.setattr(
        "app.services.rag_service.generate_grounded_answer",
        lambda **kwargs: "Cramps involve prostaglandins [S1]. Also see [S99].",
    )
    settings = {
        "api_key": "fake",
        "chat_model": "gemini-3.8-flash",
        "embedding_model": BGE_DEFAULT_MODEL,
        "dimensions": 768,
        "chroma_dir": bge_store.chroma_dir,
        "max_distance": 0.45,
        "top_k": 6,
        "max_keep": 4,
    }
    ans = answer_general_question(
        "What causes period cramps?",
        settings,
        vector_store=bge_store,
    )
    assert ans["status"] == "ok"
    assert "[S99]" not in ans["answer"]
    assert ans["sources"][0]["title"] == "NHS Period Pain Guide"
    assert ans["sources"][0]["page"] == 2
    assert ans["sources"][0]["publication_year"] == 2025


def test_missing_source_and_missing_page_never_fabricated():
    kept = [
        {
            "label": "S1",
            "text": "Sample text without page metadata.",
            "metadata": {"document_id": 9},
        }
    ]
    cleaned, sources, status = verify_citations("Fact from source [S1].", kept)
    assert status == "ok"
    assert sources[0]["title"] == "Untitled Document"
    assert sources[0]["source_url"] == ""
    assert sources[0]["page"] is None  # never fabricated as page 1

    # Fabricated-only citation -> insufficient
    bad_text, bad_sources, bad_status = verify_citations("Fact [S4].", kept)
    assert bad_status == "insufficient"
    assert bad_text == INSUFFICIENT_INFO_MESSAGE
    assert bad_sources == []




def test_rrf_keeps_best_distance_for_repeated_chunk():
    class FakeVectorStore:
        def __init__(self):
            self.calls = 0

        def query(self, query, n_results=6):
            self.calls += 1
            distance = 0.40 if self.calls == 1 else 0.20

            return [{
                "text": "Menstrual health information.",
                "metadata": {
                    "document_id": 1,
                    "page": 2,
                    "chunk_index": 0,
                },
                "distance": distance,
            }]

    result = retrieve_relevant_chunks(
        FakeVectorStore(),
        "period health",
        max_distance=0.30,
        top_k=6,
        max_keep=4,
    )

    assert len(result["kept"]) == 1
    assert result["kept"][0]["distance"] == 0.20
