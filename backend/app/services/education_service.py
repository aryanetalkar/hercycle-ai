"""Load, validate, and query referenced educational articles."""

import json
from pathlib import Path
import re

SLUG_PATTERN = re.compile(r"^[a-z0-9-]+$")
REQUIRED_FIELDS = {
    "title",
    "slug",
    "category",
    "summary",
    "sections",
    "seek_care_if",
    "references",
    "last_reviewed",
    "review_status",
}


def validate_article(data: dict, source_name: str) -> dict:
    """Validate a single education JSON article structure."""
    if not isinstance(data, dict):
        raise RuntimeError(f"Education file {source_name} must be a JSON object.")

    missing = REQUIRED_FIELDS - set(data.keys())
    if missing:
        raise RuntimeError(
            f"Education file {source_name} is missing fields: {sorted(missing)}"
        )

    slug = data["slug"]
    if not isinstance(slug, str) or not SLUG_PATTERN.match(slug):
        raise RuntimeError(f"Education file {source_name} has invalid slug: {slug!r}")

    if not isinstance(data["sections"], list) or not data["sections"]:
        raise RuntimeError(f"Education file {source_name} must have non-empty sections.")

    for sec in data["sections"]:
        if not isinstance(sec, dict) or not sec.get("heading") or not sec.get("body"):
            raise RuntimeError(f"Education file {source_name} has an invalid section.")

    refs = data["references"]
    if not isinstance(refs, list) or not refs:
        raise RuntimeError(f"Education file {source_name} must have at least one reference.")

    for ref in refs:
        if (
            not isinstance(ref, dict)
            or not ref.get("title")
            or not ref.get("publisher")
            or not str(ref.get("url", "")).startswith("https://")
        ):
            raise RuntimeError(f"Education file {source_name} has an invalid reference.")

    return data


def load_articles(content_dir: Path) -> list[dict]:
    """Load and validate all *.json articles from backend/app/content/."""
    if not content_dir.exists():
        return []

    articles: list[dict] = []
    seen_slugs: set[str] = set()

    for json_path in sorted(content_dir.glob("*.json")):
        try:
            raw = json.loads(json_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise RuntimeError(
                f"Invalid JSON in education file {json_path.name}: {exc}"
            ) from exc

        article = validate_article(raw, json_path.name)
        if article["slug"] in seen_slugs:
            raise RuntimeError(f"Duplicate education slug: {article['slug']}")
        seen_slugs.add(article["slug"])
        articles.append(article)

    return articles


def filter_articles(
    articles: list[dict],
    category: str = "",
    query: str = "",
) -> list[dict]:
    """Filter articles by optional category and case-insensitive search query."""
    cat = category.strip().lower()
    q = query.strip().lower()
    results = []
    for art in articles:
        if cat and art["category"].lower() != cat:
            continue
        if q:
            haystack = " ".join(
                [art["title"], art["summary"], art["category"]]
                + [f"{s['heading']} {s['body']}" for s in art["sections"]]
            ).lower()
            if q not in haystack:
                continue
        results.append(art)
    return results


def find_article_by_slug(articles: list[dict], slug: str) -> dict | None:
    """Safely look up an article by validated slug."""
    if not isinstance(slug, str) or not SLUG_PATTERN.match(slug):
        return None
    for art in articles:
        if art["slug"] == slug:
            return art
    return None
