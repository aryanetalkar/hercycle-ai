"""Mood log database model."""

from app.extensions import db
from app.models.user import PK_TYPE, utc_now


class Mood(db.Model):
    """Daily mood entry."""

    __tablename__ = "moods"
    __table_args__ = (
        db.UniqueConstraint("user_id", "log_date", "mood", name="uq_moods_user_date_mood"),
    )

    id = db.Column(PK_TYPE, primary_key=True, autoincrement=True)
    user_id = db.Column(
        PK_TYPE,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    log_date = db.Column(db.Date, nullable=False)
    mood = db.Column(
        db.Enum(
            "happy",
            "sad",
            "stressed",
            "anxious",
            "tired",
            "irritated",
            name="mood_type",
        ),
        nullable=False,
    )
    note = db.Column(db.String(300), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=utc_now, onupdate=utc_now
    )
