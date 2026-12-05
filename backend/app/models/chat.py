"""Luna AI chat session and message models."""

from app.extensions import db
from app.models.user import PK_TYPE, utc_now


class ChatSession(db.Model):
    """Conversation thread owned by a user."""

    __tablename__ = "chat_sessions"
    __table_args__ = (
        db.Index("ix_chat_sessions_user_updated_at", "user_id", "updated_at"),
    )

    id = db.Column(PK_TYPE, primary_key=True, autoincrement=True)
    user_id = db.Column(
        PK_TYPE,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    title = db.Column(db.String(120), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=utc_now, onupdate=utc_now
    )

    messages = db.relationship(
        "ChatMessage",
        back_populates="session",
        cascade="all, delete-orphan",
    )


class ChatMessage(db.Model):
    """Individual user or assistant message inside a chat session."""

    __tablename__ = "chat_messages"
    __table_args__ = (
        db.Index("ix_chat_messages_session_created_at", "session_id", "created_at"),
    )

    id = db.Column(PK_TYPE, primary_key=True, autoincrement=True)
    session_id = db.Column(
        PK_TYPE,
        db.ForeignKey("chat_sessions.id", ondelete="CASCADE"),
        nullable=False,
    )
    user_id = db.Column(
        PK_TYPE,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    role = db.Column(
        db.Enum("user", "assistant", name="chat_message_role"),
        nullable=False,
    )
    content = db.Column(db.Text, nullable=False)
    sources = db.Column(db.JSON, nullable=True)
    used_personal_context = db.Column(
        db.Boolean, nullable=False, default=False, server_default=db.false()
    )
    status = db.Column(
        db.Enum("ok", "insufficient", "emergency", "error", name="chat_message_status"),
        nullable=False,
        default="ok",
        server_default="ok",
    )
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=utc_now, onupdate=utc_now
    )

    session = db.relationship("ChatSession", back_populates="messages")
