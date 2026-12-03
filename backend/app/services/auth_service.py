"""Authentication business logic."""

from datetime import datetime, timezone

from flask_jwt_extended import create_access_token
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db
from app.models.preference import UserPreference
from app.models.token import TokenBlocklist
from app.models.user import User, utc_now


class DuplicateEmailError(Exception):
    """Raised when registering an email that already exists."""


class InvalidCredentialsError(Exception):
    """Raised when login email or password is incorrect."""


def normalize_email(email: str) -> str:
    """Normalize email addresses consistently for lookup and storage."""
    return email.strip().lower()


def register_user(name: str, email: str, password: str) -> tuple[User, str]:
    """Create a new user, default preferences, and an access token."""
    clean_email = normalize_email(email)
    existing = User.query.filter_by(email=clean_email).first()
    if existing is not None:
        raise DuplicateEmailError("An account with this email already exists.")

    now = utc_now()
    user = User(
        name=name.strip(),
        email=clean_email,
        password_hash=generate_password_hash(password),
        role="user",
        adult_confirmed_at=now,
    )
    preferences = UserPreference(user=user)

    db.session.add(user)
    db.session.add(preferences)
    db.session.commit()

    access_token = create_access_token(identity=str(user.id))
    return user, access_token


def login_user(email: str, password: str) -> tuple[User, str]:
    """Authenticate credentials and return the user with a fresh access token."""
    clean_email = normalize_email(email)
    user = User.query.filter_by(email=clean_email).first()

    if user is None or not check_password_hash(user.password_hash, password):
        raise InvalidCredentialsError("Invalid email or password.")

    access_token = create_access_token(identity=str(user.id))
    return user, access_token


def logout_token(jti: str, exp_timestamp: int) -> None:
    """Add a JWT ID to the blocklist so it cannot be reused."""
    if TokenBlocklist.query.filter_by(jti=jti).first() is not None:
        return

    expires_at = datetime.fromtimestamp(exp_timestamp, tz=timezone.utc).replace(
        tzinfo=None
    )
    entry = TokenBlocklist(jti=jti, expires_at=expires_at)
    db.session.add(entry)
    db.session.commit()
