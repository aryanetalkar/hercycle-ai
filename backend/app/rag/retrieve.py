"""Multi-query semantic retrieval with Reciprocal Rank Fusion."""

import re


def _normalize_for_dedup(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip().lower())


def generate_search_queries(question: str) -> list[str]:
    """Generate alternative search queries without an external API."""

    original = question.strip()
    lower = original.lower()

    queries = [original]

    # Menstrual cycle and hormonal health
    if re.search(r"\b(period|menstrual|cycle)\b", lower):
        queries.extend([
            "What causes irregular menstrual cycles and missed periods?",
            "How do hormonal changes affect menstrual cycle regularity?",
            "What medical conditions can cause changes in menstruation?",
        ])

    # Stress and thyroid conditions
    if any(
        term in lower
        for term in ["stress", "thyroid", "hypothyroidism", "hyperthyroidism"]
    ):
        queries.extend([
            "How do psychological stress and thyroid dysfunction affect menstruation?",
            "How do hypothalamic pituitary hormonal changes cause menstrual irregularity?",
            "How can thyroid disorders cause irregular periods or amenorrhea?",
        ])

    # Menstrual cramps
    if any(term in lower for term in ["cramp", "pain", "dysmenorrhea"]):
        queries.extend([
            "What causes painful menstruation and menstrual cramps?",
            "What is the difference between primary and secondary dysmenorrhea?",
        ])

    # Menstrual hygiene
    if any(term in lower for term in ["hygiene", "tampon", "pad", "cup"]):
        queries.extend([
            "What are the recommended menstrual hygiene practices?",
            "How should menstrual products be used and changed safely?",
        ])

    # Remove duplicate queries while preserving order.
    return list(dict.fromkeys(queries))


def retrieve_relevant_chunks(
    vector_store,
    question: str,
    max_distance: float = 0.45,
    top_k: int = 6,
    max_keep: int = 4,
    where: dict | None = None,
) -> dict:
    """Retrieve multiple query results and combine them using RRF."""

    queries = generate_search_queries(question)

    fused_results = {}

    # Reciprocal Rank Fusion constant.
    rrf_k = 60

    for query in queries:
        query_kwargs = {"n_results": top_k}

        if where:
            query_kwargs["where"] = where

        results = vector_store.query(query, **query_kwargs)

        sorted_results = sorted(
            results,
            key=lambda item: item["distance"],
        )

        for rank, item in enumerate(sorted_results, start=1):
            metadata = item.get("metadata") or {}

            key = (
                metadata.get("document_id"),
                metadata.get("page"),
                metadata.get("chunk_index"),
            )

            if key not in fused_results:
                fused_results[key] = {
                    **item,
                    "rrf_score": 0.0,
                }
            elif item["distance"] < fused_results[key]["distance"]:
                # Keep the best distance found across all search queries.
                fused_results[key]["distance"] = item["distance"]

            fused_results[key]["rrf_score"] += 1 / (rrf_k + rank)

    # Higher RRF score means stronger agreement across searches.
    fused_candidates = sorted(
        fused_results.values(),
        key=lambda item: (
            -item["rrf_score"],
            item["distance"],
        ),
    )

    kept = []
    seen_keys = set()
    seen_texts = set()

    for item in fused_candidates:
        if item["distance"] > max_distance:
            continue

        metadata = item.get("metadata") or {}

        dedup_key = (
            metadata.get("document_id"),
            metadata.get("page"),
            metadata.get("chunk_index"),
        )

        normalized_text = _normalize_for_dedup(
            item.get("text", "")
        )

        if dedup_key in seen_keys:
            continue

        if normalized_text and normalized_text in seen_texts:
            continue

        seen_keys.add(dedup_key)

        if normalized_text:
            seen_texts.add(normalized_text)

        kept.append(item)

        if len(kept) >= max_keep:
            break

    labeled_kept = []

    for idx, item in enumerate(kept, start=1):
        labeled_kept.append({
            "label": f"S{idx}",
            "text": item["text"],
            "metadata": item["metadata"],
            "distance": item["distance"],
        })

    return {
        "candidates": fused_candidates,
        "kept": labeled_kept,
        "queries": queries,
    }
