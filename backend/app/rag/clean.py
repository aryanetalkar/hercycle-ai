"""Clean extracted PDF page text without altering medical meaning."""

from collections import Counter
import re


def _detect_repeated_edge_lines(pages: list[dict]) -> set[str]:
    """Find header/footer lines repeated across at least half of all pages."""
    if len(pages) < 3:
        return set()

    counts: Counter[str] = Counter()
    for p in pages:
        lines = [ln.strip() for ln in p["text"].splitlines() if ln.strip()]
        if not lines:
            continue
        edge_candidates = {lines[0], lines[-1]}
        for candidate in edge_candidates:
            if len(candidate) <= 120:
                counts[candidate] += 1

    threshold = max(2, len(pages) // 2 + 1)
    return {line for line, count in counts.items() if count >= threshold}


def clean_pages(pages: list[dict]) -> list[dict]:
    """Join hyphenated line breaks, strip repeated headers/footers, and collapse whitespace."""
    repeated_edges = _detect_repeated_edge_lines(pages)
    cleaned: list[dict] = []

    for p in pages:
        lines = p["text"].splitlines()
        if repeated_edges:
            lines = [ln for ln in lines if ln.strip() not in repeated_edges]

        text = "\n".join(lines)
        # Join words split across line breaks by hyphens
        text = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", text)
        # Collapse horizontal whitespace and excessive blank lines
        text = re.sub(r"[ \t]+", " ", text)
        text = re.sub(r"\n{3,}", "\n\n", text)
        text = text.strip()

        if text:
            cleaned.append({"page": p["page"], "text": text})

    return cleaned
