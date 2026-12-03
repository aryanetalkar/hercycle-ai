"""User database model."""

from datetime import datetime, timezone

from app.extensions import db

PK_TYPE = db.BigInteger().with_variant(db.Integer, "sqlite")


def utc_now() -> datetime:
    """Return current UTC datetime (naive UTC for MySQL DATETIME compatibility)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class User(db.Model):
    """Registered adult user account."""

    __tablename__ = "users"

    id = db.Column(PK_TYPE, primary_key=True, autoincrement=True)
    name = db.Column(db.String(80), nullable=False)
    email = db.Column(db.String(255), nullable=False, unique=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(
        db.Enum("user", "admin", name="user_role"),
        nullable=False,
        default="user",
        server_default="user",
    )
    adult_confirmed_at = db.Column(db.DateTime, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=utc_now, onupdate=utc_now
    )

    preferences = db.relationship(
        "UserPreference",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )

    def to_public_dict(self) -> dict:
        """Return safe user representation without password_hash."""
        return {
            "id": self.id,
            "name": self.name,
            "email": self.email,
            "role": self.role,
            "adult_confirmed_at": (
                self.adult_confirmed_at.isoformat() + "Z"
                if self.adult_confirmed_at
                else None
            ),
            "created_at": (
                self.created_at.isoformat() + "Z" if self.created_at else None
            ),
        }
