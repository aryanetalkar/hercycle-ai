"""Marshmallow schemas for user profile, password, and account deletion."""

from marshmallow import Schema, ValidationError, fields, pre_load, validate, validates_schema


class UpdateProfileSchema(Schema):
    """Validate profile update payload."""

    name = fields.Str(required=True, validate=validate.Length(min=2, max=80))

    @pre_load
    def strip_name(self, data: dict, **_kwargs) -> dict:
        if isinstance(data, dict) and isinstance(data.get("name"), str):
            return {**data, "name": data["name"].strip()}
        return data


class ChangePasswordSchema(Schema):
    """Validate password change payload."""

    current_password = fields.Str(required=True, validate=validate.Length(min=1, max=128))
    new_password = fields.Str(required=True, validate=validate.Length(min=8, max=128))
    new_password_confirmation = fields.Str(required=True)

    @validates_schema
    def validate_match(self, data: dict, **_kwargs) -> None:
        if data.get("new_password") != data.get("new_password_confirmation"):
            raise ValidationError(
                {"new_password_confirmation": ["New passwords do not match."]}
            )


class DeleteAccountSchema(Schema):
    """Validate account deletion confirmation."""

    password = fields.Str(required=True, validate=validate.Length(min=1, max=128))
