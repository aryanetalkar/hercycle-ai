"""Shared owner-scoped query helpers to enforce strict user isolation."""

from typing import TypeVar

from app.extensions import db

ModelT = TypeVar("ModelT")


def scoped_select(model: type[ModelT], user_id: int):
    """Return a SQLAlchemy select statement filtered by user_id."""
    return db.select(model).where(model.user_id == user_id)


def get_owned_or_none(model: type[ModelT], record_id: int, user_id: int) -> ModelT | None:
    """Return a record only if it belongs to user_id, otherwise None (for 404)."""
    stmt = db.select(model).where(model.id == record_id, model.user_id == user_id)
    return db.session.execute(stmt).scalar_one_or_none()
