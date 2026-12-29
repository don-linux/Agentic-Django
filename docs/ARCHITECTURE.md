# Architecture

How the template is shaped. Rules for code: [AGENTS.md](../AGENTS.md). Decisions: [DECISIONS.md](DECISIONS.md).

## Layers

Each app follows the [HackSoft Django Styleguide](https://github.com/HackSoftware/Django-Styleguide):

```mermaid
flowchart LR
  Client --> Api["api/: schemas and operations"]
  Api -->|writes| Services["services.py"]
  Api -->|reads| Selectors["selectors.py"]
  Services --> Models["models.py"]
  Selectors --> Models
  Services -.->|on commit| Tasks["tasks.py: Celery"]
  Tasks --> Services
```

- `models.py`: fields, constraints, small properties. Domain models inherit `core.models.BaseModel` ([Models](#models)).
- `services.py`: every write. Example: `apps.users.services.user_update`.
- `selectors.py`: every non-trivial read. Example: `apps.users.selectors.user_list`.
- `tasks.py`: thin Celery tasks, only when needed ([tasks.md](tasks.md)).
- `api/`: Ninja routers and schemas; validate, call one service or selector, return a schema ([api.md](api.md)).

### Services and selectors

- Names: `<entity>_<verb>` (`user_update`, `user_list`).
- Keyword-only, fully typed, plain values and model instances; never a `request` or schema.
- Writes: `@transaction.atomic`, `full_clean()` before `save(update_fields=[...])`, side effects with `core.tasks.enqueue_on_commit`, `select_for_update(no_key=True)` for read-modify-write (without `no_key`, adding a row that points to the locked one waits, and can deadlock).
- Errors: `ValidationError` or `ApplicationError` with a code from [api.md#error-codes](api.md#error-codes) ([api.md#domain-errors](api.md#domain-errors)).
- Reads return a `QuerySet` or one instance; the selector owns `select_related`, ordering and caching.
- Views, admin, commands and tasks all write through services. allauth owns the account flows; customize it in `apps/users/adapters.py`.

`core/tests/test_conventions.py` enforces the keyword-only signatures.

### Strict typing

mypy is strict on every module ([typing.md](typing.md)). Production code takes no explicit `Any` (`disallow_any_explicit`).

### Import contracts

`lint-imports` enforces `[tool.importlinter]` in `pyproject.toml`:

- Only `apps/<app>/api/`, `core/api/` and `tests/ninja/` import Django Ninja.
- Domain code never imports the API layer or `config`; `core` never imports an app.
- Inside an app: `api` → `admin` | `management` | `views` | `adapters` → `services` : `tasks` → `signals` → `selectors` → `models` → `managers`.
- An `ignored_imports` entry needs a comment.

### Models

- `BaseModel` gives `public_id` (UUIDv7, the API's `id`), `created_at` and `updated_at`. `User` declares its own `public_id`.
- `updated_at` is Django's [`auto_now`](https://docs.djangoproject.com/en/stable/ref/models/fields/#django.db.models.DateField.auto_now), which `BaseModel.save()` also adds to `update_fields`. Set it yourself in `QuerySet.update()` and `bulk_update()`.
- Foreign keys default to `PROTECT`, with `CASCADE` only for owned children listed in `CASCADE_ALLOWED`.
- Query methods go in a `QuerySet` subclass: `objects = OrderQuerySet.as_manager()` ([Django: managers](https://docs.djangoproject.com/en/stable/topics/db/managers/#creating-a-manager-with-queryset-methods)).

## Performance

- List selectors load everything the output schema reads (`select_related`, `prefetch_related`, `annotate`); schemas never query.
- Use `exists()`, bulk operations, and `iterator(chunk_size=2000)` for exports.
- Large admin tables: `list_select_related`, `show_full_result_count = False`, `raw_id_fields`, indexed search fields.
- Every list endpoint has a constant-query test; django-zeal fails N+1s.

### Indexes

- Every client-selectable ordering and filter needs an index.
- Composite: equality columns, then ordering columns, then `id`; name `<app>_<model>_<cols>_idx`.
- Large tables: `AddIndexConcurrently` with `atomic = False`.
- `iexact`/`istartswith` and admin `^field` need `OpClass(Upper("col"), name="text_pattern_ops")`.
- `icontains` needs `GinIndex(OpClass(Upper("col"), name="gin_trgm_ops"), name=...)`, and `TrigramExtension()` as the first operation of its migration ([Django: PostgreSQL extensions](https://docs.djangoproject.com/en/stable/ref/contrib/postgres/operations/)). Require three letters or more: fewer read the whole index.

## Caching

`core.cache_backend.ValkeyCache` everywhere but tests. Database 0 is the cache, 1 the Celery broker, 14 and 15 the integration tests.

- No cached reads ship. Every key has a TTL (Valkey runs `volatile-lru`).
- Sessions are in PostgreSQL only: Valkey down or restarted signs nobody out ([DECISIONS.md#accounts-and-data](DECISIONS.md#accounts-and-data)).
- `cache.clear()` is `FLUSHDB`: only `conftest.py` may call it.
- Outages: [security.md#valkey-outages](security.md#valkey-outages).

## Background tasks

```mermaid
sequenceDiagram
  participant App
  participant Django
  participant Valkey
  participant Worker as celery_worker
  participant Postgres
  App->>Django: POST /api/v1/reports/
  Django->>Postgres: INSERT pending, COMMIT
  Django->>Valkey: publish after commit
  Django-->>App: 202 Accepted, the report
  Valkey->>Worker: deliver
  Worker->>Postgres: lock, work, mark done
  App->>Django: GET /api/v1/reports/{id}/
```

No result backend: the outcome lives in the row; clients poll. Tasks may run twice, so they are idempotent. Email is not a task ([email.md](email.md)).

## Authentication

django-allauth headless; apps send `X-Session-Token` ([auth/README.md](auth/README.md)).

```mermaid
sequenceDiagram
  participant App
  participant Django
  participant Smtp as SMTP
  App->>Django: POST /_allauth/app/v1/auth/signup
  Django->>Smtp: verification code
  Django-->>App: 401, verify_email pending, session_token
  App->>Django: POST /_allauth/app/v1/auth/email/verify
  Django-->>App: 200, new session_token
  App->>Django: GET /api/v1/users/me/ with X-Session-Token
```

- Login by email; verification and reset by code. No `django.contrib.sites`.
- The diagram shows the app client; a browser gets a session cookie instead ([clients.md](clients.md)).
- CORS with credentials on `/api/` and `/_allauth/` for `CORS_ALLOWED_ORIGINS`; `Retry-After` and `X-Request-ID` are exposed.

## Deployment

```mermaid
flowchart LR
  Client --> HostProxy["Proxy on the host, TLS"]
  HostProxy -->|"127.0.0.1:8000"| Django["django: gunicorn and WhiteNoise"]
  Django --> Postgres["postgres_db"]
  Django --> Valkey["valkey: cache, broker"]
  Django --> Smtp["SMTP server"]
  Worker["celery_worker"] --> Valkey
  Worker --> Postgres
  HostProxy -->|"/media/"| MediaDir["uploads folder"]
```

- Containers run with `no-new-privileges`, `cap_drop: ALL`, a read-only root and memory limits; only Django publishes a port, on `127.0.0.1`.
- Database timeouts: statement 30 s, idle in transaction 60 s, connect 5 s; the worker gets 300 s.
- Request ids: `RequestIdMiddleware` keeps a valid `X-Request-ID` or makes one; it is in every log line, Sentry event and task. Read it with `core.middleware.request_id_var.get()`.
- `APP_RELEASE` stamps logs, Sentry and the image.
- Probes: `/health/live/` (no dependencies) and `/health/` (database and Valkey, 503 when either is down). Commands: [deploy.md](deploy.md).
