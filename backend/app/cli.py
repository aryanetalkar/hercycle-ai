"""Flask CLI commands for administrative setup."""

from io import BytesIO
from pathlib import Path

import click
from flask import Flask
from werkzeug.datastructures import FileStorage
from werkzeug.security import generate_password_hash

from app.extensions import db
from app.models.document import KnowledgeDocument
from app.models.preference import UserPreference
from app.models.user import User, utc_now
from app.rag.ingest import IngestValidationError, ingest_pdf_upload
from app.services.auth_service import normalize_email
from app.services.rag_service import get_rag_settings, migrate_sample_documents


def register_cli_commands(app: Flask) -> None:
    """Register custom Flask CLI commands."""

    @app.cli.command("create-admin")
    @click.option("--name", prompt="Admin name", help="Display name for the admin.")
    @click.option("--email", prompt="Admin email", help="Email address for the admin.")
    @click.option(
        "--password",
        prompt=True,
        hide_input=True,
        confirmation_prompt=True,
        help="Admin password (minimum 8 characters).",
    )
    def create_admin(name: str, email: str, password: str) -> None:
        """Create an admin user account (18+ confirmed)."""
        clean_name = name.strip()
        clean_email = normalize_email(email)

        if len(clean_name) < 2:
            raise click.ClickException("Name must be at least 2 characters.")
        if "@" not in clean_email:
            raise click.ClickException("Please enter a valid email address.")
        if len(password) < 8:
            raise click.ClickException("Password must be at least 8 characters.")

        existing = User.query.filter_by(email=clean_email).first()
        if existing is not None:
            raise click.ClickException(f"A user with email {clean_email} already exists.")

        admin = User(
            name=clean_name,
            email=clean_email,
            password_hash=generate_password_hash(password),
            role="admin",
            adult_confirmed_at=utc_now(),
        )
        pref = UserPreference(user=admin)
        db.session.add(admin)
        db.session.add(pref)
        db.session.commit()

        click.echo(f"Admin user created: {admin.email} (id={admin.id})")

    @app.cli.command("migrate-bge-sample")
    @click.option("--limit", default=2, show_default=True, help="Maximum documents to migrate.")
    def migrate_bge_sample(limit: int) -> None:
        """Re-embed a limited sample of PDFs into medical_knowledge_bge_base_v1_5."""
        docs = KnowledgeDocument.query.order_by(KnowledgeDocument.id.asc()).limit(limit).all()
        if not docs:
            click.echo("No uploaded documents found in knowledge_documents.")
            return

        uploads_dir = (
            Path(app.config.get("STORAGE_DIR", Path(__file__).resolve().parent.parent / "storage"))
            / "uploads"
        )
        settings = get_rag_settings({**app.config, "EMBEDDING_PROVIDER": "bge"})
        result = migrate_sample_documents([d.id for d in docs], uploads_dir, settings)
        click.echo(
            f"Sample migration complete: migrated={len(result['migrated'])}, failed={len(result['failed'])}"
        )

    @app.cli.command("ingest-knowledge")
    def ingest_knowledge() -> None:
        """Ingest the bundled medical reference PDF into the RAG knowledge base."""

        backend_dir = Path(app.root_path).parent
        pdf_path = backend_dir / "knowledge_sources" / "medical_reference.pdf"

        if not pdf_path.exists():
            raise click.ClickException(f"PDF not found: {pdf_path}")

        uploads_dir = (
            Path(app.config.get("STORAGE_DIR", backend_dir / "storage"))
            / "uploads"
        )

        settings = get_rag_settings(app.config)

        click.echo("Starting medical PDF ingestion...")
        click.echo(f"Embedding provider: {settings['embedding_provider']}")
        click.echo(f"Embedding model: {settings['embedding_model']}")

        try:
            file_storage = FileStorage(
                stream=BytesIO(pdf_path.read_bytes()),
                filename=pdf_path.name,
                content_type="application/pdf",
            )

            doc, preview_chunks = ingest_pdf_upload(
                file_storage=file_storage,
                title=(
                    "Comprehensive Women's Menstrual Health and "
                    "Reproductive Wellness: Evidence-Based Medical Knowledge Base"
                ),
                publisher="AI-assisted compilation (generated with Claude)",
                source_url="https://claude.ai/",
                publication_year=None,
                uploaded_by=None,
                uploads_dir=uploads_dir,
                rag_settings=settings,
            )

        except IngestValidationError as exc:
            raise click.ClickException(exc.message) from exc

        click.echo("")
        click.echo("Medical PDF ingestion finished.")
        click.echo(f"Document ID: {doc.id}")
        click.echo(f"Title: {doc.title}")
        click.echo(f"Pages: {doc.page_count}")
        click.echo(f"Chunks: {doc.chunk_count}")
        click.echo(f"Status: {doc.status}")
        click.echo(f"Preview chunks: {len(preview_chunks)}")