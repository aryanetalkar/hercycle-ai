"""User preferences and AI consent database model."""

from app.extensions import db
from app.models.user import PK_TYPE, utc_now


class UserPreference(db.Model):
    """Per-user settings and opt-in AI consent flags."""

    __tablename__ = "user_preferences"
    __table_args__ = (
        db.CheckConstraint(
            "reminder_days_before >= 0 AND reminder_days_before <= 14",
            name="ck_user_preferences_reminder_days",
        ),
    )

    id = db.Column(PK_TYPE, primary_key=True, autoincrement=True)
    user_id = db.Column(
        PK_TYPE,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    language = db.Column(
        db.String(5), nullable=False, default="en", server_default="en"
    )
    timezone = db.Column(
        db.String(64),
        nullable=False,
        default="Asia/Kolkata",
        server_default="Asia/Kolkata",
    )
    period_reminders = db.Column(
        db.Boolean, nullable=False, default=True, server_default=db.true()
    )
    reminder_days_before = db.Column(
        db.SmallInteger, nullable=False, default=2, server_default="2"
    )
    ai_consent = db.Column(
        db.Boolean, nullable=False, default=False, server_default=db.false()
    )
    journal_ai_consent = db.Column(
        db.Boolean, nullable=False, default=False, server_default=db.false()
    )
    consent_updated_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=utc_now, onupdate=utc_now
    )

    user = db.relationship("User", back_populates="preferences")
