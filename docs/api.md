# API conventions

Rules every endpoint under `/api/v1/` follows. Clients branch on `code`, never on `detail`. Account endpoints under `/_allauth/` belong to django-allauth and follow its own contract ([Out of scope](#out-of-scope-_allauth)).

## Resources and HTTP semantics

### Paths

- Plural nouns, lowercase, with kebab-case static segments: an extra action is a path segment such as `"/{public_id:id}/change-password/"`, never `change_password`. At most one level of nesting (`/projects/{id}/members/`), and `/users/me/` for the current user. Query parameters and JSON keys are `snake_case`. `core/tests/http/test_rest_conventions.py` fails on a route that breaks the naming.
- A detail path is `"/{public_id:id}/"`. The view takes it as `<model>_id: PublicIdPath` (`core.api.schemas`): the alias inside it keeps the contract's `id` without an argument that shadows the builtin `id` ([Ninja: path parameters](https://django-ninja.dev/guide/path-params/)), and the schema publishes the pattern the `public_id` converter matches (`apps/users/api/views.py`).
- Paths always end with `/`. A path without the trailing slash returns 404; it is never redirected. A 301 would make most HTTP clients repeat a `POST` as a `GET` and report success without creating anything (`core.middleware.ApiCommonMiddleware`). Other paths, such as the admin, keep Django's slash redirect.

With `DEBUG=True`, Django raises `RuntimeError` (a 500) for a POST, PUT, PATCH or DELETE without the trailing slash instead of redirecting; `ApiCommonMiddleware` makes it a 404 everywhere. Each app exposes a Ninja `Router` mounted on the one `NinjaAPI` in `config/api.py`, which `config/urls.py` serves under `/api/v1/` ([Ninja: routers](https://django-ninja.dev/guide/routers/)); there is no API root view and no format suffix.

### Methods and status codes

| Method | Success | Notes |
| --- | --- | --- |
| `GET` | 200 | |
| `HEAD`, `OPTIONS` | 200 | Automatic on every route ([below](#head-options-and-405)); `OPTIONS` lists the methods in `Allow` |
| `POST` (create) | 201 | `Location` points to the new resource. Set it from the output schema's `url` field |
| `POST` (action) | 200, or 202 | 202 when the work continues asynchronously |
| `PATCH` | 200 | Partial update; returns the updated resource |
| `PUT` | 200 | Only for a full replacement with every writable field required; otherwise do not declare it, and `PUT` answers 405 |
| `DELETE` | 204 | No body |

Errors use the [error body](#error-body): 400, 401 (with `WWW-Authenticate`), 403, 404 (also for another user's object), 405 (with `Allow`), 406, 409, 415, and 429 (with `Retry-After`).

A request without valid credentials gets 401 with `WWW-Authenticate: X-Session-Token`, never 403: the `AuthenticationError` handler in `core.api.exceptions` sets the header. `core.api.auth.API_AUTH` tries the `X-Session-Token` first and the session cookie second ([Ninja: multiple authenticators](https://django-ninja.dev/guide/authentication/#multiple-authenticators)). The cookie counts for a staff member or a superuser only, as Ninja's `SessionAuthIsStaff` decides; any other session is no credential, a 401. A staff cookie write without a CSRF token is 403 `permission_denied`.

#### HEAD, OPTIONS and 405

`core.api.negotiation.ApiContractMiddleware` answers these for every route under `/api/v1/`, so an operation declares only its real method. Ninja's guide adds them with `api_operation(["HEAD", "OPTIONS"], ...)` per route ([Ninja: handling multiple methods](https://django-ninja.dev/guide/operations/#handling-multiple-methods)), which would repeat every route and publish duplicate `operationId`s.

- The methods come from the operations registered on the API (its OpenAPI document), so a new router needs no entry anywhere. `Allow` lists them in the order `GET, POST, PUT, PATCH, DELETE`, then `HEAD` when there is a `GET`, then `OPTIONS`, the order of Django's `View.http_method_names`. It is sent on the 405 and on `OPTIONS`, as Django and Ninja send it; RFC 9110 (section 10.2.1) requires it on a 405.
- A method the route does not declare is 405 `method_not_allowed` with `Allow`, before the 406 and authentication. A path that matches no route is 404.
- `HEAD` runs the `GET` operation without a body.
- `OPTIONS` is 200 with `Allow`, `Content-Length: 0` and no body, as Django's `View.options()` answers it ([Django: View.options](https://docs.djangoproject.com/en/6.1/ref/class-based-views/base/#django.views.generic.base.View.options)). It needs no credentials, on `docs/` and `schema/` too, because it only lists the methods. A CORS preflight is answered earlier by django-cors-headers.

### Representation

- One resource is a bare JSON object; a list is Ninja's page: `{"items", "count"}` for page numbers, `{"results", "next", "previous"}` with absolute links for a cursor ([Pagination](#pagination)). Why the template keeps these rules: [ADR 0016](decisions/0016-contract-details-the-template-keeps.md).
- Every resource exposes its public UUID as `id` (a string). Integer primary keys never leave the server, including `/_allauth/` payloads (`apps.users.adapters.HeadlessAdapter`). Detail URLs use the same UUID (`/api/v1/users/{id}/`); an integer in that position is a plain 404.
- Datetimes are RFC 3339 in UTC with a `Z` suffix, whatever `TIME_ZONE` is. A request sends RFC 3339 with a time zone (`Z` or `+hh:mm`); a value without one, a date alone or a number is a 400, so the server never guesses a zone ([ADR 0017](decisions/0017-request-fields-validate-strictly.md)). Declare datetime fields as `core.api.schemas.UTCDateTime`; a plain `datetime` keeps the offset it was given, loses microseconds in the JSON encoder, and takes a Unix time. Dates are `YYYY-MM-DD` (`core.api.schemas.ISODate`). Clients convert to local time; `TIME_ZONE` only drives date boundaries and reports.
- Decimals are strings, and declared fields are always present (`null`, never omitted).
- `Content-Type: application/json`, without a charset parameter: JSON is UTF-8 by definition.
- Request bodies are `application/json` only: `core.api.parsers.JSONParser.parse_body` answers a non-empty body with another `Content-Type` with 415 `unsupported_media_type` (Ninja itself does not inspect it, [Ninja: request parsers](https://django-ninja.dev/guide/parsers/)), and the schema advertises only JSON. An upload operation takes `File`/`Form` parameters instead of a body, so it accepts multipart ([files.md](files.md#endpoint)).
- A request body key that is not a field of the endpoint is a 400 `validation_error` whose `fields` entry has the code `unknown_field`, not a silently ignored key. That includes the read-only `id` and `url` of a `GET` body sent back in a `PATCH`. A value of the wrong type is a 400 too (a number for a string field is `string_type`), and strings are stored as sent, without trimming, so `maxLength` counts every character the client sent.
- A `PATCH` body is required and sends at least one field (`core.api.schemas.PatchSchema`, published as `minProperties: 1`): a missing body is a 400 `validation_error` with `missing` under `fields.non_field_errors`, and `{}` one with `too_short`. Each field stays optional, and the operation changes only the fields sent ([ADR 0016](decisions/0016-contract-details-the-template-keeps.md)).
- Content negotiation uses the `Accept` header only ([RFC 9110, section 12.5.1](https://www.rfc-editor.org/rfc/rfc9110#section-12.5.1)). Each operation produces the media types its 2xx responses declare in the schema: JSON for every operation the template ships, HTML for `/api/v1/docs/`, and a file's type for a download that declares one ([files.md](files.md#endpoint)). `ApiContractMiddleware` answers an `Accept` that takes none of them with 406 `not_acceptable`; an operation that declares no content on success, such as a 204, is not negotiated. The order is the one Django and Ninja dispatch in: a path that is not a route is 404 whatever the `Accept`, a method the route lacks is 405, `OPTIONS` answers without negotiating (it has no body), and only then comes the 406, before authentication ([ADR 0015](decisions/0015-options-allow-and-406-follow-django-and-rfc-9110.md)). A media type is not acceptable when the most specific ranges that cover it (`type/subtype` with parameters, then `type/subtype`, `type/*` and `*/*`) all have `q=0`, "not acceptable" (section 12.4.2), so `*/*, application/json;q=0` is 406 on a JSON resource. A range with `q=0` and parameters other than `q` refuses only the variant with those parameters (section 12.5.1, table 5, as Django's `MediaType.match`), so `application/json, application/json;indent=2;q=0` is JSON; above 0, a range covers a media type whatever its parameters. Of two ranges equally specific, one above 0 and one with `q=0`, the media type is acceptable: RFC 9110 does not define that case. `q="0"` and `q = 0` are `q=0` too; `q=00` is not a valid qvalue and, like other weights, is ignored. Every member of the header counts. The server bounds its size: gunicorn joins repeated header lines into one value, and allows at most `limit_request_fields` lines of `limit_request_field_size` bytes each (`docker/prod/gunicorn.conf.py`). A present but empty `Accept` is 406, and so is a range like `*/json`, which RFC 9110 does not allow. `?format=` is ignored like any other unknown query parameter: it never changes a response, and a pagination link keeps it, as it keeps every query parameter. The schema at `/api/v1/schema/` is Ninja's own view and is JSON only (`application/json`); an `Accept` that excludes JSON is 406 ([ADR 0014](decisions/0014-the-schema-and-docs-are-ninja-s-own-views.md)). JSON responses are compact and ignore `; indent=N`, error bodies built outside Ninja included (`core.errors.json_error`); the schema is Ninja's own `JsonResponse`, with spaces. Generate the schema file with `python manage.py export_openapi_schema --settings config.settings.test --api config.api.api --indent 2 > docs/openapi.json`, the command `scripts/check.sh` compares byte for byte.

`apps.users.adapters.HeadlessAdapter` overrides `get_user_dataclass` and `user_as_dataclass` (not `serialize_user`), so allauth's user payload carries the public UUID as `"id"` and its schema stays in sync. The schema at `/api/v1/schema/` and Swagger UI at `/api/v1/docs/` are Ninja's own views, staff-only through `NinjaAPI(docs_decorator=staff_docs_required)` (`core/api/auth.py`), and production fills the schema's `servers` from `ALLOWED_HOSTS`.

#### Field types

Ninja validates a request with Pydantic in lax mode (`model_validate` on the parsed JSON), which converts between JSON types: `"1"` or `true` for an integer, `0` for a boolean, a Unix time for a datetime. The schema forbids those values and the conformance test sends them, so request fields use these types ([ADR 0017](decisions/0017-request-fields-validate-strictly.md)):

| Value | In a request body | In a query parameter | In a response |
| --- | --- | --- | --- |
| Text | `str`, with the model's `max_length`, and `min_length=1` for `blank=False` | `QueryText` | `str` |
| Integer | `JsonInt`, with the model field's range as `ge` and `le` | `int` | `int` |
| Integer choice | `Annotated[Priority, JsonInteger]` | `Priority` | `Priority` |
| Number | `StrictFloat` (takes an integer too) | `FiniteFloat` | `float` |
| Boolean | `StrictBool` | `bool` | `bool` |
| Datetime | `UTCDateTime` | `UTCDateTime` | `UTCDateTime` |
| Date | `ISODate` | `ISODate` | `ISODate` |
| UUID (a `public_id`) | `PublicId` | `PublicId` | `UUID` |
| Decimal | `Annotated[Decimal, DecimalString(...)]` | `Annotated[Decimal, DecimalString(...)]` | `Annotated[Decimal, DecimalString(...)]` (a string) |

`StrictFloat`, `StrictBool` and `FiniteFloat` are Pydantic's; `JsonInt`, `JsonInteger`, `UTCDateTime`, `ISODate`, `PublicId`, `DecimalString` and `QueryText` are in `core.api.schemas`. `JsonInt` takes any JSON number with a zero fractional part, `2.0` included, which JSON Schema 2020-12 counts as an integer, and refuses `true`, `"2"` and `2.5`; Pydantic's `StrictInt` refuses `2.0`, which the schema allows. An integer states the model field's range, as text states its `max_length`: PostgreSQL's `integer` is 32 bits, and `full_clean()` refuses a value outside it. `DecimalString(max_digits=10, decimal_places=2)` takes the model field's precision: a decimal travels as a string such as `"12.50"`, never as a JSON number, which the parser would read through a float and round, and the request schema publishes the exact `pattern`, so `full_clean()` never refuses a value the schema allows (`negative=True` lets a minus sign through). A response writes it in positional notation, never with an exponent. `JsonInteger` goes on an `IntegerChoices`, an `IntEnum` or an integer `Literal` in a request body, which would otherwise take `true` and `"2"`; text choices need nothing. `QueryText` keeps a NUL out of the SQL, as `InputSchema` does for a body. A query parameter is text, so it keeps the types that parse text: `int` takes `"2"`, and `bool` takes `true`, `false` and Pydantic's other spellings (`1`, `yes`, `on`). `UTCDateTime` takes years 1000 to 9998 in a request, and the request schema publishes that as a `pattern`: Python's `datetime` ends at years 1 and 9999, and an offset would push `0001-01-01T00:00:00+00:01` past it in UTC, a 500. A response is any UTC date-time. `PublicId` takes the hyphenated form only, in either case; Pydantic's `UUID` also takes it without hyphens, in braces, or as a URN. `ConfigDict(strict=True)` is not an option: in Python mode it also refuses the strings a datetime, a date or a UUID arrives as.

An input schema states every rule the model's `full_clean()` checks and a schema can express: `max_length` as `maxLength`, `blank=False` as `minLength` 1. Otherwise `full_clean()` answers 400 to a request the schema allows, which the conformance test reports as a schema-valid request rejected (ST202). Every `InputSchema` also refuses, at any depth, the text PostgreSQL cannot store: a NUL (`null_characters_not_allowed`, Django's code and message) and a lone surrogate, which a JSON escape can carry (Pydantic's `string_unicode`). Either one would be a 500 when the row is saved (`core.api.schemas.storable_text`).

#### Related objects, enums and other types

- **A related object** appears as its `public_id`, a string: `project_id: UUID` with a `resolve_project_id(obj)` that returns `obj.project.public_id`, the relation loaded by the selector's `select_related`. Or it appears as a nested output schema when the client needs its fields. A request sends it as `project_id: PublicId`. The service looks it up in the caller's scoped queryset, so an unknown or invisible id is `ObjectDoesNotExist`, a 404 `not_found` like a detail path: the response does not tell whether the object exists, and schemathesis accepts a 404 for a random id. Such an operation declares 404.
- **A choice** is a Django `TextChoices` or `IntegerChoices` on the model, used as the field type in both schemas, or a `StrEnum` or a `Literal`; an integer one takes `JsonInteger` in a request body ([Field types](#field-types)). The schema publishes the values as an `enum`. A plain `enum.Enum` is not an option: Ninja's encoder writes a member as `str(member)`, `"Color.RED"`, not its value.
- **Not offered yet**, each for a reason; add a type to `core/api/schemas.py`, with tests and a conformance run, before the first field needs it:
  - `time`: Django's JSON encoder cuts it to milliseconds and fails with a 500 on a time with a zone, which Pydantic accepts (`"12:00:00Z"`).
  - `timedelta`: Pydantic also takes a number of seconds for it, which the schema does not declare.
  - Email: Pydantic's `EmailStr` needs `email-validator`, which is not installed. A plain `str` checked by the model's `EmailValidator` answers 400 to strings the schema allows.
  - URL: Pydantic's `HttpUrl` normalizes the value (a trailing `/`), so it is not stored as sent.
- **`ModelSchema`** is not used: the contract would follow the model, so a model change would change required fields and types without a schema diff in the review, and it cannot use the types above without overriding each field. Write a `Schema` with explicit fields.
- **Bulk and nested writes** are not offered: one request writes one resource, and a nested object in a request body is a related id. A list body would need an error location per item and a rule for partial failure.
- **Examples** go on the field, `Field(examples=["ACME-1"])`, and Ninja publishes them. schemathesis sends them, so an example must be valid.

### Caching

API responses are `no-store` by default (`core.middleware.ApiNoStoreMiddleware`). A view that serves public, non-personal data may set its own `Cache-Control`; never cache responses that depend on the session.

Server-side caching happens in selectors (`core.cache.read_through`, on Valkey), after authentication, permissions and throttling have run. `cache_page` and the per-site cache middleware are banned: `X-Session-Token` is not in `Vary`, so one user's response would be served to another, and a cache hit would skip permissions and throttles. The rules are in AGENTS.md, "Caching (Valkey)", and the design in [ARCHITECTURE.md](ARCHITECTURE.md#caching).

`ApiNoStoreMiddleware` sits right after `SecurityMiddleware` and the CSP middleware, before CORS, and sends the same headers as allauth's `never_cache`, because shared caches do not treat `X-Session-Token` like `Authorization`.

### Why not RFC 9457

The API keeps `{"code", "detail"}` with `application/json`. `detail` already has the RFC 9457 meaning, and `code` plays the role of `type`. Switching to `application/problem+json` would break clients that match on `application/json`; adding `type`, `title`, or `status` members later would be a compatible change.

## Pagination

- Default: `core.api.pagination.PageNumberPagination`, Ninja's `PageNumberPagination` with a cap on `page` ([Ninja: pagination](https://django-ninja.dev/guide/pagination/)). It is also `NINJA_PAGINATION_CLASS`, so a bare `@paginate` uses it. `?page=` and `?page_size=` (20 by default, at most 100: `NINJA_PAGINATION_PER_PAGE` and `NINJA_MAX_PER_PAGE_SIZE`); the response is Ninja's `{"items", "count"}`. Both parameters are whole numbers of at least 1, and `page` is at most 1000 (`MAX_PAGE`, published as the parameter's `maximum`): anything else (`?page=abc`, `?page=`, `?page=0`, `?page=1001`, `?page_size=-1`) is a `400 validation_error` with the parameter under `fields`, and a `page_size` above 100 is cut to 100, as Ninja does. A page past the last one is a `200` with no items, as in Ninja; `count` tells the client where the list ends. Every page runs `COUNT(*)` plus `OFFSET`, which slows down with depth, hence the cap. Use it for admin-like lists where the total matters. The operation declares `LIST_ERRORS`.
- Opt-in: `@paginate(LimitCursorPagination)` from `core.api.cursor` ([Ninja: CursorPagination](https://django-ninja.dev/guide/pagination/#cursorpagination)) for large or append-heavy tables, feeds, and infinite scroll. Clients follow the `next`/`previous` links (`?cursor=`) and read the page from `results`; there is no `count`, and every page costs the same at any depth. It orders by `-public_id`; a custom `ordering` must be unique and indexed. `page_size` is a whole number of at least 1, as on a page-number list (`CursorIn`; Ninja's own input would turn `0` into `1`). The schema takes any string as a cursor, so a cursor the server did not issue, or one whose position the ordering cannot take, is a `404 not_found`; a client that follows the links never sends one. The operation declares `CURSOR_LIST_ERRORS`. `/api/v1/users/` does not use cursor pagination.
- Opt-in: `core.api.pagination.CachedCountPageNumberPagination` for page-number lists over a large table, where `COUNT(*)` is the expensive query of every page. It caches the total of each query in Valkey for 60 seconds, so `count` and the last page number may lag by up to a minute, or less when the service that writes the model calls `core.cache.invalidate()`. The key is the SQL of the queryset, so each user's or tenant's list has its own total. The rows of a page are never cached, and cursor pages have no count to cache.
- Not offered: limit-offset. Ninja's `LimitOffsetPagination` would add a third pair of list parameters, `limit` and `offset`, for the lists that page numbers and cursors already cover.

## Filtering, search and ordering

A list takes its filters as a `core.api.schemas.BaseFilterSchema`, Ninja's `FilterSchema` with every field through `storable_text`, read from the query string, and its sort order as one parameter limited to a `Literal` ([Ninja: filtering](https://django-ninja.dev/guide/filtering/)):

```python
from typing import Annotated, Literal

from ninja import FilterLookup, Query

from core.api.schemas import BaseFilterSchema, UTCDateTime


class ThingFilter(BaseFilterSchema):
    # A list of lookups is combined with OR: one search box over two columns.
    search: Annotated[str | None, FilterLookup(["name__icontains", "code__iexact"])] = None
    status: Annotated[ThingStatus | None, FilterLookup("status")] = None
    created_after: Annotated[UTCDateTime | None, FilterLookup("created_at__gte")] = None


ThingOrdering = Literal["created_at", "-created_at", "name", "-name"]


@router.get("/", response={200: list[ThingOut], **LIST_ERRORS}, ...)
@paginate(PageNumberPagination)
def things_list(
    request: HttpRequest,
    filters: Query[ThingFilter],
    ordering: ThingOrdering = "-created_at",
) -> QuerySet[Thing]:
    return thing_list(
        user=request_user(request, User),
        where=filters.get_filter_expression(),
        ordering=ordering,
    )
```

- The view passes the selector a Django `Q` from `get_filter_expression()`, never the `FilterSchema`: only `api/` imports Ninja (the `api-framework-in-api-layer` import contract). The selector scopes the queryset to the caller first, so a filter can only narrow it, then applies `where` and `order_by(ordering, "-id")`. The primary key breaks ties, so pages stay stable.
- Never pass a client's string to `order_by()`. The `Literal` lets through only the listed fields, and anything else is a 400 `literal_error` under `fields.ordering`.
- The field types are those of a query parameter ([Field types](#field-types)), and `BaseFilterSchema` keeps a NUL out of the SQL, as `InputSchema` does for a body. A free-text parameter outside a filter schema is `QueryText`.
- Every filter and every ordering a client may choose needs an index ([ARCHITECTURE.md#indexes](ARCHITECTURE.md#indexes)). Add the list operation's selector to `LIST_SELECTORS` in `core/tests/ninja/test_list_indexes.py`, once per ordering: that test checks the ordering, and the review checks the filters.
- An unknown query parameter is still ignored ([ADR 0016](decisions/0016-contract-details-the-template-keeps.md)): a misspelled filter filters nothing.

## Idempotent retries

A mobile client retries a `POST` when the response is lost, so a create endpoint that clients may retry must not create the resource twice:

- The client sends an `Idempotency-Key` header, a UUID it generates once per logical operation. Alternatively the resource has a natural unique key, such as an external reference.
- The service stores the key on the resource under a `UniqueConstraint` scoped to the caller (for example `fields=["owner", "idempotency_key"]`), inside `transaction.atomic()`.
- The first call returns `201 Created`. A retry with the same key and the same payload returns the existing resource with `200 OK`.
- The same key with a different payload raises `ConflictError(..., code="idempotency_key_reused")` (409).
- Browsers send a custom header cross-origin only when the server allows it: add `idempotency-key` to `CORS_ALLOW_HEADERS` when the first endpoint uses it.

## Error body

Every error response from an API view has this JSON body:

```json
{"code": "not_found", "detail": "Not Found"}
```

- `code`: a stable `snake_case` identifier listed in [Error codes](#error-codes).
- `detail`: an English message for humans. It can change between releases. It is the text of the code that raised the error: Pydantic for a field, Ninja's exception (or its default 404 and 405 texts), or the title of Django's default error page outside Ninja; the template writes its own only where none of them has one ([ADR 0012](decisions/0012-error-texts-come-from-the-code-that-raises-the-error.md)). A 404 never repeats the exception's message.
- `extra` (optional): structured context for a domain error, for example `{"available": 2}`.

Validation errors (`400`) add `fields`, with one list of `{code, detail}` items per field. Nested schemas keep their nesting, list items are keyed by index, and errors that belong to no single field go under `non_field_errors`. That holds at any depth: when one location has errors of its own and errors under it, such as a dict key that is rejected along with its value, its own go under its `non_field_errors`:

```json
{
  "code": "validation_error",
  "detail": "Invalid input.",
  "fields": {
    "name": [{"code": "string_too_long", "detail": "String should have at most 255 characters"}],
    "address": {"city": [{"code": "missing", "detail": "Field required"}]},
    "non_field_errors": [{"code": "value_error", "detail": "Value error, Cross-field rule failed."}]
  }
}
```

An item from request validation carries Pydantic's error type as `code` and its message as `detail`, unchanged ([Pydantic: validation errors](https://docs.pydantic.dev/latest/errors/validation_errors/)). The one exception is a key that is not a field: Pydantic's `extra_forbidden` is the registered code `unknown_field`. A Django `ValidationError`, such as one from `full_clean()` in a service, keeps Django's own code and message, and `invalid` when it has no code.

### Examples by status

| Status | Example body | Notes |
| --- | --- | --- |
| 400 | `{"code": "parse_error", "detail": "Cannot parse request body"}` | Malformed body; field errors use `validation_error` (above) |
| 401 | `{"code": "not_authenticated", "detail": "Unauthorized"}` | Sent with `WWW-Authenticate: X-Session-Token` |
| 403 | `{"code": "permission_denied", "detail": "Forbidden"}` | Authenticated but not allowed; a CSRF failure says `CSRF check Failed` |
| 404 | `{"code": "not_found", "detail": "Not Found"}` | Also for objects owned by someone else and for a cursor the server did not issue |
| 405 | `{"code": "method_not_allowed", "detail": "Method not allowed"}` | Sent with `Allow` |
| 409 | `{"code": "protected", "detail": "This resource has dependent records and cannot be deleted."}` | Also domain conflicts raised with `ConflictError` |
| 429 | `{"code": "throttled", "detail": "Too many requests."}` | Sent with `Retry-After`, the wait in whole seconds rounded up |

## Domain errors

Services reject a request that breaks a business rule by raising `core.exceptions.ApplicationError` or its subclass `ConflictError`. A request that reaches a service already matched the schema, so a broken rule is never a 400, which says the request does not match the contract ([ADR 0018](decisions/0018-a-business-rule-never-answers-400.md)):

- **409** by default: a conflict with the stored data, such as stock that is not enough or an order that already shipped. `ConflictError` is always 409.
- **403** for a caller who may see the object but not change it ([Permissions](#permissions-and-public-endpoints)), **404** to hide one.
- **410** for an operation past its sunset date, and **412** for a stale `If-Match`, which `core.api.deprecation` and `core.concurrency` raise.

`ApplicationError(..., status_code=400)` raises `ValueError`. The class does not import Django Ninja; `core.api.exceptions` is the only place that turns it into HTTP, with the body that `core.errors.application_error_body` builds:

```python
from core.exceptions import ConflictError

raise ConflictError(
    "Stock is not enough.", code="insufficient_stock", extra={"available": 2}
)
```

The operation declares the status with `CONFLICT_ERRORS` (or `GONE_ERRORS`, `PRECONDITION_ERRORS`), and the conformance test accepts it for a valid request where the contract can answer it: 409 on any operation, 410 on a deprecated one that declares it, 412 on one that takes `If-Match`. The generator cannot know the stored data ([Contract conformance](#contract-conformance)).

The handler also maps Django `ValidationError` (including `full_clean()`) to `400 validation_error`, `ObjectDoesNotExist` to `404 not_found`, and `ProtectedError`/`RestrictedError` to `409 protected`. `full_clean()` is the backstop: an input schema states every rule it checks that a schema can express ([Field types](#field-types)), and the service checks the others first. `IntegrityError` is not mapped: a constraint that can fail on user input is checked in the service and raised as a `ConflictError`, and `core.db.conflict_on_duplicate` turns the constraint's own refusal into the same error ([duplicates](#duplicates)).

### Duplicates

A unique value that is already used is a conflict with the stored data, not an invalid request: it is a 409, never the 400 that `full_clean()` gives. The schema cannot say that a value must be unused, so a 400 would reject a request the schema allows; the conformance test reports that (ST202), and schemathesis accepts a 409 for it ([ADR 0018](decisions/0018-a-business-rule-never-answers-400.md)). The service checks the value inside its transaction, before `full_clean()`, and raises the registered `already_exists` with the field in `extra`. Then it writes inside `core.db.conflict_on_duplicate`, which names the unique constraint:

```python
from core.db import conflict_on_duplicate
from core.exceptions import ConflictError

DUPLICATE = "A thing with this code already exists."

if Thing.objects.filter(code=code).exists():
    raise ConflictError(DUPLICATE, code="already_exists", extra={"field": "code"})
thing = Thing(code=code)
thing.full_clean()
with conflict_on_duplicate(
    constraint="things_thing_code_uniq", field="code", message=DUPLICATE
):
    thing.save()
```

When two requests pass the check at the same moment, the constraint refuses the second write, and `conflict_on_duplicate` turns that `IntegrityError` into the same 409. It runs the block in a savepoint, so the transaction stays usable, and it converts a unique violation of the constraint it names only (`psycopg.errors.UniqueViolation`, matched by `diag.constraint_name`); any other `IntegrityError` is a bug and stays a 500. Declare the rule as `UniqueConstraint(fields=["code"], name="things_thing_code_uniq")` in `Meta.constraints` rather than `unique=True`, whose constraint PostgreSQL names (`<table>_<column>_key`); a case-insensitive rule is an expression constraint anyway, like the users' email. `full_clean()` still runs between the check and the write: a duplicate committed in the instant between the check and its unique query gets that query's 400. An operation that can create a duplicate declares `CONFLICT_ERRORS` from `core.api.responses`, and so does the delete of a model that `PROTECT` foreign keys point to (`protected`).

## Error codes

Every new code is added to this table in the same PR. Codes are never renamed once released.

| Code | HTTP status | Meaning | Raised by |
| --- | --- | --- | --- |
| `validation_error` | 400 | The body failed validation; see `fields` | Pydantic request schemas, Django `ValidationError` |
| `unknown_field` | 400 | Field-level code inside the `fields` of a `validation_error`: the body has a key that is not a field of this endpoint | Pydantic request schemas with `extra="forbid"` |
| `null_characters_not_allowed` | 400 | Field-level code: a string has a NUL, which PostgreSQL cannot store (Django's code and message) | `core.api.schemas.storable_text`, through `InputSchema`, `BaseFilterSchema` and `QueryText` |
| `invalid` | 400 | Field-level code of a Django `ValidationError` raised without a code | `core.api.exceptions`, for `full_clean()` and other Django validators |
| `parse_error` | 400 | The body is not valid for its content type (for example malformed JSON, or JSON nested too deeply to decode) | Ninja's request body parsing, through `core.api.parsers.JSONParser` |
| `not_authenticated` | 401 | No valid credentials were sent (none, an unknown or expired token, or no session) | Ninja authentication (`core.api.auth`) |
| `permission_denied` | 403 | Authenticated, but not allowed, or a cookie-authenticated write without a valid CSRF token | Ninja `AuthorizationError`, Django `PermissionDenied`, Ninja's CSRF check (also `handler403`), and services that follow [Permissions](#permissions-and-public-endpoints) |
| `not_found` | 404 | The resource does not exist or is not visible to the caller | `Http404`, `ObjectDoesNotExist`, pagination, unknown routes (`handler404`) |
| `method_not_allowed` | 405 | The HTTP method is not supported on this route | `core.api.negotiation.ApiContractMiddleware` |
| `not_acceptable` | 406 | The `Accept` header asks for a format the API does not produce | `core.api.negotiation.ApiContractMiddleware` |
| `unsupported_media_type` | 415 | The request `Content-Type` is not accepted | `core.api.parsers.JSONParser` |
| `throttled` | 429 | Too many requests; retry after `Retry-After` seconds | Ninja throttling |
| `idempotency_key_reused` | 409 | The `Idempotency-Key` was already used with a different payload | Create endpoints that follow [Idempotent retries](#idempotent-retries) |
| `protected` | 409 | The resource has dependent records and cannot be deleted | `ProtectedError`, `RestrictedError` |
| `already_exists` | 409 | A unique value the request sends is already used; `extra.field` names the field | A service's check, or `core.db.conflict_on_duplicate` when the unique constraint refuses the write ([Duplicates](#duplicates)) |
| `gone` | 410 | The operation was deprecated and its sunset date has passed | `core.api.deprecation.deprecate` |
| `precondition_failed` | 412 | `If-Match` does not name the current version of the resource | `core.concurrency.check_if_match` |
| `request_too_large` | 413 | The body is larger than the proxy accepts (`client_max_body_size`) | nginx (`docs/NEXT-STEPS.md`) |
| `bad_request` | 400 | The request was rejected before reaching a view (for example a `Host` not in `ALLOWED_HOSTS`) | `handler400` |
| `server_error` | 500 | Unhandled error; the body never includes exception details | `handler500` |
| `error` | The `HttpError`'s status | An `HttpError` whose status has no registered code, or several (409); nothing in Ninja 1.8.0 or the template raises one | Ninja `HttpError`, coded by status in `core.api.exceptions` |

## Error responses in OpenAPI

The schema documents error responses with the `ErrorSchema` and `ValidationErrorSchema` components (`core/api/schemas.py`):

- `400` → a `oneOf` of `ValidationErrorSchema` (field errors, `fields` present) and `ErrorSchema` (malformed JSON, `parse_error`) for `POST`, `PUT`, and `PATCH`;
- `401` and `403` → `ErrorSchema` on authenticated operations. `401` declares the `WWW-Authenticate` header;
- `404` → `ErrorSchema` for operations with a path parameter, and for cursor lists (a cursor the server did not issue); a page-number list has no 404, since a page past the last one is a `200` with no items;
- `400` → `ValidationErrorSchema` on paginated lists too (a `page`, `page_size` or `cursor` parameter out of its range or type);
- `406` → `ErrorSchema` when the operation only renders JSON;
- `409`, `410` and `412` → `ErrorSchema` on the operations that can answer them ([Domain errors](#domain-errors));
- `415` → `ErrorSchema` on write operations that only parse JSON;
- `429` → `ErrorSchema` when throttles apply (the global ones count), with the `Retry-After` header.

`405` is not listed on every operation: the allowed methods are the operation keys themselves, and a wrong method still returns `method_not_allowed` with `Allow`.

Nothing adds them automatically: each operation spreads the error map that fits it into `response=` ([Ninja: multiple response schemas](https://django-ninja.dev/guide/responses/#multiple-response-schemas)) and passes the same map to `openapi_extra=response_docs(...)` ([Ninja: openapi_extra](https://django-ninja.dev/guide/operations/#openapi_extra)), which adds the descriptions and the headers. The maps live in `core/api/responses.py`; combine them, for example `response={200: ThingOut, **LOOKUP_ERRORS, **WRITE_ERRORS}`:

| Map | Statuses | For |
| --- | --- | --- |
| `PUBLIC_ERRORS` | 406, 429 | Every operation, a public one (`auth=None`) included |
| `READ_ERRORS` | 401, 403, plus `PUBLIC_ERRORS` | Every authenticated operation |
| `LOOKUP_ERRORS` | 404, plus `READ_ERRORS` | An operation with a path id |
| `PAGE_ERRORS` | 400 | A page-number list; a public list spreads `{**PUBLIC_ERRORS, **PAGE_ERRORS}` |
| `LIST_ERRORS` | `READ_ERRORS` and `PAGE_ERRORS` | An authenticated page-number list |
| `CURSOR_PAGE_ERRORS` | 400, 404 | A cursor list; a public one spreads `{**PUBLIC_ERRORS, **CURSOR_PAGE_ERRORS}` |
| `CURSOR_LIST_ERRORS` | `READ_ERRORS` and `CURSOR_PAGE_ERRORS` | An authenticated cursor list |
| `WRITE_ERRORS` | 400, 415, plus `READ_ERRORS` | `POST`, `PUT` and `PATCH` |
| `CONFLICT_ERRORS` | 409 | A business rule, a duplicate, or a delete that `PROTECT` refuses |
| `GONE_ERRORS` | 410 | A deprecated operation ([Deprecating](#deprecating-endpoints-and-fields)) |
| `PRECONDITION_ERRORS` | 412 | A write that takes `If-Match` ([Optimistic concurrency](#optimistic-concurrency)) |

`response_docs` gives a list's 400, and a cursor list's 404, their own descriptions, and `response_docs(..., etag=True)` documents the `ETag` header of the 200. `core/tests/ninja/test_openapi_responses.py` fails when an operation leaves out the common ones; it knows a paginated list by its `page` or `cursor` parameter. Request and response bodies are separate components: `UserUpdateIn` carries only writable fields, while `UserOut` also has the read-only `id` and `url`. The Swagger UI at `/api/v1/docs/` is staff-only and is not itself an entry in the committed contract.

Every operation sets `operation_id` explicitly to its function's name ([Ninja: operation_id](https://django-ninja.dev/guide/operations/#operation_id)): `<app>_<action>` for the app's own resource (`users_list`, `users_get`, `users_update`), and `<app>_<resource>_<action>` for another one (`users_me_get`, `projects_members_list`), under the app's tag. The action is `list`, `get`, `create`, `update` (a `PATCH`), `delete`, or a verb for an extra action. No operation sets `url_name`, so Ninja names the URL after the function too: `reverse("api:users_get", kwargs={"id": ...})`. A path with several operations has one URL name per operation, and `resolve()` gives the first one registered, so register the `GET` first. `core/tests/ninja/test_api_conventions.py` checks the names.

The schema is Ninja 1.8.0's own output; nothing rewrites it afterwards. Contract details come from documented options: `response=` maps (`core.api.responses`), `openapi_extra` for descriptions and headers, Pydantic `WithJsonSchema` for the path `id` pattern and `json_schema_extra` for `readOnly`, the 400 `oneOf` and the `minProperties: 1` of a `PATCH` body (`core.api.schemas.PatchSchema`).

## Permissions and public endpoints

Scoping comes first: a selector returns only what the caller may see, so another user's object is a 404 and its existence never leaks. A permission check is the second layer, for an object the caller can see but may not change. For example, a member of a project who is not its owner may read it but not delete it. The service raises it with the registered code and its own text ([ADR 0012](decisions/0012-error-texts-come-from-the-code-that-raises-the-error.md)):

```python
from http import HTTPStatus

from core.exceptions import ApplicationError

if project.owner_id != user.pk:
    raise ApplicationError(
        "Only the owner can delete this project.",
        code="permission_denied",
        status_code=HTTPStatus.FORBIDDEN,
    )
```

Every operation already declares 403 (`READ_ERRORS`). Do not raise Django's `PermissionDenied` or Ninja's `AuthorizationError` for a domain rule: the handlers map both to 403 for what Django and Ninja raise themselves, such as Ninja's failed CSRF check, and a domain rule carries its own code and text.

A public operation sets `auth=None` and keeps the API's throttles, so `AnonThrottle` counts by client IP ([Ninja: authentication](https://django-ninja.dev/guide/authentication/)). It answers neither 401 nor 403, so it declares only what it can answer: `response={200: ThingOut, **PUBLIC_ERRORS}` with `openapi_extra=response_docs(PUBLIC_ERRORS)`, and `{**PUBLIC_ERRORS, **PAGE_ERRORS}` for a public list. The published operation has no `security`, and `core/tests/ninja/test_openapi_responses.py` then does not ask it for 401 or 403. A public operation reads only public data, so its selector takes no user.

## Throttling

Global limits are always on: `anon` per client IP (`DJANGO_THROTTLE_ANON_RATE`, default `60/min`) and `user` per authenticated user (`DJANGO_THROTTLE_USER_RATE`, default `600/min`). The defaults are a starting point, not a standard; tune them per project through the environment. A rate is `<number>/<s|m|h|d>` (`60/min`, `1000/hour`), with a count and window above zero; `config.settings.guards.assert_throttle_rates` refuses any other value at startup, in every environment, because a typo would otherwise be a 500 on the first request. A throttled request gets `429` with `Retry-After` and `code` `throttled`.

- Sensitive or expensive operations add a scope: `throttle=[AnonThrottle(), UserThrottle(), ScopedThrottle(scope="orders.checkout")]` from `core.api.throttling`, with the rate registered in `NINJA_DEFAULT_THROTTLE_RATES`. `ScopedThrottle` counts per user, or per client IP when anonymous. An unregistered scope raises `ImproperlyConfigured` when the throttle is built, that is, when the module that declares the operation is imported.
- `throttle=` on a router or operation replaces the API-level throttles instead of adding to them ([Ninja: router and operation level](https://django-ninja.dev/guide/throttling/#router-and-operation-level)), so always list `AnonThrottle()` and `UserThrottle()` with the scoped one.
- Every scoped endpoint has a test that the N+1th call returns `429` `throttled`. A throttle reads its rate once, when it is built, as Ninja's do, so a test does not change rates. The test settings keep every scoped rate of `base.py`, so a scoped endpoint has its real rate under pytest, and raise only `anon` and `user` out of reach. A test of the global limits uses the `throttled_api` fixture, which serves `/api/v1/` from `core/tests/throttled_urls.py`: the routers mounted again on an API with `anon` at `100/min` and `user` at `2/min`.
- The client IP comes from `REMOTE_ADDR` unless a proxy is trusted. In production, `DJANGO_TRUSTED_PROXY_COUNT` (default `1`) sets `TRUSTED_PROXY_COUNT` and allauth's `ALLAUTH_TRUSTED_PROXY_COUNT`, and must equal the number of proxies that append to `X-Forwarded-For`.
- Counters live in the default cache, which is Valkey, shared by every gunicorn worker. While Valkey is unreachable they stop counting instead of failing requests ([security.md](security.md#valkey-outages)).

The client is the `X-Forwarded-For` entry that many trusted proxies from the end (`DJANGO_TRUSTED_PROXY_COUNT`). `core.net.get_client_ip` applies that rule for django-axes (`AXES_CLIENT_IP_CALLABLE`) and for Ninja throttles (`IdentMixin.get_ident` in `core/api/throttling.py`). Both read the Django setting `TRUSTED_PROXY_COUNT`. `core.net` skips blank entries, so a trailing comma (`X-Forwarded-For: 6.6.6.6,`) never yields an empty IP there; with no trusted proxy, or no address in the header, the client is `REMOTE_ADDR`. Behind nginx a trailing comma cannot happen, since `$proxy_add_x_forwarded_for` appends the real address last ([NEXT-STEPS.md](NEXT-STEPS.md)); only a request that reaches Gunicorn directly can send it, and `DOCKER_PROD_DJANGO_BIND=127.0.0.1` keeps Gunicorn off the network.

## Breaking changes

`docs/openapi.json` is the contract. The `lint` job proves it matches the code; on a pull request, the `api-contract` job runs [oasdiff](https://github.com/oasdiff/oasdiff) against the base branch's copy and fails on any change at level `ERR`: a removed path or operation, a removed or newly required request field, a removed required response field, a narrowed type or enum. oasdiff rates a removed request field only `WARN`, but request bodies reject unknown keys (`unknown_field`), so a client that still sends it gets a `400`: `.github/oasdiff-levels.txt` raises `request-property-removed` to `ERR`. Such a change is not made: the template has one API, `/api/v1/`, and no other version ([ADR 0019](decisions/0019-one-api-on-api-v1.md)). The replacement is added next to the old endpoint or field, and the old one is deprecated ([Deprecating endpoints and fields](#deprecating-endpoints-and-fields)). Run it locally before pushing (oasdiff 1.39.0, the version in `ci.yml`):

```bash
git show origin/main:docs/openapi.json > /tmp/openapi-base.json
oasdiff breaking /tmp/openapi-base.json docs/openapi.json --fail-on ERR --severity-levels .github/oasdiff-levels.txt
oasdiff changelog /tmp/openapi-base.json docs/openapi.json    # every change, breaking or not
```

oasdiff compares the schemas behind each `$ref`, so renaming a component (`UserOut`, `ErrorSchema`, `ValidationErrorSchema`, and the like) is not a breaking change. It reports a removed response field only when the field is in its component's `required` list, so every response component lists each property the API always renders: all model fields, including optional ones such as `User.name`. Ninja's page components list theirs: `items` and `count` on a page-number list, and `results`, `next` and `previous` on a cursor list, where `next` and `previous` are `null` at either end. `ErrorSchema.extra` stays optional. Request schemas set `additionalProperties: false`.

## Contract conformance

`docs/openapi.json` says what the API accepts and returns, and `core/tests/test_openapi_conformance.py` checks that the running API keeps that promise. [schemathesis](https://schemathesis.readthedocs.io/) loads the schema the API publishes at `/api/v1/schema/`, which the `lint` check keeps identical to the committed file. It sends every operation generated requests through the WSGI application in the test process:

- A request that is valid by the schema must get a declared status code, and a body, content type and headers that match it.
- A request that violates the schema must be rejected with a 4xx.
- No request may get a 5xx.
- Each operation must refuse a request without credentials, or with a wrong token.

It runs in `scripts/check.sh test` and in the `test` job, in about ten seconds.

- Every run sends the same requests, until Hypothesis or schemathesis is upgraded.
- A new endpoint is covered as soon as it is in the schema. A new detail route also adds a factory to `OWNED_IDS` in that test, which returns the id of an object the caller can see: otherwise every generated request to it is a 404, and its 2xx answers go unchecked.
- Half of the valid requests to a detail route use the caller's own user; the rest use unknown ids.

A failure prints the request as a `curl` command. Fix the server or the schema, whichever is wrong, and regenerate `docs/openapi.json` after a schema change ([Breaking changes](#breaking-changes)).

The test has no exceptions: the API accepts exactly what the schema declares, and every schemathesis check runs ([ADR 0013](decisions/0013-the-api-accepts-exactly-what-its-contract-declares.md)). For a valid request, the positive-data check takes the statuses that depend on state the generator cannot know: its defaults already include 409. The test adds 410 to each deprecated operation that declares it (past its sunset) and 412 to each one that takes `If-Match` (a stale version), read from the served schema by `core/tests/conformance.py`; any other operation that answers 410 or 412 fails ST202 ([ADR 0020](decisions/0020-preconditions-and-removed-operations.md)). Two generation settings are off. `generation.with-security-parameters`: the test sends a real session token, and the `ignored_auth` check still probes without it. `generation.allow-x00`: PostgreSQL text cannot store NUL, so every input schema rejects `\x00` in a string with `null_characters_not_allowed` ([field types](#field-types)). schemathesis documents this setting for servers and drivers that reject NUL bytes ([schemathesis: triage](https://schemathesis.readthedocs.io/en/stable/guides/triage/)). A `pattern` in the schema would be a breaking change for the `api-contract` job. `core/tests/ninja/test_storable_text.py` sends NUL and lone surrogates directly, since schemathesis generates neither.

## Deprecating endpoints and fields

Mobile apps keep calling an endpoint for months after a release replaces it, so an endpoint or field is deprecated before it goes, and clients learn it two ways. Nothing is deprecated today; the pieces ship in `core` ([ADR 0020](decisions/0020-preconditions-and-removed-operations.md)).

**In the schema**, so generated clients flag it at compile time: `deprecated=True` on the route decorator ([Ninja: deprecated](https://django-ninja.dev/guide/operations/#deprecated)), or `Field(deprecated=True)` on a field of an input or output schema, which the schema publishes as `deprecated: true`. A deprecated field stays in the model and in the schema; its replacement is added next to it first.

**In the response**, while the operation is deprecated, `core.api.deprecation.deprecate` sets:

- `Deprecation: @<unix timestamp>` ([RFC 9745](https://www.rfc-editor.org/rfc/rfc9745)): when it was deprecated.
- `Sunset: <HTTP date>` ([RFC 8594](https://www.rfc-editor.org/rfc/rfc8594)): when it stops working, once that date is decided.
- `Link: <https://.../docs/api#...>; rel="deprecation"`: where the replacement is explained.

After the sunset date it raises `410 Gone` with the code `gone` instead, so the operation declares `GONE_ERRORS`. The operation takes Ninja's temporal `response: HttpResponse` argument ([Ninja: setting headers](https://django-ninja.dev/guide/temporal-response/#setting-headers)):

```python
from datetime import UTC, datetime

from core.api.deprecation import deprecate
from core.api.responses import GONE_ERRORS, READ_ERRORS, response_docs

_LEGACY_ERRORS = {**READ_ERRORS, **GONE_ERRORS}


@router.get(
    "/legacy-export/",
    response={200: ExportOut, **_LEGACY_ERRORS},
    openapi_extra=response_docs(_LEGACY_ERRORS),
    operation_id="exports_legacy_get",
    deprecated=True,
)
def exports_legacy_get(request: HttpRequest, response: HttpResponse) -> Export:
    deprecate(
        response,
        since=datetime(2027, 1, 1, tzinfo=UTC),
        link="https://example.com/docs/api#legacy-export",
        sunset=datetime(2027, 7, 1, tzinfo=UTC),
    )
    return export_latest()
```

`CORS_EXPOSE_HEADERS` lists `Deprecation`, `Sunset` and `Link`, so a browser client can read them. After the sunset the operation stays in the contract, answering 410, until the project drops it ([ADR 0019](decisions/0019-one-api-on-api-v1.md)).

## Optimistic concurrency

When several clients edit the same resource, the last `PATCH` wins even when it was based on stale data (the "lost update" of [RFC 9110, section 13.1](https://www.rfc-editor.org/rfc/rfc9110#section-13.1)). A resource where that matters makes its writes conditional ([ADR 0020](decisions/0020-preconditions-and-removed-operations.md)):

- `GET` and write responses carry an `ETag` from `core.concurrency.etag(version=...)`: the row's `updated_at`, in microseconds (it comes from the database clock), or an integer `version` field that the services increment, for a representation that depends on other rows. The tag is strong, because `If-Match` compares strongly.
- A write takes `if_match: IfMatch` (`core.api.schemas`), a required header in the contract: a request without it is a 400 `validation_error` on `If-Match`, like any missing parameter. The service passes it to `core.concurrency.check_if_match` inside its `transaction.atomic()`, after `select_for_update()`, so the check and the write cannot interleave with another request. A version that is no longer current is a `412 precondition_failed`; `*` matches any version.
- The write declares `PRECONDITION_ERRORS`, and both operations document the header with `response_docs(..., etag=True)`. CORS already allows `If-Match` and exposes `ETag`.

It is not on by default: API responses are `no-store`, so there is nothing to revalidate, and Django's `ConditionalGetMiddleware` would hash each body after the view has done all the work. Requiring `If-Match` on an existing write is a breaking change, which oasdiff reports; add it with the endpoint.

```python
# apps/items/services.py
from django.db import transaction

from apps.items.models import Item
from core.concurrency import check_if_match, etag


@transaction.atomic
def item_update(*, item: Item, if_match: str, name: str) -> Item:
    locked = Item.objects.select_for_update().get(pk=item.pk)
    check_if_match(if_match=if_match, current=etag(version=locked.updated_at))
    locked.name = name
    locked.full_clean()
    locked.save(update_fields=["name"])
    return locked
```

```python
# apps/items/api/views.py
_PATCH_ERRORS = {**LOOKUP_ERRORS, **WRITE_ERRORS, **PRECONDITION_ERRORS}


@router.get(
    "/{public_id:id}/",
    response={200: ItemOut, **LOOKUP_ERRORS},
    openapi_extra=response_docs(LOOKUP_ERRORS, etag=True),
    operation_id="items_get",
)
def items_get(
    request: HttpRequest, response: HttpResponse, item_id: PublicIdPath
) -> Item:
    item = item_visible(user=request_user(request, User), public_id=item_id)
    response["ETag"] = etag(version=item.updated_at)
    return item


@router.patch(
    "/{public_id:id}/",
    response={200: ItemOut, **_PATCH_ERRORS},
    openapi_extra=response_docs(_PATCH_ERRORS, etag=True),
    operation_id="items_update",
)
def items_update(
    request: HttpRequest,
    response: HttpResponse,
    item_id: PublicIdPath,
    if_match: IfMatch,
    body: ItemUpdateIn,
) -> Item:
    item = item_visible(user=request_user(request, User), public_id=item_id)
    item = item_update(item=item, if_match=if_match, name=body.name)
    response["ETag"] = etag(version=item.updated_at)
    return item
```

```python
# apps/items/tests/http/test_concurrency.py
def test_a_patch_based_on_a_stale_etag_gets_412(
    user_client: Client, item: Item
) -> None:
    url = f"/api/v1/items/{item.public_id}/"
    etag = user_client.get(url).headers["ETag"]

    first = user_client.patch(
        url, {"name": "A"}, content_type="application/json", HTTP_IF_MATCH=etag
    )
    second = user_client.patch(
        url, {"name": "B"}, content_type="application/json", HTTP_IF_MATCH=etag
    )

    assert first.status_code == HTTPStatus.OK
    assert first.headers["ETag"] != etag
    assert second.status_code == HTTPStatus.PRECONDITION_FAILED
    assert second.json()["code"] == "precondition_failed"


def test_a_patch_without_if_match_is_a_400(user_client: Client, item: Item) -> None:
    response = user_client.patch(
        f"/api/v1/items/{item.public_id}/",
        {"name": "A"},
        content_type="application/json",
    )

    assert response.status_code == HTTPStatus.BAD_REQUEST
    assert list(response.json()["fields"]) == ["If-Match"]
```

## Errors outside API views

Requests that never reach an API view (unknown routes, a disallowed `Host`, unhandled exceptions) are answered by the JSON `handler400`, `handler403`, `handler404`, and `handler500` in `core/errors.py`, with the same body. On `/api/` and `/_allauth/`, `core.middleware.ApiDebugErrorMiddleware` keeps that JSON body even when `DEBUG=True`, where Django would otherwise serve an HTML technical page. An exception an API operation does not handle reaches Django whatever `DEBUG` is: `core.api.exceptions` re-raises it, as Ninja's default handler does only with `DEBUG=False`. So development answers the same status as production (400 for a `SuspiciousOperation` such as a body over `DATA_UPLOAD_MAX_MEMORY_SIZE`, 500 otherwise), and with `ATOMIC_REQUESTS` the request rolls back. CSRF failures on session-authenticated pages (admin, Swagger) use Django's `CSRF_FAILURE_VIEW`, which is HTML and out of scope. Unauthenticated or non-staff calls to `/api/v1/docs/` also use the JSON envelope.

## Out of scope: `/_allauth/`

Account endpoints under `/_allauth/` (signup, login, verification, password reset) keep allauth's own format, `{"status": 400, "errors": [{"code": "...", "message": "...", "param": "..."}]}`. Clients handle the two formats separately, and must not expect the `/api/v1/` rules there:

- Some allauth errors are a bare `{"status": 429}` or `{"status": 409}` with no `errors` array (password-reset rate limits, a resend with no pending flow).
- A malformed body, or JSON nested too deeply to decode, answers a bare `400` with an empty body. That is allauth's answer to malformed JSON; `core.middleware.AllauthJsonDepthMiddleware` gives the same one for the nesting, which Python's decoder raises as `RecursionError`. With `DEBUG=True`, `ApiDebugErrorMiddleware` turns it into the `/api/v1/` envelope.
- allauth sends no `Retry-After` header on its 429 responses, and the template adds none. Clients back off on their own.
- Failed-login rate limits are a `400` with the code `too_many_login_attempts`, not a `429`. That is allauth's contract; do not turn it into a 429.
- A `X-Session-Token` that allauth no longer knows (expired, logged out, or from another server) answers `410 Gone` on authentication endpoints. The client must drop the token and start again without it.
- `methods[].at` in session payloads is a Unix float timestamp from allauth, not UTC with `Z`. `/api/v1/` datetimes stay ISO 8601 with a `Z` suffix.
- `/_allauth/` paths have no trailing slash (the opposite of `/api/v1/`). A slash is a 404 in the `/api/v1/` envelope.
- `allauth.mfa` is installed but offers no authenticator type, so `account/authenticators/totp` and `account/authenticators/recovery-codes` are not mounted (404). `account/authenticators` lists nothing, and `auth/2fa/authenticate` and `auth/2fa/reauthenticate` answer 401 or 400, never 500. Turning MFA on is [auth/mfa.md](auth/mfa.md).
- allauth also mounts its phone routes. Phone support is off: `POST /_allauth/app/v1/account/phone` answers 400 `phone_not_supported`, `GET` lists no phone, any other method answers 401 without a session and 405 (`Allow: GET, POST`) with one, and `auth/phone/verify` and its `resend` answer 409 (no pending flow). None answers 500. Turning phone numbers on is [auth/phone.md](auth/phone.md).
