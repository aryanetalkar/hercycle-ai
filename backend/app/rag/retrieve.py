"""Semantic retrieval and distance-threshold filtering (Section 8)."""


def retrieve_relevant_chunks(
    vector_store,
    question: str,
    max_distance: float = 0.45,
    top_k: int = 6,
    max_keep: int = 4,
) -> dict:
    """Retrieve top_k chunks, drop those beyond max_distance, and keep at most max_keep."""
    candidates = vector_store.query(question, n_results=top_k)

    kept: list[dict] = []
    for item in candidates:
        if item["distance"] <= max_distance:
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
        "candidates": candidates,
        "kept": labeled_kept,
    }
