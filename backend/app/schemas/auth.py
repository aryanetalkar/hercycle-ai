"""Marshmallow validation schemas for authentication endpoints."""

from marshmallow import Schema, ValidationError, fields, pre_load, validate, validates_schema


class RegisterSchema(Schema):
    """Validate user registration payload."""

    name = fields.Str(required=True, validate=validate.Length(min=2, max=80))
    email = fields.Email(required=True, validate=validate.Length(max=255))
    password = fields.Str(required=True, validate=validate.Length(min=8, max=128))
    password_confirmation = fields.Str(required=True)
    is_adult = fields.Bool(required=True)

    @pre_load
    def strip_strings(self, data: dict, **_kwargs) -> dict:
        if not isinstance(data, dict):
            return data
        cleaned = dict(data)
        if isinstance(cleaned.get("name"), str):
            cleaned["name"] = cleaned["name"].strip()
        if isinstance(cleaned.get("email"), str):
            cleaned["email"] = cleaned["email"].strip()
        return cleaned

    @validates_schema
    def validate_business_rules(self, data: dict, **_kwargs) -> None:
        errors: dict[str, list[str]] = {}
        if data.get("password") != data.get("password_confirmation"):
            errors["password_confirmation"] = ["Passwords do not match."]
        if data.get("is_adult") is not True:
            errors["is_adult"] = ["You must confirm that you are 18 or older."]
        if errors:
            raise ValidationError(errors)


class LoginSchema(Schema):
    """Validate user login payload."""

    email = fields.Email(required=True, validate=validate.Length(max=255))
    password = fields.Str(required=True, validate=validate.Length(min=1, max=128))

    @pre_load
    def strip_email(self, data: dict, **_kwargs) -> dict:
        if not isinstance(data, dict):
            return data
        cleaned = dict(data)
        if isinstance(cleaned.get("email"), str):
            cleaned["email"] = cleaned["email"].strip()
        return cleaned
