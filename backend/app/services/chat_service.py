"""Chat session, history filtering, and message persistence service."""

from app.extensions import db
from app.models.chat import ChatMessage, ChatSession
from app.models.preference import UserPreference
from app.models.user import utc_now
from app.services.ownership import get_owned_or_none, scoped_select


def list_user_sessions(user_id: int) -> list[ChatSession]:
    stmt = scoped_select(ChatSession, user_id).order_by(
        ChatSession.updated_at.desc(), ChatSession.id.desc()
    )
    return db.session.execute(stmt).scalars().all()


def create_user_session(user_id: int, title: str = "New Chat") -> ChatSession:
    session = ChatSession(user_id=user_id, title=title[:120])
    db.session.add(session)
    db.session.commit()
    return session


def get_user_session(session_id: int, user_id: int) -> ChatSession | None:
    return get_owned_or_none(ChatSession, session_id, user_id)


def get_session_messages(session_id: int, user_id: int) -> list[ChatMessage]:
    stmt = (
        db.select(ChatMessage)
        .where(ChatMessage.session_id == session_id, ChatMessage.user_id == user_id)
        .order_by(ChatMessage.created_at.asc(), ChatMessage.id.asc())
    )
    return db.session.execute(stmt).scalars().all()


def get_recent_history_for_model(session_id: int, user_id: int) -> list[dict]:
    """Return at most 6 recent messages; exclude personalised messages if consent is off."""
    pref = UserPreference.query.filter_by(user_id=user_id).first()
    ai_consent = bool(pref and pref.ai_consent)

    stmt = db.select(ChatMessage).where(
        ChatMessage.session_id == session_id,
        ChatMessage.user_id == user_id,
    )
    if not ai_consent:
        stmt = stmt.where(ChatMessage.used_personal_context.is_(False))

    rows = (
        db.session.execute(
            stmt.order_by(ChatMessage.created_at.desc(), ChatMessage.id.desc()).limit(6)
        )
        .scalars()
        .all()
    )
    rows.reverse()
    return [{"role": m.role, "content": m.content} for m in rows]


def save_exchange(
    session: ChatSession,
    user_id: int,
    question: str,
    result: dict,
) -> tuple[ChatMessage, ChatMessage]:
    """Persist user question and Luna AI reply with sources and status."""
    user_msg = ChatMessage(
        session_id=session.id,
        user_id=user_id,
        role="user",
        content=question,
        used_personal_context=bool(result.get("used_personal_context")),
        status="ok",
    )
    assistant_msg = ChatMessage(
        session_id=session.id,
        user_id=user_id,
        role="assistant",
        content=result["answer"],
        sources=result.get("sources") or [],
        used_personal_context=bool(result.get("used_personal_context")),
        status=result.get("status", "ok"),
    )
    if session.title == "New Chat" and question:
        session.title = question[:80]
    session.updated_at = utc_now()

    db.session.add(user_msg)
    db.session.add(assistant_msg)
    db.session.commit()
    return user_msg, assistant_msg
