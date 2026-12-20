"""Intent-aware multi-query retrieval with weighted Reciprocal Rank Fusion."""

import re


def _normalize_for_dedup(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip().lower())


def generate_search_queries(question: str) -> list[str]:
    """Generate focused alternative queries based on medical intent."""

    original = question.strip()
    lower = original.lower()

    queries = [original]

    # Menstrual cycle day and cycle length.
    if re.search(
        r"\b(day\s*1|first day|cycle length|counted|counting|"
        r"cycle day|menstrual cycle duration)\b",
        lower,
    ):
        queries.extend([
            "Menstrual cycle Day 1 is the first day of menstrual bleeding. "
            "How is cycle length counted from one period to the next?",
            "Definition of the first day of menstruation and calculation "
            "of menstrual cycle length.",
        ])

    # Menstrual cycle phases and physiology.
    elif re.search(
        r"\b(menstrual cycle|period|menstruation|ovulation|"
        r"follicular|luteal)\b",
        lower,
    ):
        queries.extend([
            "What are the phases of the menstrual cycle and their "
            "physiological functions?",
            "How do reproductive hormones regulate the menstrual cycle?",
        ])

    # Reproductive hormones.
    if re.search(
        r"\b(gnrh|fsh|lh|estrogen|oestrogen|progesterone|"
        r"gonadotropin|hormone)\b",
        lower,
    ):
        queries.extend([
            "What are the functions of GnRH, FSH and LH in the "
            "hypothalamic pituitary ovarian axis?",
            "How do FSH and LH regulate ovarian follicle development "
            "and ovulation?",
            "What role does GnRH play in regulating pituitary "
            "FSH and LH secretion?",
        ])

    # Stress and thyroid conditions.
    if any(
        term in lower
        for term in [
            "stress",
            "thyroid",
            "hypothyroidism",
            "hyperthyroidism",
        ]
    ):
        queries.extend([
            "How do psychological stress and thyroid dysfunction "
            "affect menstruation?",
            "How can thyroid disorders cause irregular periods "
            "or amenorrhea?",
            "How do psychosocial stress, cortisol suppression of GnRH, "
            "and thyroid dysfunction affect menstrual cycle regularity?",
            "Functional hypothalamic amenorrhea caused by psychological "
            "stress and thyroid disorders affecting GnRH pulsatility, "
            "ovulation, irregular menstrual cycles and missed periods",
        ])

    # Menstrual cramps.
    if any(
        term in lower
        for term in ["cramp", "pain", "dysmenorrhea"]
    ):
        queries.extend([
            "What causes painful menstruation and menstrual cramps?",
            "What is the difference between primary and "
            "secondary dysmenorrhea?",
        ])

    # Menstrual hygiene.
    if any(
        term in lower
        for term in ["hygiene", "tampon", "pad", "cup"]
    ):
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
    """Retrieve focused queries and combine results using weighted RRF."""

    queries = generate_search_queries(question)

    fused_results = {}

    # RRF ranking constant.
    rrf_k = 60

    # Give the original user question higher importance.
    original_query_weight = 2.0

    for query_index, query in enumerate(queries):

        query_kwargs = {"n_results": top_k}

        if where:
            query_kwargs["where"] = where

        results = vector_store.query(query, **query_kwargs)

        sorted_results = sorted(
            results,
            key=lambda item: item["distance"],
        )

        # Give focused medical queries additional ranking importance.
        if query_index == 0:
            query_weight = original_query_weight

        elif "functional hypothalamic amenorrhea" in query.lower():
            query_weight = 6.0

        else:
            query_weight = 1.0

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

                fused_results[key]["distance"] = item["distance"]

            fused_results[key]["rrf_score"] += (
                query_weight / (rrf_k + rank)
            )

    # Sort by weighted RRF score, then best semantic distance.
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