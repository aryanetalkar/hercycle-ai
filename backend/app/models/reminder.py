"""Reminder database model."""

from app.extensions import db
from app.models.user import PK_TYPE, utc_now


class Reminder(db.Model):
    """User-configured in-app reminder."""

    __tablename__ = "reminders"
    __table_args__ = (
        db.Index("ix_reminders_user_remind_at", "user_id", "remind_at"),
    )

    id = db.Column(PK_TYPE, primary_key=True, autoincrement=True)
    user_id = db.Column(
        PK_TYPE,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    title = db.Column(db.String(120), nullable=False)
    remind_at = db.Column(db.DateTime, nullable=False)
    repeat_rule = db.Column(
        db.Enum("none", "daily", "weekly", "monthly", name="reminder_repeat_rule"),
        nullable=False,
        default="none",
        server_default="none",
    )
    enabled = db.Column(
        db.Boolean, nullable=False, default=True, server_default=db.true()
    )
    last_dismissed_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=utc_now, onupdate=utc_now
    )
