# API conventions

Rules for every endpoint under `/api/v1/`. It is plain [Django Ninja](https://django-ninja.dev/): what this page does not say, Ninja's guide does. `/_allauth/` follows allauth's contract ([below](#out-of-scope-_allauth)). Decisions: [DECISIONS.md#api-contract](DECISIONS.md#api-contract).

## Paths

- Plural lowercase nouns, kebab-case segments, at most one nesting level, `/users/me/` for the caller; `snake_case` query parameters and JSON keys.
- Detail path `"/{user_id}/"`, taken as `user_id: UUID`: the object's `public_id`.
- Paths end with `/`; a missing slash is 404, never a redirect.
- One `NinjaAPI` in `config/api.py`, one `Router` per app. The `operationId` is the view's name (`users_get`, `users_me_update`).

| Method | Success |
| --- | --- |
| `GET` | 200 |
| `POST` create | 201 with the resource |
| `POST` action | 200, or 202 if work continues in the background |
| `PATCH` | 200 with the resource |
| `DELETE` | 204 |

An undeclared method is 405 with `Allow`.

## Representation

- A resource is a bare JSON object; a list is `{"items", "count"}`.
- The public UUID is `id`; integer pks never leave the server.
- Datetimes are RFC 3339 in UTC; decimals are strings, and clients send them as strings (a JSON number goes through a float); declared fields are always present (`null`, never omitted).
- Unknown body keys are an error; strings are stored as sent.
- Uploads are multipart ([files.md#endpoint](files.md#endpoint)).
- `/api/v1/schema/` and the Swagger UI at `/api/v1/docs/` open with a staff session of the admin. Production serves neither.

### Schemas

Output schemas subclass `ninja.Schema`, request bodies `core.api.schemas.InputSchema`, and list filters `core.api.schemas.FilterSchema`. Fields are plain Pydantic types: `str`, `int`, `bool`, `Decimal`, `date`, `datetime`, `UUID`, `TextChoices`. The two request bases refuse what PostgreSQL cannot store: a NUL, a lone surrogate, a datetime without a zone or outside the years 1 to 9999. They also refuse `NaN` and `Infinity`, which are not JSON.

```python
class OrderOut(Schema):
    id: UUID = Field(validation_alias="public_id")
    customer_id: UUID = Field(validation_alias="customer.public_id")
    status: OrderStatus
    total: Decimal


class OrderIn(InputSchema):
    customer_id: UUID
    note: str = Field(default="", max_length=500)


class OrderUpdateIn(InputSchema):
    # Optional, not nullable: the default is never read (exclude_unset).
    note: str = Field(default_factory=str, max_length=500)
    # Optional and nullable: null clears it.
    due_date: date | None = None
```

- A related object is its `public_id`: `validation_alias="customer.public_id"`, plus `default=None` if it can be null (the contract then lists the field as optional; a [resolver](https://django-ninja.dev/guide/response/#resolvers) keeps it required). In a request, the service looks it up in the caller's scoped queryset (404 if unknown).
- `PATCH` passes on only what the client sent: `body.model_dump(exclude_unset=True)`.
- Repeat `max_length` from the model, so clients see it. `full_clean()` checks the rest.
- Give each enum and schema a name of its own (`OrderStatus`, not a `Status` inside the model): of two with the same name, Ninja puts only the last in the contract.
- No `ModelSchema` (it changes the contract silently), no bulk or nested writes.

## Signed-in user

An operation takes `request: UserRequest` (`apps/users/requests.py`), so `request.user` is a `User`. An operation with `auth=None` takes `HttpRequest`.

Credentials are the `X-Session-Token` or the session cookie, which needs CSRF on writes ([clients.md](clients.md)). Without valid ones the answer is 401.

Selectors scope first, so another user's object is 404. For a visible object the caller may not change, the service raises `ApplicationError(..., code="permission_denied", status_code=HTTPStatus.FORBIDDEN)`.

An operation for staff, or for a permission that the admin grants, starts with that check. Django's `PermissionDenied` is the same 403:

```python
if not request.user.has_perm("catalog.change_product"):  # or request.user.is_staff
    raise PermissionDenied
```

Customers with several users each, and roles among them: [cookbook/organizations.md](cookbook/organizations.md).

## Caching

API and `/_allauth/` responses are `no-store`. `cache_page` and the per-site cache are banned: `X-Session-Token` is not in `Vary` ([ARCHITECTURE.md#caching](ARCHITECTURE.md#caching)).

## Pagination

A bare `@paginate` under the route decorator: `page` and `page_size`, 20 by default and at most 100. For an endless feed use Ninja's `CursorPagination` and always pass its ordering, `@paginate(CursorPagination, ordering=("-public_id",))`: the default, `-pk`, puts the integer pk in the cursor. It answers `{"results", "next", "previous"}` ([Ninja: pagination](https://django-ninja.dev/guide/pagination/)).

## Filtering and ordering

A `FilterSchema` and one `Literal` ordering parameter ([Ninja: filtering](https://django-ninja.dev/guide/filtering/)):

```python
@router.get("/", response={200: list[OrderOut], **ERRORS})
@paginate
def orders_list(
    request: UserRequest,
    filters: Query[OrderFilters],
    ordering: Literal["created_at", "-created_at"] = "-created_at",
) -> QuerySet[Order]:
    return filters.filter(order_list(user=request.user, ordering=ordering))
```

A filter that is more than a column is a method of the schema that returns a `Q`: `def filter_overdue(self, value: bool) -> Q`. The selector scopes to the caller first and orders by `(ordering, "-id")`. Never pass a free client string to `order_by()`. Every filter and ordering needs an index ([ARCHITECTURE.md#indexes](ARCHITECTURE.md#indexes)).

## Idempotent retries

A create that costs money takes an `Idempotency-Key` header, so that a client may repeat it: [cookbook/idempotent-create.md](cookbook/idempotent-create.md).

## Errors

```json
{"code": "not_found", "detail": "Not Found"}
```

Clients branch on `code`, never on `detail`, which is English and may change. `extra` carries structured context. A 422 adds Ninja's own list, `loc` ending in the field:

```json
{"code": "validation_error", "detail": "Invalid input.", "errors": [{"type": "string_too_long", "loc": ["body", "body", "name"], "msg": "String should have at most 255 characters", "ctx": {"max_length": 255}}]}
```

Every operation spreads `core.api.schemas.ERRORS` into `response=`, and adds `409: ErrorSchema` when a business rule can refuse the request:

```python
@router.post("/", response={201: OrderOut, 409: ErrorSchema, **ERRORS})
```

`handler400/403/404/500` in `core/errors.py` answer with the same body, and `ApiJsonErrorMiddleware` keeps `/api/` and `/_allauth/` JSON even with `DEBUG=True`.

### Domain errors

A broken business rule raises `core.exceptions.ApplicationError`: 409 by default, 403 for a visible object the caller may not change, 404 to hide one.

```python
raise ApplicationError(
    "Stock is not enough.", code="insufficient_stock", extra={"available": 2}
)
```

Django's `ValidationError` answers 422, with the field in `loc`; `ProtectedError` answers 409 `protected`. A duplicate answers 409 `already_exists`, whether `full_clean()` finds it or the database does because two requests raced. Give a constraint with a condition, an expression or its own message, and an `ExclusionConstraint`, `violation_error_code="already_exists"`, or `full_clean()` answers 422. Any other `IntegrityError` is a bug, a 500.

A duplicate tells the caller that the value exists: when that is private, make it unique per owner.

Keep `ATOMIC_REQUESTS` off: Ninja turns an exception into a response before Django sees it, so nothing would roll back. The service's `transaction.atomic` does.

### Error codes

Add every new code here in the same pull request; never rename one. A status without a code of its own answers its name (`bad_request`, `method_not_allowed`).

| Code | Status | Meaning |
| --- | --- | --- |
| `bad_request` | 400 | Not valid JSON, or rejected before a view (bad `Host`) |
| `not_authenticated` | 401 | No valid credentials |
| `permission_denied` | 403 | Not allowed, or a cookie write without CSRF |
| `not_found` | 404 | Missing or not visible to the caller |
| `method_not_allowed` | 405 | Method not on this route |
| `protected` | 409 | Has dependent records |
| `already_exists` | 409 | Unique value already used |
| `staff_account` | 409 | A staff member cannot delete their own account |
| `idempotency_key_reused` | 409 | The key belongs to another request |
| `request_too_large` | 413 | Over the proxy's body limit |
| `validation_error` | 422 | The request failed validation; see `errors` |
| `throttled` | 429 | Too many requests; see `Retry-After` |
| `server_error` | 500 | Unhandled error, no details |

## Throttling

`user` counts per user (`DJANGO_THROTTLE_USER_RATE`, 600/min) and `anon` per IP on operations with `auth=None` (`DJANGO_THROTTLE_ANON_RATE`, 60/min); nginx `limit_req` covers failed logins ([deploy.md#nginx](deploy.md#nginx)). An operation with a limit of its own subclasses `UserThrottle`, with its rate in `NINJA_DEFAULT_THROTTLE_RATES` under the scope:

```python
class CheckoutThrottle(UserThrottle):
    scope = "orders.checkout"


@router.post("/", throttle=[AnonThrottle(), UserThrottle(), CheckoutThrottle()], ...)
```

`throttle=` replaces the API's throttles, so list them too. Import them from `core.api.throttling`, never from `ninja.throttling`. Test that the call past the limit is 429.

## Breaking changes

`docs/openapi.json` is the contract; `lint` fails on drift and the `api-contract` job runs [oasdiff](https://github.com/oasdiff/oasdiff) on pull requests. Until a client uses the API, a red `api-contract` is only a reminder ([ci.md#required-checks](ci.md#required-checks)). From then on, never break it: add the replacement and [deprecate](#deprecating-endpoints-and-fields) the old.

```bash
git show origin/main:docs/openapi.json > /tmp/openapi-base.json
oasdiff breaking /tmp/openapi-base.json docs/openapi.json --fail-on ERR --severity-levels .github/oasdiff-levels.txt
```

### Deprecating endpoints and fields

`deprecated=True` on the route or `Field(deprecated=True)` ([Ninja](https://django-ninja.dev/guide/operations/#deprecated)), with the replacement added first.

## Contract conformance

`core/tests/test_openapi_conformance.py` runs [schemathesis](https://schemathesis.readthedocs.io/) against the schema: no request gets a 5xx, an undeclared status or a body the schema does not describe. A new detail route adds a factory to `OWNED_IDS`; in a nested route, the child belongs to the parent of the other factory, or every request is a 404.

## Out of scope: `/_allauth/`

allauth's format is `{"status": 400, "errors": [{"code", "message", "param"}]}` ([allauth headless API](https://docs.allauth.org/en/latest/headless/openapi-specification/)). Clients handle both. Notable:

- 401 is not always "signed out": `data.flows` lists what is pending, such as `verify_email` after a sign-up, or `reauthenticate` before a change of address (send the password to `/auth/reauthenticate` and repeat the request).
- A failed-login limit is 400 `too_many_login_attempts`; the other limits are 429. An ended or unknown token is 410 (drop it).
- No trailing slash on allauth routes.
- MFA and phone routes are inert ([auth/README.md](auth/README.md)).
- Of two signups that race for one address, one makes the account and the other may get 400 `email_taken`; promoting an address another account uses is 400 `email_taken` ([auth/threat-model.md#squatted-addresses](auth/threat-model.md#squatted-addresses)).
