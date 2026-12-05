"""Marshmallow schemas for period tracking endpoints."""

from marshmallow import Schema, fields, validate


class PeriodCreateSchema(Schema):
    """Validate period creation payload."""

    start_date = fields.Date(required=True)
    end_date = fields.Date(allow_none=True, load_default=None)
    flow = fields.Str(
        allow_none=True,
        load_default=None,
        validate=validate.OneOf(["light", "medium", "heavy"]),
    )
    notes = fields.Str(
        allow_none=True,
        load_default=None,
        validate=validate.Length(max=500),
    )


class PeriodUpdateSchema(Schema):
    """Validate period update payload."""

    start_date = fields.Date()
    end_date = fields.Date(allow_none=True)
    flow = fields.Str(
        allow_none=True,
        validate=validate.OneOf(["light", "medium", "heavy"]),
    )
    notes = fields.Str(allow_none=True, validate=validate.Length(max=500))
