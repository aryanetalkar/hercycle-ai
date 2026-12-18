"""Retrieval-only evaluation for the HerCycle medical PDF benchmark."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import create_app
from app.services.rag_service import (
    get_rag_settings,
    build_vector_store,
)
from app.rag.retrieve import retrieve_relevant_chunks


PROJECT_ROOT = Path(__file__).resolve().parents[2]
QUESTIONS_FILE = PROJECT_ROOT / "docs" / "eval" / "medical_pdf_questions.json"
RESULTS_FILE = PROJECT_ROOT / "docs" / "eval" / "medical_pdf_retrieval_results.json"


def normalize_pages(pages):
    """Convert expected page values into a set of page numbers."""
    result = set()

    for page in pages or []:
        if isinstance(page, int):
            result.add(page)
        elif isinstance(page, str):
            import re
            result.update(int(x) for x in re.findall(r"\d+", page))

    return result


def main():
    with open(QUESTIONS_FILE, "r", encoding="utf-8") as file:
        benchmark = json.load(file)

    questions = benchmark["questions"]

    app = create_app()

    with app.app_context():
        settings = get_rag_settings(app.config)

        if settings["embedding_provider"] != "bge":
            print("ERROR: This evaluation requires BGE embeddings.")
            return

        print("Loading local BGE model and ChromaDB...")
        store = build_vector_store(settings)

        print(f"Collection: {settings['collection_name']}")
        print(f"Questions: {len(questions)}")
        print("\nStarting retrieval evaluation...\n")

        results = []
        in_scope_scores = []
        out_scope_results = []

        for index, item in enumerate(questions, start=1):
            question = item["question"]
            is_in_scope = item["in_scope"]

            retrieval = retrieve_relevant_chunks(
                store,
                question,
                max_distance=settings["max_distance"],
                top_k=settings["top_k"],
                max_keep=settings["max_keep"],
            )

            candidates = retrieval["candidates"]
            kept = retrieval["kept"]

            expected_docs = set(item.get("expected_document_ids", []))
            expected_pages = normalize_pages(item.get("expected_pages", []))

            relevant = []

            for chunk in candidates:
                metadata = chunk.get("metadata") or {}

                doc_id = metadata.get("document_id")
                page = metadata.get("page")

                is_relevant = (
                    doc_id in expected_docs
                    and page is not None
                    and int(page) in expected_pages
                )

                relevant.append(is_relevant)

            if is_in_scope:
                first_rank = next(
                    (rank for rank, match in enumerate(relevant, start=1) if match),
                    None,
                )

                relevant_count = sum(relevant)

                recall = (
                    len({
                        (candidates[i]["metadata"].get("document_id"),
                         int(candidates[i]["metadata"].get("page")))
                        for i, match in enumerate(relevant)
                        if match
                    }) / max(1, len(expected_docs) * len(expected_pages))
                )

                precision = relevant_count / max(1, len(candidates))

                in_scope_scores.append({
                    "hit": 1 if first_rank else 0,
                    "mrr": 1 / first_rank if first_rank else 0,
                    "recall": min(recall, 1),
                    "precision": precision,
                })

                status = "retrieved" if first_rank else "missed"

            else:
                status = "insufficient" if not kept else "retrieved"

                out_scope_results.append({
                    "correct_rejection": not bool(kept)
                })

            result = {
                "id": item["id"],
                "category": item["category"],
                "question": question,
                "expected_pages": item.get("expected_pages", []),
                "status": status,
                "retrieved_count": len(candidates),
                "kept_count": len(kept),
                "retrieved_chunks": [
                    {
                        "document_id": c.get("metadata", {}).get("document_id"),
                        "page": c.get("metadata", {}).get("page"),
                        "distance": round(c["distance"], 4),
                    }
                    for c in candidates
                ],
            }

            results.append(result)

            print(
                f"[{index}/{len(questions)}] "
                f"{item['id']} - {status}"
            )

        def average(values):
            return round(sum(values) / len(values), 4) if values else 0

        summary = {
            "total_questions": len(questions),
            "in_scope_questions": len(in_scope_scores),
            "out_of_scope_questions": len(out_scope_results),
            "in_scope_metrics": {
                "hit_rate": average([x["hit"] for x in in_scope_scores]),
                "precision": average([x["precision"] for x in in_scope_scores]),
                "recall": average([x["recall"] for x in in_scope_scores]),
                "mrr": average([x["mrr"] for x in in_scope_scores]),
            },
            "out_of_scope_metrics": {
                "correct_rejections": sum(
                    x["correct_rejection"] for x in out_scope_results
                ),
                "total": len(out_scope_results),
                "rejection_rate": average([
                    1 if x["correct_rejection"] else 0
                    for x in out_scope_results
                ]),
            },
            "embedding_model": settings["embedding_model"],
            "collection": settings["collection_name"],
        }

        report = {
            "summary": summary,
            "results": results,
        }

        with open(RESULTS_FILE, "w", encoding="utf-8") as file:
            json.dump(report, file, indent=2, ensure_ascii=False)

        print("\n========== EVALUATION SUMMARY ==========")
        print(json.dumps(summary, indent=2))
        print(f"\nResults saved to: {RESULTS_FILE}")


if __name__ == "__main__":
    main()