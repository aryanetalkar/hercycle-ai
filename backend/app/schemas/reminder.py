"""Marshmallow schemas for reminders."""

from marshmallow import Schema, fields, pre_load, validate


class ReminderSchema(Schema):
    """Validate reminder create/update payload."""

    title = fields.Str(required=True, validate=validate.Length(min=1, max=120))
    remind_at = fields.Str(required=True)
    repeat_rule = fields.Str(
        load_default="none",
        validate=validate.OneOf(["none", "daily", "weekly", "monthly"]),
    )
    enabled = fields.Bool(load_default=True)

    @pre_load
    def clean_title(self, data: dict, **_kwargs) -> dict:
        if isinstance(data, dict) and isinstance(data.get("title"), str):
            return {**data, "title": data["title"].strip()}
        return data
