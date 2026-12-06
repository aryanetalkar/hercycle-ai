"""Marshmallow schemas for Luna AI chat sessions and messages."""

from marshmallow import Schema, fields, pre_load, validate


class ChatSessionCreateSchema(Schema):
    """Validate chat session creation."""

    title = fields.Str(load_default="New Chat", validate=validate.Length(min=1, max=120))

    @pre_load
    def clean_title(self, data: dict, **_kwargs) -> dict:
        if isinstance(data, dict) and isinstance(data.get("title"), str):
            stripped = data["title"].strip()
            return {**data, "title": stripped or "New Chat"}
        return data


class ChatMessageCreateSchema(Schema):
    """Validate user question (1-1000 characters)."""

    content = fields.Str(required=True, validate=validate.Length(min=1, max=1000))

    @pre_load
    def clean_content(self, data: dict, **_kwargs) -> dict:
        if isinstance(data, dict) and isinstance(data.get("content"), str):
            return {**data, "content": data["content"].strip()}
        return data
