"""Marshmallow schema for user preferences and AI consent."""

from marshmallow import Schema, fields, validate


class UpdatePreferencesSchema(Schema):
    """Validate preference updates."""

    language = fields.Str(validate=validate.OneOf(["en", "hi", "kn"]))
    timezone = fields.Str(validate=validate.Length(min=1, max=64))
    period_reminders = fields.Bool()
    reminder_days_before = fields.Int(validate=validate.Range(min=0, max=14))
    ai_consent = fields.Bool()
    journal_ai_consent = fields.Bool()
