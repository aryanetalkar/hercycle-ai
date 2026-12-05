"""Period tracking database model."""

from app.extensions import db
from app.models.user import PK_TYPE, utc_now


class Period(db.Model):
    """User-recorded menstrual period entry."""

    __tablename__ = "periods"
    __table_args__ = (
        db.UniqueConstraint("user_id", "start_date", name="uq_periods_user_start_date"),
        db.CheckConstraint(
            "end_date IS NULL OR end_date >= start_date",
            name="ck_periods_end_after_start",
        ),
    )

    id = db.Column(PK_TYPE, primary_key=True, autoincrement=True)
    user_id = db.Column(
        PK_TYPE,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    start_date = db.Column(db.Date, nullable=False)
    end_date = db.Column(db.Date, nullable=True)
    flow = db.Column(
        db.Enum("light", "medium", "heavy", name="period_flow"),
        nullable=True,
    )
    notes = db.Column(db.String(500), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=utc_now, onupdate=utc_now
    )
