"""Flask CLI commands for administrative setup."""

import click
from flask import Flask
from werkzeug.security import generate_password_hash

from app.extensions import db
from app.models.preference import UserPreference
from app.models.user import User, utc_now
from app.services.auth_service import normalize_email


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
