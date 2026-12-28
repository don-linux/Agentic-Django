"""Schemas every app's API shares: request bases, error bodies, error responses."""

import datetime as dt
import math
from collections.abc import Mapping
from typing import Final

from ninja import FilterSchema as NinjaFilterSchema
from ninja import Schema
from pydantic import ConfigDict
from pydantic import Field
from pydantic import field_validator
from pydantic_core import PydanticCustomError
from pydantic_core import PydanticKnownError

_STRING_UNICODE: Final = "string_unicode"
_TIMEZONE_AWARE: Final = "timezone_aware"
_FINITE_NUMBER: Final = "finite_number"


def storable[T](value: T) -> T:
    """Return value, or raise if it cannot be stored or sent back, at any depth.

    Pydantic and Django model fields accept a NUL, a lone surrogate (a JSON escape
    can carry one) and a date-time that leaves the years 1 to 9999 in UTC, and
    PostgreSQL does not: each one is a 500 when the row is saved or read back. NaN
    and Infinity are not JSON, so no client could read them in a response.
    """
    # Not recursive: a JSON body can nest deeper than Python's recursion limit.
    pending: list[object] = [value]
    while pending:
        item = pending.pop()
        if isinstance(item, str):
            _check_text(item)
        elif isinstance(item, dt.datetime):
            _check_datetime(item)
        elif isinstance(item, float) and not math.isfinite(item):
            raise PydanticKnownError(_FINITE_NUMBER)
        elif isinstance(item, Mapping):
            pending += [*item.keys(), *item.values()]
        elif isinstance(item, (list, tuple, set, frozenset)):
            pending += item
    return value


def _check_text(value: str) -> None:
    if "\x00" in value:
        # The code and message of Django's ProhibitNullCharactersValidator.
        code = "null_characters_not_allowed"
        message = "Null characters are not allowed."
        raise PydanticCustomError(code, message)
    try:
        value.encode()
    except UnicodeEncodeError:
        raise PydanticKnownError(_STRING_UNICODE) from None


def _check_datetime(value: dt.datetime) -> None:
    if value.tzinfo is None:
        # Django would guess TIME_ZONE.
        raise PydanticKnownError(_TIMEZONE_AWARE)
    try:
        value.astimezone(dt.UTC)
    except OverflowError:
        code = "datetime_out_of_range"
        message = "Input should be a datetime in the years 1 to 9999, in UTC"
        raise PydanticCustomError(code, message) from None


class InputSchema(Schema):
    # The base of every request body: a key that is not a field is an error, not a
    # typo ignored. Do not forbid extra keys on an output schema: Ninja 1.8.0 then
    # skips its resolve_* methods. A comment, not a docstring: Pydantic publishes a
    # docstring as the schema's description.
    model_config = ConfigDict(extra="forbid")

    _storable = field_validator("*")(storable)


class FilterSchema(NinjaFilterSchema):
    # The base of every list's filters (docs/api.md#filtering-and-ordering).
    _storable = field_validator("*")(storable)


class ErrorSchema(Schema):
    code: str
    detail: str
    extra: dict[str, object] = Field(
        default_factory=dict,
        description="Structured context for some domain errors.",
    )


class FieldErrorSchema(Schema):
    type: str
    loc: list[str | int] = Field(description="Where the value is; the field is last.")
    msg: str


class ValidationErrorSchema(Schema):
    code: str
    detail: str
    errors: list[FieldErrorSchema]


# The errors any operation may answer, for its response= map
# (https://django-ninja.dev/guide/responses/#multiple-response-schemas). Add
# 409: ErrorSchema where a business rule can refuse the request.
ERRORS: dict[int, type[Schema]] = {
    400: ErrorSchema,
    401: ErrorSchema,
    403: ErrorSchema,
    404: ErrorSchema,
    422: ValidationErrorSchema,
    429: ErrorSchema,
}
