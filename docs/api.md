# API conventions

Rules for every endpoint under `/api/v1/`. Clients branch on `code`, never `detail`. `/_allauth/` follows allauth's contract ([Out of scope](#out-of-scope-_allauth)).

## Resources and HTTP semantics

### Paths

- Plural lowercase nouns, kebab-case static segments (`"/{public_id:id}/change-password/"`), at most one nesting level, `/users/me/` for the caller. Query parameters and JSON keys are `snake_case`. `scripts/checks/route_names.py` enforces naming.
- Detail path `"/{public_id:id}/"`, taken as `<model>_id: PublicIdPath` (`core.api.schemas`): keeps the contract's `id` without shadowing the builtin and publishes the converter's pattern.
- Paths end with `/`; a missing slash is 404, never a redirect (a 301 turns `POST` into `GET` in most clients). `ApiCommonMiddleware` also turns Django's DEBUG `RuntimeError` for slashless writes into that 404. Admin keeps Django's redirect.
- One `NinjaAPI` in `config/api.py`, one `Router` per app, served under `/api/v1/` by `config/urls.py`. No root view, no format suffix.

### Methods and status codes

| Method | Success | Notes |
| --- | --- | --- |
| `GET` | 200 | |
| `HEAD`, `OPTIONS` | 200 | Automatic on every route ([below](#head-options-and-405)) |
| `POST` (create) | 201 | `Location` from the output schema's `url` |
| `POST` (action) | 200, or 202 | 202 when work continues asynchronously |
| `PATCH` | 200 | Partial update; returns the resource |
| `PUT` | 200 | Only for full replacement with every writable field required; otherwise undeclared (405) |
| `DELETE` | 204 | No body |

- Errors use the [error body](#error-body): 400, 401 (`WWW-Authenticate`), 403, 404 (also another user's object), 405 (`Allow`), 406, 409, 415, 429 (`Retry-After`).
- No valid credentials is 401 with `WWW-Authenticate: X-Session-Token`, never 403 (`core.api.exceptions`). `core.api.auth.API_AUTH` tries `X-Session-Token`, then the session cookie, which counts only for staff (Ninja's `SessionAuthIsStaff`). A staff cookie write without CSRF is 403 `permission_denied`.

#### HEAD, OPTIONS and 405

`core.api.negotiation.ApiContractMiddleware` answers these for every route, from the operations in the OpenAPI document, so an operation declares only its real method and no router needs registering ([ADR 0015](decisions/0015-options-allow-and-406-follow-django-and-rfc-9110.md)).

- `Allow` order follows Django's `View.http_method_names`; sent on 405 and `OPTIONS`.
- Undeclared method: 405 `method_not_allowed`, before 406 and auth. Unknown path: 404.
- `HEAD` runs `GET` without a body. `OPTIONS`: 200, `Allow`, empty body, no credentials needed. CORS preflights are answered earlier by django-cors-headers.

### Representation

- A resource is a bare JSON object; a list is Ninja's page `{"items", "count"}` ([ADR 0016](decisions/0016-contract-details-the-template-keeps.md)).
- The public UUID is the string `id`; integer pks never leave the server, `/_allauth/` included (`HeadlessAdapter` for the user, `SessionsView` gives sessions opaque ids, [security.md#session-list](security.md#session-list)). An integer in an id position is a plain 404.
- Datetimes: RFC 3339 UTC with `Z` in responses. Requests need an explicit zone; a naive value, a bare date or a number is 400 ([ADR 0017](decisions/0017-request-fields-validate-strictly.md)). The first datetime field takes `UTCDateTime` from [cookbook/request-types.md](cookbook/request-types.md). `TIME_ZONE` only drives date boundaries and reports.
- Decimals are strings; declared fields are always present (`null`, never omitted).
- `Content-Type: application/json` without charset. Request bodies are JSON only: `core.api.parsers.JSONParser` answers another non-empty type with 415 `unsupported_media_type`. Uploads use `File`/`Form` parameters ([files.md](files.md#endpoint)).
- An unknown body key is 400 `validation_error` with field code `unknown_field` (including `id`/`url` echoed back in a `PATCH`). Wrong types are 400 (no coercion). Strings are stored as sent, untrimmed.
- A `PATCH` body is required with at least one field (`core.api.schemas.PatchSchema`, `minProperties: 1`): missing body → `missing`, `{}` → `too_short`, under `fields.non_field_errors`.
- Negotiation uses `Accept` only. Each operation produces the media types its 2xx responses declare; anything else is 406 `not_acceptable`, after 404/405/`OPTIONS` and before auth. Empty `Accept` and invalid ranges are 406. `?format=` is ignored. Exact `q=0` and parameter matching follow [RFC 9110 §12.5.1](https://www.rfc-editor.org/rfc/rfc9110#section-12.5.1) as Django's `MediaType.match` does ([ADR 0015](decisions/0015-options-allow-and-406-follow-django-and-rfc-9110.md); `core/tests/ninja/test_not_acceptable.py`).
- JSON is compact and ignores `; indent=N`. `/api/v1/schema/` is Ninja's own view, JSON only ([ADR 0014](decisions/0014-the-schema-and-docs-are-ninja-s-own-views.md)); production fills `servers` from `ALLOWED_HOSTS`.
- Schema and Swagger are staff-only (`docs_decorator=staff_docs_required`, `core/api/auth.py`); no Swagger UI in production ([ADR 0023](decisions/0023-no-swagger-ui-in-production.md)).
- `HeadlessAdapter` overrides `get_user_dataclass` and `user_as_dataclass` (not `serialize_user`) so allauth's user payload and schema carry the UUID `id`.

#### Field types

Ninja validates in Pydantic lax mode, which coerces (`"1"` → int, Unix time → datetime). The schema forbids those values and the conformance test sends them, so request fields use strict types ([ADR 0017](decisions/0017-request-fields-validate-strictly.md)):

| Value | Request body | Query parameter | Response |
| --- | --- | --- | --- |
| Text | `str` with the model's `max_length`, `min_length=1` for `blank=False` | `Annotated[str, AfterValidator(storable_text)]` | `str` |
| Number | `StrictFloat` (takes integers) | `FiniteFloat` | `float` |
| Boolean | `StrictBool` | `bool` | `bool` |
| Datetime | `UTCDateTime` (recipe) | `UTCDateTime` (recipe) | `UTCDateTime` (recipe) |
| UUID (`public_id`) | `PublicId` (recipe) | `PublicId` (recipe) | `UUID` |

- Recipes: [cookbook/request-types.md](cookbook/request-types.md) (not shipped: no endpoint uses them). `ConfigDict(strict=True)` is no substitute: it refuses the strings datetimes and UUIDs arrive as.
- An input schema states every rule `full_clean()` checks that a schema can express (`maxLength`, `minLength` 1); otherwise `full_clean()` 400s a schema-valid request (conformance ST202).
- Every `InputSchema` refuses, at any depth, text PostgreSQL cannot store: NUL (`null_characters_not_allowed`) and lone surrogates (`string_unicode`) (`core.api.schemas.storable_text`); either would be a 500 on save.

#### Related objects, enums and other types

- **Related object:** its `public_id` string (`project_id: UUID` + `resolve_project_id`, relation loaded by `select_related`), or a nested output schema. Requests send `project_id: PublicId`; the service looks it up in the caller's scoped queryset, so an unknown id is 404 `not_found`; declare 404.
- **Choice:** `TextChoices`/`IntegerChoices`, `StrEnum` or `Literal`, published as `enum`. Never plain `enum.Enum` (Ninja encodes `"Color.RED"`).
- **Not offered yet** (add a type to `core/api/schemas.py` with tests and a conformance run first):
  - integer in a body: `int` coerces, `StrictInt` refuses `2.0`; take a number with zero fraction and state the 32-bit range as `ge`/`le` (same for integer choices);
  - date: Pydantic's `date` also takes numbers and midnight datetimes;
  - decimal in a request: a string matching the field's `max_digits`/`decimal_places` (a JSON number rounds through float); responses may write computed values in exponent notation;
  - `time` (Django's encoder truncates and 500s on zoned times), `timedelta` (takes seconds);
  - email (`EmailStr` needs uninstalled `email-validator`), URL (`HttpUrl` normalizes).
- **No `ModelSchema`:** model changes would change the contract without a schema diff. Write explicit `Schema` fields.
- **No bulk or nested writes:** one request writes one resource.
- **Examples:** `Field(examples=[...])`; schemathesis sends them, so they must be valid.

### Caching

- `/api/` and `/_allauth/` responses are `no-store`, errors included (`core.middleware.ApiNoStoreMiddleware`, after `SecurityMiddleware` and CSP, before CORS; same headers as allauth's `never_cache`). A view serving public data may set its own `Cache-Control`.
- `cache_page` and the per-site cache are banned: `X-Session-Token` is not in `Vary`, and a hit would skip permissions and throttles. Read caching rules: AGENTS.md "Caching (Valkey)" and [ARCHITECTURE.md#caching](ARCHITECTURE.md#caching).

### Why not RFC 9457

`detail` already has the RFC 9457 meaning and `code` plays `type`; switching to `application/problem+json` would break clients matching `application/json`. Adding `type`/`title`/`status` later is compatible ([ADR 0005](decisions/0005-one-error-body.md)).

## Pagination

- `core.api.pagination.PageNumberPagination` (Ninja's, with `page` capped at `MAX_PAGE` = 1000), also `NINJA_PAGINATION_CLASS`. `page_size` defaults to 20, max 100 (larger is cut to 100). Invalid `page`/`page_size` is 400 `validation_error`; a page past the end is 200 with no items. Declare `LIST_ERRORS`.
- The cap exists because each page runs `COUNT(*)` + `OFFSET`.
- Not shipped: cursor and limit-offset ([Ninja: pagination](https://django-ninja.dev/guide/pagination/)). `CursorPagination` must order on `public_id`: the default `("-pk",)` would leak the pk in the cursor.

## Filtering, search and ordering

Filters are a Ninja `FilterSchema` from the query string; ordering is one `Literal` parameter ([Ninja: filtering](https://django-ninja.dev/guide/filtering/)):

```python
from typing import Annotated, Literal

from ninja import FilterLookup, FilterSchema, Query
from pydantic import AfterValidator

from core.api.schemas import storable_text  # UTCDateTime: cookbook/request-types.md


class ThingFilter(FilterSchema):
    # A list of lookups is combined with OR: one search box over two columns.
    # storable_text: PostgreSQL cannot take a NUL in the SQL either.
    search: Annotated[
        str | None,
        AfterValidator(storable_text),
        FilterLookup(["name__icontains", "code__iexact"]),
    ] = None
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

- The view passes the selector a `Q` from `get_filter_expression()`, never the `FilterSchema` (only `api/` imports Ninja). The selector scopes to the caller first, then applies `where` and `order_by(ordering, "-id")` for stable pages.
- Never pass a client string to `order_by()`; the `Literal` is the allow-list (else 400 `literal_error`).
- Free text goes through `storable_text`, or a NUL is a 500.
- Every client-selectable filter and ordering needs an index ([ARCHITECTURE.md#indexes](ARCHITECTURE.md#indexes)); register the selector per ordering in `LIST_SELECTORS` (`scripts/checks/list_indexes.py`).
- Unknown query parameters are ignored ([ADR 0016](decisions/0016-contract-details-the-template-keeps.md)): a misspelled filter filters nothing.

## Idempotent retries

A create endpoint clients may retry must not create twice:

- The client sends `Idempotency-Key` (a UUID per logical operation), or the resource has a natural unique key.
- The service stores it under a caller-scoped `UniqueConstraint` (e.g. `["owner", "idempotency_key"]`) inside `transaction.atomic()`.
- First call 201; same key and payload → existing resource, 200; same key, different payload → `ApplicationError(..., code="idempotency_key_reused")` (409).
- Add `idempotency-key` to `CORS_ALLOW_HEADERS` with the first such endpoint.

## Error body

```json
{"code": "not_found", "detail": "Not Found"}
```

- `code`: stable `snake_case` from [Error codes](#error-codes).
- `detail`: English, may change; the raiser's own text (Pydantic, Ninja, Django's error-page title), the template's only where none exists ([ADR 0012](decisions/0012-error-texts-come-from-the-code-that-raises-the-error.md)). A 404 never echoes the exception message.
- `extra` (optional): structured context, e.g. `{"available": 2}`.

Validation errors (400) add `fields`: per field a list of `{code, detail}`, nested schemas nested, list items keyed by index, errors of no single field (or of a location that also has nested errors) under `non_field_errors`:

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

Items keep [Pydantic's error type and message](https://pydantic.dev/docs/validation/latest/errors/validation_errors/), except `extra_forbidden` → `unknown_field`. A Django `ValidationError` keeps its code (`invalid` when it has none).

### Examples by status

| Status | Example body | Notes |
| --- | --- | --- |
| 400 | `{"code": "parse_error", "detail": "Cannot parse request body"}` | With `DEBUG=True` Ninja appends the parser message |
| 401 | `{"code": "not_authenticated", "detail": "Unauthorized"}` | `WWW-Authenticate: X-Session-Token` |
| 403 | `{"code": "permission_denied", "detail": "Forbidden"}` | CSRF failure says `CSRF check Failed` |
| 404 | `{"code": "not_found", "detail": "Not Found"}` | Also another user's object |
| 405 | `{"code": "method_not_allowed", "detail": "Method not allowed"}` | `Allow` |
| 409 | `{"code": "protected", "detail": "This resource has dependent records and cannot be deleted."}` | Also `ApplicationError` conflicts |
| 429 | `{"code": "throttled", "detail": "Too many requests."}` | `Retry-After` in whole seconds, rounded up |

## Domain errors

A broken business rule raises `core.exceptions.ApplicationError`, never a 400 ([ADR 0018](decisions/0018-a-business-rule-never-answers-400.md)): 409 by default; 403 when the caller may see but not change the object ([Permissions](#permissions-and-public-endpoints)); 404 to hide it. `status_code=400` raises `ValueError`. Only `core.api.exceptions` turns it into HTTP (body from `core.errors.application_error_body`).

```python
from core.exceptions import ApplicationError

raise ApplicationError(
    "Stock is not enough.", code="insufficient_stock", extra={"available": 2}
)
```

- Declare `409: ErrorSchema`; the conformance test accepts 409 for any valid request.
- The handler also maps Django `ValidationError` → 400 `validation_error`, `ObjectDoesNotExist` → 404, `ProtectedError`/`RestrictedError` → 409 `protected`. `full_clean()` is the backstop; the service checks rules the schema cannot express first.
- `IntegrityError` is not mapped: a constraint user input can break is checked in the service ([Duplicates](#duplicates)).

### Duplicates

A used unique value is 409 `already_exists`, never `full_clean()`'s 400 (the schema cannot say "unused"; ST202). Check inside the transaction, before `full_clean()`:

```python
from core.exceptions import ApplicationError

DUPLICATE = "A thing with this code already exists."

if Thing.objects.filter(code=code).exists():
    raise ApplicationError(DUPLICATE, code="already_exists", extra={"field": "code"})
thing = Thing(code=code)
thing.full_clean()
thing.save()
```

- The named `UniqueConstraint` stays the guarantee. A concurrent duplicate still ends as a 500 (`IntegrityError`) or 400; where that race matters, catch your own constraint's violation in a savepoint and raise the same error. No helper ships.
- Declare `409: ErrorSchema` on operations that can create a duplicate, and on deletes `PROTECT` can refuse.

## Error codes

Add every new code here in the same PR; never rename a released code.

| Code | HTTP status | Meaning | Raised by |
| --- | --- | --- | --- |
| `validation_error` | 400 | The body failed validation; see `fields` | Pydantic request schemas, Django `ValidationError` |
| `unknown_field` | 400 | Field-level code inside the `fields` of a `validation_error`: the body has a key that is not a field of this endpoint | Pydantic request schemas with `extra="forbid"` |
| `null_characters_not_allowed` | 400 | Field-level code: a string has a NUL, which PostgreSQL cannot store (Django's code and message) | `core.api.schemas.storable_text`, through `InputSchema` and the query parameters that use it |
| `invalid` | 400 | Field-level code of a Django `ValidationError` raised without a code | `core.api.exceptions`, for `full_clean()` and other Django validators |
| `parse_error` | 400 | The body is not valid for its content type (for example malformed JSON, JSON after a UTF-8 byte order mark, which RFC 8259 section 8.1 leaves out, or JSON nested too deeply to decode) | Ninja's request body parsing, through `core.api.parsers.JSONParser` |
| `not_authenticated` | 401 | No valid credentials were sent (none, an unknown or expired token, or no session) | Ninja authentication (`core.api.auth`) |
| `permission_denied` | 403 | Authenticated, but not allowed, or a cookie-authenticated write without a valid CSRF token | Ninja `AuthorizationError`, Django `PermissionDenied`, Ninja's CSRF check (also `handler403`), and services that follow [Permissions](#permissions-and-public-endpoints) |
| `not_found` | 404 | The resource does not exist or is not visible to the caller | `Http404`, `ObjectDoesNotExist`, pagination, unknown routes (`handler404`) |
| `method_not_allowed` | 405 | The HTTP method is not supported on this route | `core.api.negotiation.ApiContractMiddleware`; on `/_allauth/`, `core.headless_methods.AllauthMethodMiddleware` |
| `not_acceptable` | 406 | The `Accept` header asks for a format the API does not produce | `core.api.negotiation.ApiContractMiddleware` |
| `unsupported_media_type` | 415 | The request `Content-Type` is not accepted | `core.api.parsers.JSONParser` |
| `throttled` | 429 | Too many requests; retry after `Retry-After` seconds | Ninja throttling |
| `idempotency_key_reused` | 409 | The `Idempotency-Key` was already used with a different payload | Create endpoints that follow [Idempotent retries](#idempotent-retries) |
| `protected` | 409 | The resource has dependent records and cannot be deleted | `ProtectedError`, `RestrictedError` |
| `already_exists` | 409 | A unique value the request sends is already used; `extra.field` names the field | A service that follows [Duplicates](#duplicates) |
| `gone` | 410 | The operation was deprecated and its sunset date has passed | An `HttpError(410)` the project raises |
| `precondition_failed` | 412 | `If-Match` does not name the current version of the resource | An `HttpError(412)` the project raises |
| `request_too_large` | 413 | The body is larger than the proxy accepts (`client_max_body_size`) | nginx (`docs/NEXT-STEPS.md`) |
| `bad_request` | 400 | The request was rejected before reaching a view (for example a `Host` not in `ALLOWED_HOSTS`) | `handler400` |
| `server_error` | 500 | Unhandled error; the body never includes exception details | `handler500` |
| `error` | The `HttpError`'s status | An `HttpError` whose status has no registered code, or several (409); nothing in Ninja 1.8.0 or the template raises one | Ninja `HttpError`, coded by status in `core.api.exceptions` |

## Error responses in OpenAPI

Each operation spreads the error map that fits it into `response=` and passes the same map to `openapi_extra=response_docs(...)` for descriptions and headers ([Ninja: multiple response schemas](https://django-ninja.dev/guide/responses/#multiple-response-schemas)). Maps live in `core/api/responses.py`:

| Map | Statuses | For |
| --- | --- | --- |
| `PUBLIC_ERRORS` | 406, 429 | Every operation, public included |
| `READ_ERRORS` | 401, 403 + `PUBLIC_ERRORS` | Authenticated operations |
| `LOOKUP_ERRORS` | 404 + `READ_ERRORS` | Operations with a path id |
| `PAGE_ERRORS` | 400 | Page-number lists; public list: `{**PUBLIC_ERRORS, **PAGE_ERRORS}` |
| `LIST_ERRORS` | `READ_ERRORS` + `PAGE_ERRORS` | Authenticated lists |
| `WRITE_ERRORS` | 400, 415 + `READ_ERRORS` | `POST`, `PUT`, `PATCH` |

- Write 400 is a `oneOf` of `ValidationErrorSchema` and `ErrorSchema` (`parse_error`). 409 is added per operation. 405 is not listed (the operation keys are the allowed methods).
- `core/tests/ninja/test_openapi_responses.py` fails when an operation omits the common ones (it spots lists by their `page` parameter).
- Separate request and response components (`UserUpdateIn` writable only; `UserOut` adds read-only `id`, `url`).
- `operation_id` = function name: `<app>_<action>` (`users_get`) or `<app>_<resource>_<action>` (`users_me_get`); actions `list`, `get`, `create`, `update` (PATCH), `delete`, or a verb. No `url_name`, so `reverse("api:users_get", ...)`. Register `GET` first on a shared path (`resolve()` returns the first). `core/tests/ninja/test_api_conventions.py` checks names.
- The schema is Ninja's own output, never post-processed; details come from `response=`, `openapi_extra`, `WithJsonSchema` and `json_schema_extra`.

## Permissions and public endpoints

Scoping first: selectors return only what the caller may see, so another user's object is 404. A permission check is the second layer, for visible objects the caller may not change; the service raises it with its own text ([ADR 0012](decisions/0012-error-texts-come-from-the-code-that-raises-the-error.md)):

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

- Never raise Django's `PermissionDenied` or Ninja's `AuthorizationError` for a domain rule; those handlers are for framework-raised 403s.
- Public operation: `auth=None`, keeps the API throttles, `response={200: ThingOut, **PUBLIC_ERRORS}` + `openapi_extra=response_docs(PUBLIC_ERRORS)`; its selector takes no user.

## Throttling

- Global: `anon` per client IP (`DJANGO_THROTTLE_ANON_RATE`, `60/min`), `user` per user (`DJANGO_THROTTLE_USER_RATE`, `600/min`). Ninja runs them after authentication, so failed-credential 401s are not counted; nginx `limit_req` covers those ([NEXT-STEPS.md#nginx](NEXT-STEPS.md#nginx)).
- Rates are `<n>/<s|m|h|d>`; `config.settings.guards.assert_throttle_rates` refuses others at startup.
- Scoped: `throttle=[AnonThrottle(), UserThrottle(), ScopedThrottle(scope="orders.checkout")]` (`core.api.throttling`), rate in `NINJA_DEFAULT_THROTTLE_RATES`; per user, or per IP when anonymous. An unregistered scope raises `ImproperlyConfigured` at import. `throttle=` replaces the API-level throttles ([Ninja](https://django-ninja.dev/guide/throttling/#router-and-operation-level)), so always list all three.
- Test that the N+1th call is 429 `throttled`. Rates are read once at build: tests never change them. Test settings keep real scoped rates and raise only `anon`/`user`; global-limit tests use the `throttled_api` fixture (`core/tests/throttled_urls.py`).
- Client IP: `core.net.get_client_ip` (axes and throttles) takes the `X-Forwarded-For` entry `TRUSTED_PROXY_COUNT` from the end (`DJANGO_TRUSTED_PROXY_COUNT`, default 1, also allauth's), skipping blanks; else `REMOTE_ADDR`. Keep Gunicorn off the network (`DOCKER_PROD_DJANGO_BIND=127.0.0.1`).
- Counters are in Valkey; while it is down they stop counting ([security.md#valkey-outages](security.md#valkey-outages)).
- A throttle is a rate limit, not a quota: Ninja reads and writes history without a lock, so concurrent bursts can overshoot. Exact limits are a DB constraint or `select_for_update` in the service. allauth's own limits lock (`cache.add`) and do not race.

## Breaking changes

- `docs/openapi.json` is the contract; `lint` proves it matches the code. On a PR, the `api-contract` job runs [oasdiff](https://github.com/oasdiff/oasdiff) and fails at `ERR`. `.github/oasdiff-levels.txt` raises `request-property-removed` to `ERR` (unknown keys are 400).
- Breaking changes are not made: one API, `/api/v1/` ([ADR 0019](decisions/0019-one-api-on-api-v1.md)); add the replacement and [deprecate](#deprecating-endpoints-and-fields) the old.
- Every response component lists every always-rendered property as `required` (oasdiff only sees removals of required fields). `ErrorSchema.extra` stays optional. Request schemas set `additionalProperties: false`. Component renames are not breaking.

Locally (oasdiff 1.41.0, the version in `ci.yml`):

```bash
git show origin/main:docs/openapi.json > /tmp/openapi-base.json
oasdiff breaking /tmp/openapi-base.json docs/openapi.json --fail-on ERR --severity-levels .github/oasdiff-levels.txt
oasdiff changelog /tmp/openapi-base.json docs/openapi.json
```

## Contract conformance

`core/tests/test_openapi_conformance.py` runs [schemathesis](https://schemathesis.readthedocs.io/) against `/api/v1/schema/` through WSGI, in `scripts/check.sh test`: valid requests get a declared status/body/headers, invalid ones a 4xx, nothing a 5xx, and each operation refuses missing or wrong credentials.

- No exceptions: the API accepts exactly what the schema declares ([ADR 0013](decisions/0013-the-api-accepts-exactly-what-its-contract-declares.md)). Fix the server or the schema; regenerate `docs/openapi.json`.
- Deterministic until Hypothesis or schemathesis is upgraded. A failure prints a `curl`.
- A new detail route adds a factory to `OWNED_IDS`, or its 2xx answers go unchecked.
- Statuses accepted for valid requests are schemathesis' defaults (409 included), written out in `core/tests/conformance.py`. A project's 410/412 must be added per operation ([ADR 0022](decisions/0022-the-template-ships-no-helper-its-endpoints-do-not-use.md)).
- Off: `generation.with-security-parameters` (a real token is sent; `ignored_auth` still probes) and `generation.allow-x00` (NUL is refused by design, [field types](#field-types); [schemathesis: triage](https://schemathesis.readthedocs.io/en/stable/guides/triage/)). `core/tests/ninja/test_storable_text.py` covers NUL and lone surrogates.

## Deprecating endpoints and fields

Nothing is deprecated today.

- `deprecated=True` on the route ([Ninja](https://django-ninja.dev/guide/operations/#deprecated)) or `Field(deprecated=True)`; the replacement is added first, and the old one stays in the contract until the project drops it ([ADR 0019](decisions/0019-one-api-on-api-v1.md)).
- `Deprecation` ([RFC 9745](https://www.rfc-editor.org/rfc/rfc9745)) and `Sunset` ([RFC 8594](https://www.rfc-editor.org/rfc/rfc8594)) headers are not shipped: set them via Ninja's [temporal response](https://django-ninja.dev/guide/temporal-response/#setting-headers) and add them to `CORS_EXPOSE_HEADERS`. A post-sunset 410 is declared and accepted by the conformance test.

## Errors outside API views

- `handler400/403/404/500` in `core/errors.py` answer with the same body.
- On `/api/` and `/_allauth/`, `ApiJsonErrorMiddleware` keeps JSON even with `DEBUG=True` and replaces non-JSON 400/403/404/500.
- `core.api.exceptions` re-raises unhandled exceptions in every environment, so dev and prod answer the same status and `ATOMIC_REQUESTS` rolls back.
- Admin/Swagger CSRF failures use Django's HTML `CSRF_FAILURE_VIEW` (out of scope).

## Out of scope: `/_allauth/`

allauth's format: `{"status": 400, "errors": [{"code", "message", "param"}]}`. Clients handle both formats. Differences and template fixes:

- Some errors are a bare `{"status": 429}` or `{"status": 409}`. No `Retry-After` on 429s.
- Failed-login rate limit is 400 `too_many_login_attempts`, not 429: allauth's contract, keep it.
- An unknown `X-Session-Token` is 410 on auth endpoints: drop it and restart.
- `methods[].at` is a Unix float, not RFC 3339.
- No trailing slash; a slash is a 404 in the `/api/v1/` envelope.
- Malformed body → 400 `bad_request` in the `/api/v1/` body (`ApiJsonErrorMiddleware`; allauth sends none).
- `core.headless_methods.AllauthMethodMiddleware` answers 405/`OPTIONS`/`HEAD` like `/api/v1/` before allauth validates the body (otherwise a `PUT` to `auth/login` counted a failed login).
- `HEADLESS_SERVE_SPECIFICATION` is off; allauth's own spec is inaccurate for generating clients. `docker/zap/scan.sh` generates it for tests ([zap.md](zap.md)).
- MFA installed with no authenticator type: TOTP and recovery-code routes 404 ([auth/mfa.md](auth/mfa.md)). Phone off: `POST account/phone` 400 `phone_not_supported`, verify routes 409 ([auth/phone.md](auth/phone.md)).
- `GET auth/password/reset` answers 400 `incorrect_code` alike for known and unknown addresses (`apps.users.views.PasswordResetView`, mounted before allauth's include). Remove when allauth's `ResetPasswordView.get` stops 500ing for unknown addresses: `test_a_wrong_reset_code_answers_alike_for_a_known_and_an_unknown_address` shows when.
- Concurrent signups for one address create one account; the loser gets allauth's "taken" answer, not a 500 (`SignupView` in a transaction; `apps/users/tests/http/test_signup_race.py`).
- Making an address primary that another account signs in with is 400 `email_taken`, atomically (`EmailView`; `test_primary_email_conflict.py`). A never-used squatter account is anonymized when the owner verifies ([auth/threat-model.md#squatted-addresses](auth/threat-model.md#squatted-addresses)).
- An address over 254 characters is 400 `max_length` on `email` (`AccountAdapter.clean_email`; allauth used to truncate it).
