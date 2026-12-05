"""Tests for education content validation and public education API endpoints."""

import pytest

from app import create_app
from app.services.education_service import validate_article

EXPECTED_SLUGS = {
    "cycle-phases",
    "menstrual-hygiene",
    "period-pain",
    "pcos-pcod",
    "nutrition",
    "exercise-and-yoga",
    "reproductive-health",
}


@pytest.fixture()
def client():
    app = create_app(
        "testing",
        config_overrides={"SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:"},
    )
    return app.test_client()


def test_all_seven_articles_load_with_references_and_review_status(client):
    res = client.get("/api/v1/education")
    assert res.status_code == 200
    data = res.get_json()
    slugs = {item["slug"] for item in data["items"]}
    assert slugs == EXPECTED_SLUGS

    for item in data["items"]:
        assert item["review_status"] == "needs human review"
        assert item["reference_count"] >= 1

        detail = client.get(f"/api/v1/education/{item['slug']}")
        assert detail.status_code == 200
        art = detail.get_json()["article"]
        assert len(art["references"]) >= 1
        assert len(art["seek_care_if"]) >= 1
        for ref in art["references"]:
            assert ref["url"].startswith("https://")


def test_category_filter_and_search(client):
    by_cat = client.get("/api/v1/education?category=Conditions")
    assert by_cat.status_code == 200
    assert [i["slug"] for i in by_cat.get_json()["items"]] == ["pcos-pcod"]

    by_query = client.get("/api/v1/education?q=prostaglandins")
    assert by_query.status_code == 200
    assert [i["slug"] for i in by_query.get_json()["items"]] == ["period-pain"]


def test_unknown_or_unsafe_slug_returns_404(client):
    assert client.get("/api/v1/education/unknown-article").status_code == 404
    assert client.get("/api/v1/education/..%2Fsecret").status_code == 404


def test_startup_validation_rejects_missing_references():
    with pytest.raises(RuntimeError, match="missing fields"):
        validate_article({"title": "Bad"}, "bad.json")
