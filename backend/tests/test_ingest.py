"""Tests for PDF ingestion (extract, clean, chunk), admin RBAC, and CLI."""

import io
from pathlib import Path

from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
import pytest
from werkzeug.security import generate_password_hash

from app import create_app
from app.extensions import db, limiter
from app.models import User
from app.models.user import utc_now
from app.rag.clean import clean_pages
from app.rag.chunk import chunk_pages


def _build_pdf_bytes(page_texts: list[str], encrypt_pw: str | None = None) -> bytes:
    """Create a minimal valid PDF with selectable text using pypdf."""
    writer = PdfWriter()
    for text in page_texts:
        page = writer.add_blank_page(width=612, height=792)
        if text:
            font_dict = DictionaryObject(
                {
                    NameObject("/Type"): NameObject("/Font"),
                    NameObject("/Subtype"): NameObject("/Type1"),
                    NameObject("/BaseFont"): NameObject("/Helvetica"),
                }
            )
            font_ref = writer._add_object(font_dict)
            page[NameObject("/Resources")] = DictionaryObject(
                {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font_ref})}
            )
            safe_text = text.replace("(", "\\(").replace(")", "\\)")
            stream = DecodedStreamObject()
            stream.set_data(f"BT /F1 12 Tf 72 720 Td ({safe_text}) Tj ET".encode("latin-1"))
            page[NameObject("/Contents")] = writer._add_object(stream)
    if encrypt_pw:
        writer.encrypt(encrypt_pw)
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


@pytest.fixture()
def app_and_clients(tmp_path):
    app = create_app(
        "testing",
        config_overrides={
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            "STORAGE_DIR": str(tmp_path),
            "EMBEDDING_PROVIDER": "gemini",
        },
    )
    with app.app_context():
        db.create_all()
        limiter.reset()

        admin = User(
            name="Admin",
            email="admin@example.com",
            password_hash=generate_password_hash("AdminPass123!"),
            role="admin",
            adult_confirmed_at=utc_now(),
        )
        normal = User(
            name="Normal",
            email="user@example.com",
            password_hash=generate_password_hash("UserPass123!"),
            role="user",
            adult_confirmed_at=utc_now(),
        )
        db.session.add_all([admin, normal])
        db.session.commit()

        client = app.test_client()
        admin_tok = client.post(
            "/api/v1/auth/login",
            json={"email": "admin@example.com", "password": "AdminPass123!"},
        ).get_json()["access_token"]
        user_tok = client.post(
            "/api/v1/auth/login",
            json={"email": "user@example.com", "password": "UserPass123!"},
        ).get_json()["access_token"]

        yield app, client, {"Authorization": f"Bearer {admin_tok}"}, {"Authorization": f"Bearer {user_tok}"}, tmp_path
        db.session.remove()
        db.drop_all()


def test_normal_user_gets_403_on_admin_endpoints(app_and_clients):
    _, client, _, user_headers, _ = app_and_clients
    assert client.get("/api/v1/admin/documents", headers=user_headers).status_code == 403
    assert client.post("/api/v1/admin/documents", headers=user_headers).status_code == 403


def test_clean_and_chunk_preserve_page_numbers():
    pages = [
        {"page": 1, "text": "WHO Guide\nMenstrual health educa-\ntion is important.\nPage Footer"},
        {"page": 2, "text": "WHO Guide\nRegular cycle length varies.\nPage Footer"},
        {"page": 3, "text": "WHO Guide\nSeek care for severe pain.\nPage Footer"},
    ]
    cleaned = clean_pages(pages)
    assert "education" in cleaned[0]["text"]
    assert "WHO Guide" not in cleaned[0]["text"]
    assert "Page Footer" not in cleaned[1]["text"]

    chunks = chunk_pages(cleaned, chunk_size=100, chunk_overlap=20)
    assert {c["page"] for c in chunks} == {1, 2, 3}


def test_admin_upload_extract_chunk_duplicate_and_delete(app_and_clients):
    _, client, admin_headers, _, tmp_path = app_and_clients
    pdf_bytes = _build_pdf_bytes(
        [
            "Page one menstrual health education overview with enough characters to extract cleanly.",
            "Page two period pain management and when to seek medical help from a clinician.",
        ]
    )

    res = client.post(
        "/api/v1/admin/documents",
        headers=admin_headers,
        data={
            "title": "Menstrual Health Guide",
            "publisher": "NHS",
            "source_url": "https://www.nhs.uk/conditions/periods/",
            "publication_year": "2025",
            "file": (io.BytesIO(pdf_bytes), "guide.pdf"),
        },
        content_type="multipart/form-data",
    )
    assert res.status_code == 201
    body = res.get_json()
    doc = body["document"]
    assert doc["status"] == "failed"
    assert "GEMINI_API_KEY" in (doc["error_message"] or "")
    assert doc["page_count"] == 2
    assert doc["chunk_count"] >= 2
    assert body["chunks_preview"][0]["page"] == 1
    assert body["chunks_preview"][1]["page"] == 2

    # Duplicate upload returns 409
    dup = client.post(
        "/api/v1/admin/documents",
        headers=admin_headers,
        data={
            "title": "Duplicate",
            "publisher": "NHS",
            "source_url": "https://www.nhs.uk/conditions/periods/",
            "file": (io.BytesIO(pdf_bytes), "guide2.pdf"),
        },
        content_type="multipart/form-data",
    )
    assert dup.status_code == 409

    # Delete removes DB row and stored file
    del_res = client.delete(f"/api/v1/admin/documents/{doc['id']}", headers=admin_headers)
    assert del_res.status_code == 200
    assert list((Path(tmp_path) / "uploads").glob("*.pdf")) == []


def test_upload_rejects_bad_files_without_leaving_partial_files(app_and_clients):
    _, client, admin_headers, _, tmp_path = app_and_clients
    uploads_dir = Path(tmp_path) / "uploads"

    # Non-PDF bytes
    not_pdf = client.post(
        "/api/v1/admin/documents",
        headers=admin_headers,
        data={
            "title": "Text",
            "publisher": "Test",
            "source_url": "https://example.com",
            "file": (io.BytesIO(b"hello world"), "notes.pdf"),
        },
        content_type="multipart/form-data",
    )
    assert not_pdf.status_code == 400

    # Corrupt PDF header
    corrupt = client.post(
        "/api/v1/admin/documents",
        headers=admin_headers,
        data={
            "title": "Corrupt",
            "publisher": "Test",
            "source_url": "https://example.com",
            "file": (io.BytesIO(b"%PDF-1.4 broken bytes"), "corrupt.pdf"),
        },
        content_type="multipart/form-data",
    )
    assert corrupt.status_code == 400

    # Encrypted PDF
    enc_bytes = _build_pdf_bytes(["Secret medical text"], encrypt_pw="1234")
    enc = client.post(
        "/api/v1/admin/documents",
        headers=admin_headers,
        data={
            "title": "Encrypted",
            "publisher": "Test",
            "source_url": "https://example.com",
            "file": (io.BytesIO(enc_bytes), "enc.pdf"),
        },
        content_type="multipart/form-data",
    )
    assert enc.status_code == 400

    # Scanned (blank) PDF
    scanned_bytes = _build_pdf_bytes(["", ""])
    scanned = client.post(
        "/api/v1/admin/documents",
        headers=admin_headers,
        data={
            "title": "Scanned",
            "publisher": "Test",
            "source_url": "https://example.com",
            "file": (io.BytesIO(scanned_bytes), "scan.pdf"),
        },
        content_type="multipart/form-data",
    )
    assert scanned.status_code == 400
    assert "scanned PDF" in scanned.get_json()["error"]["message"]

    # No partial files left behind
    assert list(uploads_dir.glob("*.pdf")) == []


def test_create_admin_cli(app_and_clients):
    app, _, _, _, _ = app_and_clients
    runner = app.test_cli_runner()
    res = runner.invoke(
        args=[
            "create-admin",
            "--name",
            "CLI Admin",
            "--email",
            "cliadmin@example.com",
            "--password",
            "CliAdminPass123!",
        ]
    )
    assert res.exit_code == 0
    assert "Admin user created" in res.output
