"""Shared Pydantic schemas for the Ninja API."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Annotated
from typing import Final
from typing import TypeIs
from uuid import UUID

from ninja import P
from ninja import PathEx
from ninja import Schema
from pydantic import ConfigDict
from pydantic import Field
from pydantic import WithJsonSchema
from pydantic import field_validator
from pydantic import model_validator
from pydantic_core import PydanticCustomError
from pydantic_core import PydanticKnownError

from core.api.converters import PublicIdConverter

# Pydantic's own error type, so the fields of a 400 read as for any other type.
_TOO_SHORT: Final = "too_short"


# The id of a detail path, "/{public_id:id}/": the view takes it as
# `<model>_id: PublicIdPath`. The alias keeps the contract's name, id, without
# an argument that shadows the builtin (guide/path-params/), and the schema
# publishes the pattern the converter matches. PathEx is the type-checker
# spelling of Path[T, P(...)].
PublicIdPath = PathEx[
    Annotated[
        UUID,
        WithJsonSchema({"type": "string", "pattern": f"^{PublicIdConverter.regex}$"}),
    ],
    P(alias="id"),
]


class BaseSchema(Schema):
    """Output/shared schema. Do not set extra='forbid' here.

    Ninja 1.8.0 Schema._run_root_validator calls handler(values) on the raw
    ORM object when extra='forbid', which skips resolve_* and breaks response
    serialization (ninja/schema.py). Keep forbid on input schemas, and on a
    schema Ninja never builds from a model instance, such as ErrorSchema.
    """


# PostgreSQL text cannot store NUL (\x00), and Pydantic has no check for it.
# Django's form fields refuse it with this code and message
# (ProhibitNullCharactersValidator); its model fields do not.
NUL_CODE = "null_characters_not_allowed"
NUL_DETAIL = "Null characters are not allowed."
_STRING_UNICODE: Final = "string_unicode"


def _is_mapping(value: object) -> TypeIs[Mapping[object, object]]:
    return isinstance(value, Mapping)


def _is_collection(
    value: object,
) -> TypeIs[list[object] | tuple[object, ...] | set[object] | frozenset[object]]:
    return isinstance(value, list | tuple | set | frozenset)


def storable_text[T](value: T) -> T:
    """Return value, or raise for text PostgreSQL cannot store, at any depth.

    A NUL, or a lone surrogate (U+D800 to U+DFFF on its own), which a JSON
    escape can carry (RFC 8259, section 8.2): it is not Unicode text, and
    psycopg cannot encode it. Without this check either one is a 500 when the
    row is saved. The walk keeps its own stack, so only the JSON decoder
    limits how deep a value may be.
    """
    pending: list[object] = [value]
    while pending:
        item = pending.pop()
        if isinstance(item, str):
            if "\x00" in item:
                raise PydanticCustomError(NUL_CODE, NUL_DETAIL)
            try:
                item.encode()
            except UnicodeEncodeError:
                raise PydanticKnownError(_STRING_UNICODE) from None
        elif _is_mapping(item):
            pending.extend(item.keys())
            pending.extend(item.values())
        elif _is_collection(item):
            pending.extend(item)
    return value


class InputSchema(Schema):
    # A body key that is not a field is a 400 unknown_field, not a typo ignored.
    # Strings are kept as sent, so maxLength applies to the value the client
    # sent. See docs/api.md#representation and docs/DECISIONS.md#api-contract.
    model_config = ConfigDict(extra="forbid")

    @field_validator("*")
    @classmethod
    def reject_unstorable_text(cls, value: object) -> object:
        # Every field of every input schema; a nested one runs this itself.
        return storable_text(value)


class PatchSchema(InputSchema):
    # A PATCH body: every field has a default and at least one is sent. A PATCH
    # that changes nothing is a client error, so {} is a 400 too_short,
    # Pydantic's error for a dict below its min_length, and a missing body is
    # Pydantic's missing. The schema publishes minProperties: 1. Views read the
    # sent fields with model_dump(exclude_unset=True). A comment, not a
    # docstring: Pydantic would publish a docstring as the description.
    model_config = ConfigDict(json_schema_extra={"minProperties": 1})

    @model_validator(mode="before")
    @classmethod
    def require_a_field(cls, data: object) -> object:
        if data == {}:
            raise PydanticKnownError(
                _TOO_SHORT,
                {"field_type": "Dictionary", "min_length": 1, "actual_length": 0},
            )
        return data


class ErrorSchema(Schema):
    # An error body carries only these keys (core.errors.ErrorBody). A closed
    # model publishes additionalProperties: false, which keeps the 400 oneOf
    # unambiguous: a validation body has "fields", which this schema refuses.
    # extra="forbid" is safe here, unlike on BaseSchema: Ninja never builds an
    # error body from a model instance, so no resolve_* is skipped.
    model_config = ConfigDict(extra="forbid")

    code: str
    detail: str
    extra: dict[str, object] = Field(
        default_factory=dict,
        description="Structured context for some domain errors.",
    )


class ValidationErrorSchema(BaseSchema):
    code: str
    detail: str
    fields: dict[str, object]
