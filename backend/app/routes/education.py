"""Public education article endpoints."""

from flask import Blueprint, Response, current_app, jsonify, request

from app.services.education_service import filter_articles, find_article_by_slug
from app.utils.errors import error_response

education_bp = Blueprint("education", __name__)


def _summary_item(article: dict) -> dict:
    return {
        "title": article["title"],
        "slug": article["slug"],
        "category": article["category"],
        "summary": article["summary"],
        "last_reviewed": article["last_reviewed"],
        "review_status": article["review_status"],
        "reference_count": len(article["references"]),
    }


@education_bp.get("")
def list_education() -> tuple[Response, int]:
    """List educational articles with optional ?category= and ?q= filters."""
    articles = current_app.config.get("EDUCATION_ARTICLES", [])
    category = request.args.get("category", "")
    query = request.args.get("q", "")

    matched = filter_articles(articles, category=category, query=query)
    categories = sorted({art["category"] for art in articles})

    return (
        jsonify(
            {
                "items": [_summary_item(a) for a in matched],
                "categories": categories,
                "total": len(matched),
            }
        ),
        200,
    )


@education_bp.get("/<string:slug>")
def get_education_article(slug: str) -> tuple[Response, int]:
    """Return a single validated educational article by slug."""
    articles = current_app.config.get("EDUCATION_ARTICLES", [])
    article = find_article_by_slug(articles, slug)
    if article is None:
        return error_response("NOT_FOUND", "Education article not found.", 404)

    return jsonify({"article": article}), 200
