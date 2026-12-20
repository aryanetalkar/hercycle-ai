"""Advanced retrieval evaluation for the HerCycle medical PDF benchmark."""

import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import create_app
from app.services.rag_service import (
    get_rag_settings,
    build_vector_store,
)
from app.rag.retrieve import retrieve_relevant_chunks


PROJECT_ROOT = Path(__file__).resolve().parents[2]

QUESTIONS_FILE = (
    PROJECT_ROOT / "docs" / "eval" / "medical_pdf_questions.json"
)

RESULTS_FILE = (
    PROJECT_ROOT / "docs" / "eval" / "medical_pdf_retrieval_results.json"
)


def normalize_id(value):
    """Normalize document IDs for reliable comparison."""
    try:
        return int(value)
    except (TypeError, ValueError):
        return value


def normalize_pages(pages):
    """Convert expected page values into a set of page numbers."""
    result = set()

    for page in pages or []:
        if isinstance(page, int):
            result.add(page)

        elif isinstance(page, str):
            result.update(
                int(value)
                for value in re.findall(r"\d+", page)
            )

    return result


def is_relevant(chunk, expected_docs, expected_pages):
    """Check whether a retrieved chunk matches expected evidence."""
    metadata = chunk.get("metadata") or {}

    document_id = normalize_id(metadata.get("document_id"))

    try:
        page = int(metadata.get("page"))
    except (TypeError, ValueError):
        return False

    return (
        document_id in expected_docs
        and page in expected_pages
    )


def average(values):
    """Calculate a safe arithmetic average."""
    return round(sum(values) / len(values), 4) if values else 0


def evaluate_question(store, settings, item):
    """Evaluate retrieval performance for one benchmark question."""

    question = item["question"]
    is_in_scope = item["in_scope"]

    start_time = time.perf_counter()

    retrieval = retrieve_relevant_chunks(
        store,
        question,
        max_distance=settings["max_distance"],
        top_k=settings["top_k"],
        max_keep=settings["max_keep"],
    )

    latency_ms = (time.perf_counter() - start_time) * 1000

    candidates = retrieval["candidates"]
    kept = retrieval["kept"]

    expected_docs = {
        normalize_id(doc_id)
        for doc_id in item.get("expected_document_ids", [])
    }

    expected_pages = normalize_pages(
        item.get("expected_pages", [])
    )

    # Evaluate the top-K retrieval results.
    top_k_results = candidates[:settings["top_k"]]

    top_k_relevance = [
        is_relevant(chunk, expected_docs, expected_pages)
        for chunk in top_k_results
    ]

    # Evaluate the final context passed to answer generation.
    kept_relevance = [
        is_relevant(chunk, expected_docs, expected_pages)
        for chunk in kept
    ]

    retrieved_pages = {
        int(chunk["metadata"]["page"])
        for chunk, relevant in zip(top_k_results, top_k_relevance)
        if relevant
    }

    page_recall = (
        len(retrieved_pages) / len(expected_pages)
        if expected_pages else 0
    )

    first_rank = next(
        (
            rank
            for rank, relevant in enumerate(top_k_relevance, start=1)
            if relevant
        ),
        None,
    )

    precision = (
        sum(top_k_relevance) / len(top_k_results)
        if top_k_results else 0
    )

    mrr = 1 / first_rank if first_rank else 0

    context_recall = (
        len({
            int(chunk["metadata"]["page"])
            for chunk, relevant in zip(kept, kept_relevance)
            if relevant
        }) / len(expected_pages)
        if expected_pages else 0
    )

    if is_in_scope:
        status = "retrieved" if first_rank else "missed"
    else:
        status = "insufficient" if not kept else "retrieved"

    return {
        "id": item["id"],
        "category": item["category"],
        "question": question,
        "in_scope": is_in_scope,
        "expected_pages": sorted(expected_pages),
        "status": status,

        "metrics": {
            "hit": bool(first_rank),
            "precision_at_k": round(precision, 4),
            "recall_at_k": round(min(page_recall, 1), 4),
            "mrr": round(mrr, 4),
            "context_page_recall": round(
                min(context_recall, 1), 4
            ),
            "latency_ms": round(latency_ms, 2),
        },

        "retrieved_count": len(candidates),
        "kept_count": len(kept),

        "retrieved_chunks": [
            {
                "document_id": chunk.get(
                    "metadata", {}
                ).get("document_id"),

                "page": chunk.get(
                    "metadata", {}
                ).get("page"),

                "distance": round(
                    chunk["distance"], 4
                ),

                "relevant": relevant,
            }
            for chunk, relevant in zip(
                top_k_results, top_k_relevance
            )
        ],

        "final_context": [
            {
                "document_id": chunk.get(
                    "metadata", {}
                ).get("document_id"),

                "page": chunk.get(
                    "metadata", {}
                ).get("page"),

                "relevant": relevant,
            }
            for chunk, relevant in zip(
                kept, kept_relevance
            )
        ],
    }


def main():

    with open(
        QUESTIONS_FILE,
        "r",
        encoding="utf-8-sig",
    ) as file:
        benchmark = json.load(file)

    questions = benchmark["questions"]

    app = create_app()

    with app.app_context():

        settings = get_rag_settings(app.config)

        if settings["embedding_provider"] != "bge":
            print("ERROR: This evaluation requires BGE embeddings.")
            return

        print("Loading BGE embeddings and TiDB vector store...")

        store = build_vector_store(settings)

        print("Vector store:", type(store).__name__)
        print("Embedding model:", settings["embedding_model"])
        print("Collection:", settings["collection_name"])
        print("Benchmark questions:", len(questions))

        print("\nStarting Phase H evaluation...\n")

        results = []
        in_scope_results = []
        out_scope_results = []

        for index, item in enumerate(questions, start=1):

            result = evaluate_question(
                store,
                settings,
                item,
            )

            results.append(result)

            if item["in_scope"]:
                in_scope_results.append(result)
            else:
                out_scope_results.append(result)

            print(
                f"[{index}/{len(questions)}] "
                f"{item['id']} - {result['status']} "
                f"({result['metrics']['latency_ms']} ms)"
            )

        # Calculate in-scope metrics.
        in_scope_metrics = {
            "hit_rate": average([
                1 if r["metrics"]["hit"] else 0
                for r in in_scope_results
            ]),

            "precision_at_k": average([
                r["metrics"]["precision_at_k"]
                for r in in_scope_results
            ]),

            "recall_at_k": average([
                r["metrics"]["recall_at_k"]
                for r in in_scope_results
            ]),

            "mrr": average([
                r["metrics"]["mrr"]
                for r in in_scope_results
            ]),

            "context_page_recall": average([
                r["metrics"]["context_page_recall"]
                for r in in_scope_results
            ]),

            "average_latency_ms": average([
                r["metrics"]["latency_ms"]
                for r in results
            ]),
        }

        # Calculate out-of-scope rejection.
        correct_rejections = sum(
            1
            for r in out_scope_results
            if r["status"] == "insufficient"
        )

        out_scope_metrics = {
            "correct_rejections": correct_rejections,
            "total": len(out_scope_results),

            "rejection_rate": average([
                1 if r["status"] == "insufficient" else 0
                for r in out_scope_results
            ]),
        }

        # Category-wise retrieval performance.
        category_metrics = {}

        categories = sorted({
            r["category"] for r in in_scope_results
        })

        for category in categories:

            category_results = [
                r for r in in_scope_results
                if r["category"] == category
            ]

            category_metrics[category] = {
                "questions": len(category_results),

                "hit_rate": average([
                    1 if r["metrics"]["hit"] else 0
                    for r in category_results
                ]),

                "recall_at_k": average([
                    r["metrics"]["recall_at_k"]
                    for r in category_results
                ]),

                "mrr": average([
                    r["metrics"]["mrr"]
                    for r in category_results
                ]),
            }

        summary = {
            "evaluation": "Phase H - Advanced RAG Retrieval",
            "total_questions": len(questions),
            "in_scope_questions": len(in_scope_results),
            "out_of_scope_questions": len(out_scope_results),

            "embedding_provider": settings["embedding_provider"],
            "embedding_model": settings["embedding_model"],
            "collection": settings["collection_name"],

            "document_id": benchmark.get("corpus_document_id"),

            "in_scope_metrics": in_scope_metrics,
            "out_of_scope_metrics": out_scope_metrics,
            "category_metrics": category_metrics,
        }

        report = {
            "summary": summary,
            "results": results,
        }

        RESULTS_FILE.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        with open(
            RESULTS_FILE,
            "w",
            encoding="utf-8",
        ) as file:
            json.dump(
                report,
                file,
                indent=2,
                ensure_ascii=False,
            )

        print("\n========== PHASE H SUMMARY ==========")

        print(
            json.dumps(
                summary,
                indent=2,
                ensure_ascii=False,
            )
        )

        print("\nResults saved to:")
        print(RESULTS_FILE)


if __name__ == "__main__":
    main()