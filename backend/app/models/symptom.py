"""Symptom log database model."""

from app.extensions import db
from app.models.user import PK_TYPE, utc_now


class Symptom(db.Model):
    """Daily symptom log with intensity 1-5."""

    __tablename__ = "symptoms"
    __table_args__ = (
        db.UniqueConstraint(
            "user_id",
            "log_date",
            "symptom_type",
            "custom_name",
            name="uq_symptoms_user_date_type_custom",
        ),
        db.CheckConstraint(
            "intensity >= 1 AND intensity <= 5",
            name="ck_symptoms_intensity",
        ),
        db.Index("ix_symptoms_user_log_date", "user_id", "log_date"),
    )

    id = db.Column(PK_TYPE, primary_key=True, autoincrement=True)
    user_id = db.Column(
        PK_TYPE,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    log_date = db.Column(db.Date, nullable=False)
    symptom_type = db.Column(db.String(40), nullable=False)
    custom_name = db.Column(
        db.String(60), nullable=False, default="", server_default=""
    )
    intensity = db.Column(db.SmallInteger, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=utc_now, onupdate=utc_now
    )
