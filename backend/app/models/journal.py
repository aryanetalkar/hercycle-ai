"""Health journal database model."""

from app.extensions import db
from app.models.user import PK_TYPE, utc_now


class HealthJournal(db.Model):
    """Private health journal entry with explicit per-entry AI opt-in."""

    __tablename__ = "health_journal"
    __table_args__ = (
        db.Index("ix_health_journal_user_entry_date", "user_id", "entry_date"),
    )

    id = db.Column(PK_TYPE, primary_key=True, autoincrement=True)
    user_id = db.Column(
        PK_TYPE,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    entry_date = db.Column(db.Date, nullable=False)
    title = db.Column(db.String(120), nullable=False)
    content = db.Column(db.Text, nullable=False)
    include_in_ai = db.Column(
        db.Boolean, nullable=False, default=False, server_default=db.false()
    )
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=utc_now, onupdate=utc_now
    )
