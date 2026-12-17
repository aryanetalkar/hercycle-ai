"""Semantic retrieval, distance-threshold filtering, and deduplication."""

import re


def _normalize_for_dedup(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip().lower())


def retrieve_relevant_chunks(
    vector_store,
    question: str,
    max_distance: float = 0.45,
    top_k: int = 6,
    max_keep: int = 4,
    where: dict | None = None,
) -> dict:
    """Retrieve top_k chunks, filter by cosine distance, deduplicate, and keep <= max_keep."""
    query_kwargs = {"n_results": top_k}
    if where:
        query_kwargs["where"] = where
    candidates = vector_store.query(question, **query_kwargs)

    # Sort by ascending cosine distance (smaller = more similar)
    sorted_candidates = sorted(candidates, key=lambda c: c["distance"])

    kept: list[dict] = []
    seen_keys: set[tuple] = set()
    seen_texts: set[str] = set()

    for item in sorted_candidates:
        if item["distance"] > max_distance:
            continue
        meta = item.get("metadata") or {}
        dedup_key = (meta.get("document_id"), meta.get("page"), meta.get("chunk_index"))
        norm_text = _normalize_for_dedup(item.get("text", ""))
        if dedup_key in seen_keys or (norm_text and norm_text in seen_texts):
            continue
        seen_keys.add(dedup_key)
        if norm_text:
            seen_texts.add(norm_text)
        kept.append(item)
        if len(kept) >= max_keep:
            break

    labeled_kept: list[dict] = []
    for idx, item in enumerate(kept, start=1):
        labeled_kept.append(
            {
                "label": f"S{idx}",
                "text": item["text"],
                "metadata": item["metadata"],
                "distance": item["distance"],
            }
        )

    return {
        "candidates": sorted_candidates,
        "kept": labeled_kept,
    }
