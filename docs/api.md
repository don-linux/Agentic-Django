# API conventions

Rules for every endpoint under `/api/v1/`. Clients branch on `code`, never `detail`. `/_allauth/` follows allauth's contract ([below](#out-of-scope-_allauth)). Decisions: [DECISIONS.md#api-contract](DECISIONS.md#api-contract).

## Paths

- Plural lowercase nouns, kebab-case segments, at most one nesting level, `/users/me/` for the caller; `snake_case` query parameters and JSON keys (`scripts/checks/route_names.py`).
- Detail path `"/{public_id:id}/"`, taken as `<model>_id: PublicIdPath`.
- Paths end with `/`; a missing slash is 404, never a redirect.
- One `NinjaAPI` in `config/api.py`, one `Router` per app.

| Method | Success |
| --- | --- |
| `GET`, `HEAD`, `OPTIONS` | 200 |
| `POST` create | 201 with `Location` |
| `POST` action | 200, or 202 if work continues in the background |
| `PATCH` | 200 with the resource |
| `DELETE` | 204 |

No valid credentials is 401 with `WWW-Authenticate: X-Session-Token`. The session cookie counts only for staff, with CSRF.

### HEAD, OPTIONS and 405

`core.api.negotiation.ApiContractMiddleware` answers them for every route from the OpenAPI document: declare only real methods. An undeclared method is 405 with `Allow`.

## Representation

- A resource is a bare JSON object; a list is `{"items", "count"}`.
- The public UUID is `id`; integer pks never leave the server.
- Datetimes are RFC 3339 UTC with `Z`; requests need an explicit zone ([cookbook/request-types.md](cookbook/request-types.md)).
- Decimals are strings; declared fields are always present (`null`, never omitted).
- Bodies are JSON only (415 otherwise); uploads use `File`/`Form` ([files.md#endpoint](files.md#endpoint)).
- Unknown body keys are 400 `unknown_field`; wrong types are 400; strings are stored as sent.
- `PATCH` needs at least one field.
- `Accept` that allows none of the operation's media types is 406.
- Schema and Swagger UI are staff-only; production serves no Swagger UI.

### Field types

Ninja validates in lax mode, so request fields use strict types:

| Value | Request body | Query parameter |
| --- | --- | --- |
| Text | `str` with `max_length`, `min_length=1` if required | `Annotated[str, AfterValidator(storable_text)]` |
| Number | `StrictFloat` | `FiniteFloat` |
| Boolean | `StrictBool` | `bool` |
| Datetime, UUID | `UTCDateTime`, `PublicId` ([recipe](cookbook/request-types.md)) | same |

Input schemas state every rule `full_clean()` checks, and `InputSchema` refuses NUL and lone surrogates.

### Related objects, enums and other types

- A related object is its `public_id`; the service looks it up in the caller's scoped queryset (404 if unknown).
- Choices: `TextChoices`, `StrEnum` or `Literal`, never plain `Enum`.
- No `ModelSchema` (it changes the contract silently), no bulk or nested writes.
- Integer, date, decimal, time, email and URL request types are not offered yet: add one to `core/api/schemas.py` with tests first.

## Caching

API and `/_allauth/` responses are `no-store`. `cache_page` and the per-site cache are banned: `X-Session-Token` is not in `Vary` ([ARCHITECTURE.md#caching](ARCHITECTURE.md#caching)).

## Pagination

`core.api.pagination.PageNumberPagination`: `page` 1 to 1000, `page_size` 20 by default and at most 100. Cursor pagination is not shipped; if you add it, order on `public_id` ([Ninja: pagination](https://django-ninja.dev/guide/pagination/)).

## Filtering and ordering

Use a Ninja `FilterSchema` and one `Literal` ordering parameter ([Ninja: filtering](https://django-ninja.dev/guide/filtering/)). The view passes the selector `filters.get_filter_expression()`; the selector scopes to the caller first and orders by `(ordering, "-id")`. Never pass a client string to `order_by()`. Every filter and ordering needs an index registered in `LIST_SELECTORS` ([ARCHITECTURE.md#indexes](ARCHITECTURE.md#indexes)).

## Idempotent retries

A create clients may retry takes an `Idempotency-Key` stored under a caller-scoped `UniqueConstraint`: same key and payload returns the existing resource (200); a different payload is 409 `idempotency_key_reused`.

## Error body

```json
{"code": "validation_error", "detail": "Invalid input.", "fields": {"name": [{"code": "string_too_long", "detail": "String should have at most 255 characters"}]}}
```

`code` is stable; `detail` is English and may change; `extra` carries structured context; `fields` appears on validation errors (`non_field_errors` for cross-field ones).

### Examples by status

| Status | Body |
| --- | --- |
| 401 | `{"code": "not_authenticated", "detail": "Unauthorized"}` |
| 403 | `{"code": "permission_denied", "detail": "Forbidden"}` |
| 404 | `{"code": "not_found", "detail": "Not Found"}` |
| 429 | `{"code": "throttled", "detail": "Too many requests."}` with `Retry-After` |

## Domain errors

A broken business rule raises `core.exceptions.ApplicationError`: 409 by default, 403 for a visible object the caller may not change, never 400. Declare `409: ErrorSchema` on the operation.

```python
raise ApplicationError(
    "Stock is not enough.", code="insufficient_stock", extra={"available": 2}
)
```

`ValidationError` maps to 400, `ObjectDoesNotExist` to 404, `ProtectedError` to 409 `protected`. `IntegrityError` is not mapped.

### Duplicates

Check a unique value inside the transaction, before `full_clean()`, and raise 409 `already_exists` with `extra={"field": ...}`. The named `UniqueConstraint` stays the guarantee.

## Error codes

Add every new code here in the same pull request; never rename one.

| Code | Status | Meaning |
| --- | --- | --- |
| `validation_error` | 400 | Body failed validation; see `fields` |
| `unknown_field` | 400 | Field code: key that is not a field |
| `null_characters_not_allowed` | 400 | Field code: NUL in a string |
| `invalid` | 400 | Field code of a Django `ValidationError` without one |
| `parse_error` | 400 | Body is not valid JSON |
| `bad_request` | 400 | Rejected before a view (bad `Host`) |
| `not_authenticated` | 401 | No valid credentials |
| `permission_denied` | 403 | Not allowed, or a cookie write without CSRF |
| `not_found` | 404 | Missing or not visible to the caller |
| `method_not_allowed` | 405 | Method not on this route |
| `not_acceptable` | 406 | `Accept` the API cannot produce |
| `protected` | 409 | Has dependent records |
| `already_exists` | 409 | Unique value already used |
| `idempotency_key_reused` | 409 | Same key, different payload |
| `gone` | 410 | Deprecated operation past its sunset |
| `precondition_failed` | 412 | `If-Match` is stale |
| `request_too_large` | 413 | Over the proxy's body limit |
| `unsupported_media_type` | 415 | Body is not JSON |
| `throttled` | 429 | Too many requests |
| `server_error` | 500 | Unhandled error, no details |
| `error` | any | `HttpError` with no registered code |

## Error responses in OpenAPI

Spread the matching map from `core/api/responses.py` into `response=` and pass it to `openapi_extra=response_docs(...)`: `PUBLIC_ERRORS`, `READ_ERRORS`, `LOOKUP_ERRORS`, `LIST_ERRORS`, `WRITE_ERRORS`. `operation_id` is the function name (`users_get`, `users_me_update`). `core/tests/ninja/test_openapi_responses.py` checks them.

## Permissions and public endpoints

Selectors scope first, so another user's object is 404. For a visible object the caller may not change, the service raises `ApplicationError(..., code="permission_denied", status_code=HTTPStatus.FORBIDDEN)`. A public operation sets `auth=None` and uses `PUBLIC_ERRORS`.

## Throttling

- `anon` per IP (`DJANGO_THROTTLE_ANON_RATE`, 60/min) and `user` per user (600/min); nginx `limit_req` covers failed logins ([NEXT-STEPS.md#nginx](NEXT-STEPS.md#nginx)).
- Scoped: `throttle=[AnonThrottle(), UserThrottle(), ScopedThrottle(scope="orders.checkout")]` with the rate in `NINJA_DEFAULT_THROTTLE_RATES`; list all three.
- Test that the call past the limit is 429. A throttle is a rate limit, not a quota.

## Breaking changes

`docs/openapi.json` is the contract; `lint` fails on drift and the `api-contract` job runs [oasdiff](https://github.com/oasdiff/oasdiff) on pull requests. Never break: add the replacement and [deprecate](#deprecating-endpoints-and-fields) the old.

```bash
git show origin/main:docs/openapi.json > /tmp/openapi-base.json
oasdiff breaking /tmp/openapi-base.json docs/openapi.json --fail-on ERR --severity-levels .github/oasdiff-levels.txt
```

## Contract conformance

`core/tests/test_openapi_conformance.py` runs [schemathesis](https://schemathesis.readthedocs.io/) against the schema: valid requests get a declared answer, invalid ones a 4xx, nothing a 5xx. A new detail route adds a factory to `OWNED_IDS`.

## Deprecating endpoints and fields

`deprecated=True` on the route or `Field(deprecated=True)` ([Ninja](https://django-ninja.dev/guide/operations/#deprecated)), with the replacement added first. Add `Deprecation`/`Sunset` headers yourself if needed ([RFC 9745](https://www.rfc-editor.org/rfc/rfc9745)).

## Errors outside API views

`handler400/403/404/500` in `core/errors.py` answer with the same body, and `ApiJsonErrorMiddleware` keeps `/api/` and `/_allauth/` JSON even with `DEBUG=True`.

## Out of scope: `/_allauth/`

allauth's format is `{"status": 400, "errors": [{"code", "message", "param"}]}` ([allauth headless API](https://docs.allauth.org/en/latest/headless/openapi-specification/)). Clients handle both. Notable:

- A failed-login rate limit is 400 `too_many_login_attempts`; an unknown token is 410 (drop it).
- No trailing slash on allauth routes.
- MFA and phone routes are inert ([auth/README.md](auth/README.md)).
- Concurrent signups for one address make one account; promoting an address another account uses is 400 `email_taken` ([auth/threat-model.md#squatted-addresses](auth/threat-model.md#squatted-addresses)).
