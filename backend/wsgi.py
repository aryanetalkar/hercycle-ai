"""Production WSGI entry point for gunicorn (Linux deployment)."""

from app import create_app

app = create_app("production")
