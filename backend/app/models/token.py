"""JWT token blocklist model for logout revocation."""

from app.extensions import db
from app.models.user import PK_TYPE, utc_now


class TokenBlocklist(db.Model):
    """Stores revoked JWT IDs (jti) until they expire."""

    __tablename__ = "token_blocklist"

    id = db.Column(PK_TYPE, primary_key=True, autoincrement=True)
    jti = db.Column(db.String(36), nullable=False, unique=True)
    expires_at = db.Column(db.DateTime, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=utc_now, onupdate=utc_now
    )
