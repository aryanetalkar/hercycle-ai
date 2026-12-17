"""Flask CLI commands for administrative setup."""

from pathlib import Path

import click
from flask import Flask
from werkzeug.security import generate_password_hash

from app.extensions import db
from app.models.document import KnowledgeDocument
from app.models.preference import UserPreference
from app.models.user import User, utc_now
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
