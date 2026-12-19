"""Luna AI chat session and message routes."""

import os

from flask import Blueprint, Response, current_app, jsonify, request
from flask_jwt_extended import get_current_user, jwt_required
from marshmallow import ValidationError

from app.extensions import db, limiter
from app.models.preference import UserPreference
from app.rag.embeddings import EmbeddingError
from app.rag.generate import GenerationError
from app.rag.tidb_vector_store import VectorStoreError
from app.rag.vector_store import VectorStoreError as ChromaVectorStoreError
from app.schemas.chat import ChatMessageCreateSchema, ChatSessionCreateSchema
from app.services.chat_service import (
    create_user_session,
    get_recent_history_for_model,
    get_session_messages,
    get_user_session,
    list_user_sessions,
    save_exchange,
)
from app.services.rag_service import answer_personalized_question, get_rag_settings
from app.utils.errors import error_response

chat_bp = Blueprint("chat", __name__)
session_schema = ChatSessionCreateSchema()
message_schema = ChatMessageCreateSchema()


def _serialize_session(s) -> dict:
    return {
        "id": s.id,
        "title": s.title,
        "created_at": s.created_at.isoformat() + "Z" if s.created_at else None,
        "updated_at": s.updated_at.isoformat() + "Z" if s.updated_at else None,
    }


def _serialize_message(m) -> dict:
    return {
        "id": m.id,
        "role": m.role,
        "content": m.content,
        "sources": m.sources or [],
        "used_personal_context": m.used_personal_context,
        "status": m.status,
        "created_at": m.created_at.isoformat() + "Z" if m.created_at else None,
    }


@chat_bp.get("/sessions")
@jwt_required()
def list_sessions() -> tuple[Response, int]:
    user = get_current_user()
    if user is None:
        return error_response("USER_NOT_FOUND", "User account not found.", 401)

    sessions = list_user_sessions(user.id)
    paid_tier = (
        str(current_app.config.get("GEMINI_PAID_TIER") or os.getenv("GEMINI_PAID_TIER", "false"))
        .strip()
        .lower()
        == "true"
    )
    return (
        jsonify(
            {
                "items": [_serialize_session(s) for s in sessions],
                "gemini_paid_tier": paid_tier,
            }
        ),
        200,
    )


@chat_bp.post("/sessions")
@jwt_required()
def create_session() -> tuple[Response, int]:
    user = get_current_user()
    if user is None:
        return error_response("USER_NOT_FOUND", "User account not found.", 401)

    payload = request.get_json(silent=True) or {}
    try:
        data = session_schema.load(payload)
    except ValidationError as err:
        return error_response(
            "VALIDATION_ERROR",
            "Please fix the highlighted fields.",
            400,
            fields=err.messages,
        )

    session = create_user_session(user.id, title=data["title"])
    return jsonify({"session": _serialize_session(session)}), 201


@chat_bp.delete("/sessions/<int:session_id>")
@jwt_required()
def delete_session(session_id: int) -> tuple[Response, int]:
    user = get_current_user()
    if user is None:
        return error_response("USER_NOT_FOUND", "User account not found.", 401)

    session = get_user_session(session_id, user.id)
    if session is None:
        return error_response("NOT_FOUND", "Chat session not found.", 404)

    db.session.delete(session)
    db.session.commit()
    return jsonify({"message": "Chat session deleted."}), 200


@chat_bp.get("/sessions/<int:session_id>/messages")
@jwt_required()
def list_messages(session_id: int) -> tuple[Response, int]:
    user = get_current_user()
    if user is None:
        return error_response("USER_NOT_FOUND", "User account not found.", 401)

    session = get_user_session(session_id, user.id)
    if session is None:
        return error_response("NOT_FOUND", "Chat session not found.", 404)

    msgs = get_session_messages(session.id, user.id)
    return jsonify({"items": [_serialize_message(m) for m in msgs]}), 200


@chat_bp.post("/sessions/<int:session_id>/messages")
@jwt_required()
@limiter.limit("20 per minute")
def post_message(session_id: int) -> tuple[Response, int]:
    user = get_current_user()
    if user is None:
        return error_response("USER_NOT_FOUND", "User account not found.", 401)

    session = get_user_session(session_id, user.id)
    if session is None:
        return error_response("NOT_FOUND", "Chat session not found.", 404)

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return error_response("INVALID_JSON", "Request body must be valid JSON.", 400)

    try:
        data = message_schema.load(payload)
    except ValidationError as err:
        return error_response(
            "VALIDATION_ERROR",
            "Question must be between 1 and 1000 characters.",
            400,
            fields=err.messages,
        )

    pref = UserPreference.query.filter_by(user_id=user.id).first()
    language = pref.language if pref else "en"
    history = get_recent_history_for_model(session.id, user.id)
    settings = get_rag_settings(current_app.config)

    try:
        result = answer_personalized_question(
            user_id=user.id,
            question=data["content"],
            settings=settings,
            chat_history=history,
            language=language,
        )
    except (
        EmbeddingError,
        VectorStoreError,
        ChromaVectorStoreError,
        GenerationError,
    ) as exc:
        return error_response("RAG_UNAVAILABLE", str(exc), 503)

    user_msg, assistant_msg = save_exchange(session, user.id, data["content"], result)
    return (
        jsonify(
            {
                "user_message": _serialize_message(user_msg),
                "assistant_message": _serialize_message(assistant_msg),
                "personal_categories": result.get("personal_categories", []),
            }
        ),
        201,
    )