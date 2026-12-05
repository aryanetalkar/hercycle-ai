"""Marshmallow schemas for symptoms, moods, and health journal."""

from marshmallow import Schema, ValidationError, fields, pre_load, validate, validates_schema

SYMPTOM_TYPES = [
    "cramps",
    "headache",
    "bloating",
    "acne",
    "fatigue",
    "breast_tenderness",
    "custom",
]

MOOD_TYPES = [
    "happy",
    "sad",
    "stressed",
    "anxious",
    "tired",
    "irritated",
]


class SymptomSchema(Schema):
    """Validate symptom create/update payload."""

    log_date = fields.Date(required=True)
    symptom_type = fields.Str(
        required=True,
        validate=validate.OneOf(SYMPTOM_TYPES),
    )
    custom_name = fields.Str(
        load_default="",
        validate=validate.Length(max=60),
    )
    intensity = fields.Int(
        required=True,
        validate=validate.Range(min=1, max=5),
    )

    @pre_load
    def clean_strings(self, data: dict, **_kwargs) -> dict:
        if not isinstance(data, dict):
            return data
        cleaned = dict(data)
        if isinstance(cleaned.get("custom_name"), str):
            cleaned["custom_name"] = cleaned["custom_name"].strip()
        return cleaned

    @validates_schema
    def validate_custom_name(self, data: dict, **_kwargs) -> None:
        stype = data.get("symptom_type")
        cname = (data.get("custom_name") or "").strip()
        if stype == "custom" and not cname:
            raise ValidationError(
                {"custom_name": ["Please enter a name for your custom symptom."]}
            )
        if stype != "custom":
            data["custom_name"] = ""


class MoodSchema(Schema):
    """Validate mood create/update payload."""

    log_date = fields.Date(required=True)
    mood = fields.Str(
        required=True,
        validate=validate.OneOf(MOOD_TYPES),
    )
    note = fields.Str(
        allow_none=True,
        load_default=None,
        validate=validate.Length(max=300),
    )

    @pre_load
    def clean_note(self, data: dict, **_kwargs) -> dict:
        if isinstance(data, dict) and isinstance(data.get("note"), str):
            stripped = data["note"].strip()
            return {**data, "note": stripped or None}
        return data


class JournalSchema(Schema):
    """Validate health journal create/update payload."""

    entry_date = fields.Date(required=True)
    title = fields.Str(required=True, validate=validate.Length(min=1, max=120))
    content = fields.Str(required=True, validate=validate.Length(min=1, max=10000))
    include_in_ai = fields.Bool(load_default=False)

    @pre_load
    def clean_fields(self, data: dict, **_kwargs) -> dict:
        if not isinstance(data, dict):
            return data
        cleaned = dict(data)
        if isinstance(cleaned.get("title"), str):
            cleaned["title"] = cleaned["title"].strip()
        if isinstance(cleaned.get("content"), str):
            cleaned["content"] = cleaned["content"].strip()
        return cleaned
