# Recipe: datetime and UUID request types

Add `UTCDateTime` and `PublicId` to `core/api/schemas.py` with the first field that needs one ([api.md#field-types](../api.md#field-types)). Pydantic's lax `datetime` and `UUID` accept forms the schema does not publish (Unix times, naive values, UUIDs without hyphens), so these types refuse them.

## Code

```python
import datetime as dt
import re
from typing import Annotated, Final
from uuid import UUID

from pydantic import AfterValidator, BeforeValidator, PlainSerializer, WithJsonSchema
from pydantic_core import PydanticKnownError

from core.api.converters import PublicIdConverter

# RFC 3339, section 5.6: full-date "T" full-time, where the time offset ("Z" or
# +hh:mm) is required; "T" and "Z" may be lowercase. ASCII digits only. A
# request's year is 1000 to 9998: Python's datetime ends at years 1 and 9999,
# and an offset would push 0001-01-01T00:00:00+00:01 past it in UTC.
_YEAR_1000_TO_9998 = r"(?:[1-8][0-9]{3}|9[0-8][0-9]{2}|99[0-8][0-9]|999[0-8])"
DATE_TIME_PATTERN = (
    _YEAR_1000_TO_9998
    + r"-[0-9]{2}-[0-9]{2}[Tt][0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]+)?"
    + r"(?:[Zz]|[+-][0-9]{2}:[0-9]{2})"
)
_DATE_TIME = re.compile(DATE_TIME_PATTERN)
# RFC 9562's hyphenated form, in either case, as the public_id path converter.
_UUID = re.compile(PublicIdConverter.regex)
# Pydantic's own error types, so the fields of a 400 read as for any other type.
_DATETIME_TYPE: Final = "datetime_type"
_DATETIME_PARSING: Final = "datetime_parsing"
_UUID_TYPE: Final = "uuid_type"
_UUID_PARSING: Final = "uuid_parsing"


def _rfc3339_date_time(value: object) -> object:
    # Pydantic would also take a number or a numeric string (a Unix time), a
    # date alone, or a value without a time zone: none is a date-time, which
    # the schema publishes (docs/DECISIONS.md#api-contract). A datetime comes from server code (a
    # model, a response), never from JSON.
    if isinstance(value, dt.datetime):
        return value
    if not isinstance(value, str):
        raise PydanticKnownError(_DATETIME_TYPE)
    if not _DATE_TIME.fullmatch(value):
        raise PydanticKnownError(
            _DATETIME_PARSING,
            {"error": "expected RFC 3339 with a time zone, in years 1000 to 9998"},
        )
    return value


def _as_utc(value: dt.datetime) -> dt.datetime:
    # A request always carries a time zone (_rfc3339_date_time). A naive
    # datetime can only come from server code, and is UTC whatever TIME_ZONE
    # is: with USE_TZ, saving a naive datetime warns and guesses a zone.
    if value.tzinfo is None:
        return value.replace(tzinfo=dt.UTC)
    return value.astimezone(dt.UTC)


def _iso_z(value: dt.datetime) -> str:
    # ISO 8601 in UTC with "Z", microseconds kept, so a client can send the
    # value back (a filter, a comparison) without losing precision; Ninja's
    # renderer, DjangoJSONEncoder, would cut it to milliseconds (docs/DECISIONS.md#api-contract).
    return _as_utc(value).isoformat().replace("+00:00", "Z")


def _hyphenated_uuid(value: object) -> object:
    # Pydantic would also take the form without hyphens, in braces, or as a URN;
    # the schema publishes format "uuid", the hyphenated form.
    if isinstance(value, UUID):
        return value
    if not isinstance(value, str):
        raise PydanticKnownError(_UUID_TYPE)
    if not _UUID.fullmatch(value):
        raise PydanticKnownError(
            _UUID_PARSING, {"error": "expected the hyphenated form"}
        )
    return value


# Use for every datetime field of /api/v1/ (docs/api.md#representation).
UTCDateTime = Annotated[
    dt.datetime,
    BeforeValidator(_rfc3339_date_time),
    AfterValidator(_as_utc),
    PlainSerializer(_iso_z, return_type=str),
    # Ninja publishes a request in "validation" mode and a response in
    # "serialization" mode: a request declares the pattern it must match, and a
    # response is any UTC date-time, which can fall in year 999 or 9999.
    WithJsonSchema(
        {"type": "string", "format": "date-time", "pattern": f"^{DATE_TIME_PATTERN}$"},
        mode="validation",
    ),
    WithJsonSchema({"type": "string", "format": "date-time"}, mode="serialization"),
]

# Use for every id a request sends, such as a related object's public_id
# (docs/api.md#representation). A path id already goes through the converter.
PublicId = Annotated[UUID, BeforeValidator(_hyphenated_uuid)]
```

## Tests to write with it

Through a real endpoint:

- A datetime without a zone, a number, a date alone: 400 `datetime_parsing` or `datetime_type`.
- `2026-11-13T12:00:00-06:00` renders as `2026-11-13T18:00:00Z`, microseconds kept.
- Years 1000 and 9998 pass; 0001 and 9999 are 400.
- A UUID without hyphens, in braces or as a URN: 400 `uuid_parsing`.
- The request schema has the `pattern`; the response schema does not.
