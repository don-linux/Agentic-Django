# Architecture

Why the template is shaped this way. Rules for code: [AGENTS.md](../AGENTS.md). A local Graphify graph complements this page ([development.md#graphify](development.md#graphify)).

## Layers

Each app follows the [HackSoft Django Styleguide](https://github.com/HackSoftware/Django-Styleguide) ([ADR 0009](decisions/0009-business-logic-in-services-and-selectors.md)):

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

- `models.py`: fields, constraints, small properties. Invariants in DB constraints, revalidated by `full_clean()` in services. Domain models inherit `core.models.BaseModel` ([cookbook/base-model.md](cookbook/base-model.md)); `User` is `AbstractBaseUser` + `PermissionsMixin` ([ADR 0010](decisions/0010-user-extends-abstractbaseuser-and-permissionsmixin.md)). File fields: [files.md](files.md). Append-only and audit-log recipes: [data.md](data.md).
- `services.py`: every write ([Services and selectors](#services-and-selectors)). Example: `apps.users.services.user_update`.
- `selectors.py`: every non-trivial read, and any cache of it. Example: `apps.users.selectors.user_visible`.
- `tasks.py` (only when needed): thin Celery tasks ([Background tasks](#background-tasks)).
- `api/`: Ninja routers, operations and schemas; validate, call one service or selector, return a schema ([api.md](api.md)). Mounted in `config/api.py` under `/api/v1/`.

Tests mirror the split ([development.md#test-layout](development.md#test-layout)).

### Services and selectors

Business logic stays out of `api/`, so another API framework only replaces `api/`:

- **Names:** `<entity>_<verb>` (`user_update`, `user_list`). One module per layer; a large app may make it a package.
- **Signatures:** keyword-only, fully typed, plain values and model instances; never a `request`, schema or response.
- **Writes:** `@transaction.atomic`, `full_clean()` before `save(update_fields=[...])`, side effects via `core.tasks.enqueue_on_commit` / `on_commit`, `select_for_update()` for read-modify-write; return the instance.
- **Errors:** Django `ValidationError` or `core.exceptions.ApplicationError` with a code from [api.md#error-codes](api.md#error-codes); never an HTTP status ([api.md#domain-errors](api.md#domain-errors)).
- **Reads:** a `QuerySet` (lists) or one instance; the selector owns `select_related`, `prefetch_related`, ordering and caching.
- **Callers:** views, admin, commands and tasks all write through services.
- **Accounts:** allauth owns signup, login, verification, reset, sessions and MFA; customize via `apps/users/adapters.py`, no services.
- **Tests:** `tests/services/test_<function>.py`, `tests/selectors/`, no HTTP client.

`scripts/checks/layers.py` enforces signatures and imports.

### Strict typing

The domain layer (services, selectors, models, managers, `core.exceptions`, `core.errors`, `core.tasks`, `core.models`, and `core.sentry` as the last filter before events leave) gets the rest of mypy `--strict` plus `disallow_any_explicit`: its signatures are the contract another framework would call. Pass-through arguments are `object`; narrow library `Any` at the line, never suppress ([typing.md](typing.md)).

### Import contracts

`lint-imports` enforces `[tool.importlinter]` in `pyproject.toml`; a failure names the import:

- Only `apps/<app>/api/`, `core/api/` and `tests/ninja/` import Django Ninja.
- Domain code never imports the API layer or `config`.
- `core` never imports an app (except `core/tests/` and the `config` it loads); a command writing app data lives in that app.
- Inside an app: `api` → `admin` | `management` | `views` | `adapters` → `services` : `tasks` → `signals` → `selectors` → `models` → `managers` (`|` never import each other; `services` and `tasks` may). Unlisted modules are unchecked.
- An `ignore_imports` entry needs a comment saying why.

Model details the code relies on:

- `public_id` is UUIDv7 ([ADR 0003](decisions/0003-public-uuidv7-ids.md)).
- Timestamps come from the DB clock (`Now()`), so a new row has `created_at == updated_at`; `save()` reads `updated_at` back via `RETURNING`, `save(update_fields=[])` leaves it. `BaseQuerySet.update()` bumps it; `bulk_update()` does not.
- FKs: `PROTECT` by default (409 `protected` on delete); `CASCADE` only for owned children in `CASCADE_ALLOWED`; `SET_NULL` only where losing the link is fine.
- `User` has one `name` field ([data.md](data.md)). `UserManager` extends `BaseUserManager`; `normalize_email` NFKC-normalizes, strips and lowercases the whole address.

## Performance

- List selectors return querysets with `select_related`/`prefetch_related` for everything the output schema reads; operations never declare relations. Counts and sums come from `annotate()`.
- Output schemas never query: no dotted aliases, resolvers or nested schemas over unloaded relations.
- `exists()`, `bulk_create`/`bulk_update`/`update()`, `iterator(chunk_size=2000)` for exports; `only()`/`defer()` only for wide columns the schema does not read.
- `request.user` is already loaded.
- A client-sendable duplicate is checked in the service first (409, [api.md#duplicates](api.md#duplicates)); `full_clean()` stays the backstop.
- Large-table admin: `list_select_related`, `show_full_result_count = False`, `raw_id_fields`/`autocomplete_fields`, `=`/`^` search fields backed by an index.
- Query budgets and constant-query tests on every endpoint; django-zeal fails N+1s.

### Indexes

- Default ordering is the pk; any other ordering a client may pick, and every list filter, needs an index (`scripts/checks/list_indexes.py` checks orderings).
- Composite index: equality filters, then ordering columns in the same direction, then `id`; name `<app>_<model>_<cols>_idx` within Django's 30 characters.
- `BaseModel` does not index `created_at`; add one per model when needed.
- Large tables: `AddIndexConcurrently` with `atomic = False`. A failed concurrent build leaves an `INVALID` index: `DROP INDEX CONCURRENTLY <name>` and migrate again.
- `iexact`/`istartswith` and admin `^field` compile to `UPPER(col) LIKE 'TERM%'`: index `OpClass(Upper("col"), name="text_pattern_ops")`. `core/tests/test_admin_search_indexes.py` checks admin searches against the plan.

## Caching

`core.cache_backend.ValkeyCache` (Django's `RedisCache` plus forced TTLs and an outage policy) everywhere but tests (LocMem):

| Database | Use |
| --- | --- |
| 0 | Cache: throttles, allauth limits, axes counters, cached sessions |
| 1 | Celery broker |
| 2 | Reserved for a result backend (not used, [NEXT-STEPS.md](NEXT-STEPS.md#per-project-options)) |
| 14, 15 | Valkey integration tests |

- No cached reads ship. Valkey runs `volatile-lru`, so every key has a TTL (`timeout=None` becomes `VALKEY_MAX_TTL`, 30 days, a top-level `CACHES` key) and the TTL-less queue is never evicted.
- Sessions are `cached_db` via `core.session_store`; the DB row is durable, so restarting Valkey signs nobody out.
- Outages: [security.md#valkey-outages](security.md#valkey-outages). HTTP caching: [api.md#caching](api.md#caching).
- Never derive `DJANGO_CACHE_VERSION` from `APP_RELEASE` (every deploy would reset rate limits).
- `cache.clear()` is `FLUSHDB`: only `conftest.py` may call it (`scripts/checks/cache_clear.py`).

## Background tasks

Celery is wired with a worker but no business task (`core.ping` is for tests and smoke checks). Recipes: [tasks.md](tasks.md).

```mermaid
sequenceDiagram
  participant App
  participant Django
  participant Valkey
  participant Worker as celery_worker
  participant Postgres
  App->>Django: POST /api/v1/reports/
  Django->>Postgres: INSERT the report as pending, COMMIT
  Django->>Valkey: publish the task, after the commit
  Django-->>App: 202 Accepted, Location
  Valkey->>Worker: deliver
  Worker->>Postgres: lock the row, do the work, mark it done
  App->>Django: GET /api/v1/reports/{id}/
  Django-->>App: 200, status
```

- `config/celery.py` reads `CELERY_*` settings and autodiscovers `tasks.py`. No result backend: the outcome lives in the row the task updates; clients poll.
- `enqueue_on_commit`: nothing published on rollback; a broker failure after commit is logged and the request succeeds. Work that must never be lost uses an outbox ([tasks.md](tasks.md#recipe-work-that-must-not-be-lost)).
- `acks_late`: tasks may run twice, so they are idempotent; hard time limit (30 min) < visibility timeout (1 h).
- Worker logs are JSON with `task_id`, `task_name` and the enqueuing `request_id`. Beat is an optional profile. Tests run tasks inline.
- Email is not a task: codes never sit in the broker ([email.md](email.md)).

## Authentication

django-allauth headless (`HEADLESS_ONLY = True`, [ADR 0002](decisions/0002-accounts-through-allauth-headless.md)); apps send `X-Session-Token`.

```mermaid
sequenceDiagram
  participant App
  participant Django
  participant Smtp as SMTP
  App->>Django: POST /_allauth/app/v1/auth/signup
  Django->>Smtp: verification code
  Django-->>App: 401, verify_email pending, session_token
  App->>Django: POST /_allauth/app/v1/auth/email/verify with X-Session-Token
  Django-->>App: 200, authenticated
  App->>Django: GET /api/v1/users/me/ with X-Session-Token
  Django-->>App: 200
```

- Email goes out inside the request; on SMTP failure `AccountAdapter.send_mail` logs and returns the normal pending flow (the client can resend).
- Login by email, no username; verification and reset by code. `FRONTEND_URL` fills `HEADLESS_FRONTEND_URLS` for notification emails.
- The API tries `X-Session-Token` (`core.api.auth`), then the staff-only session cookie. Token sessions are read from Valkey per request.
- CORS on `^/(api|_allauth)/.*$` for `CORS_ALLOWED_ORIGINS`; `CORS_EXPOSE_HEADERS` exposes `Location`, `Retry-After`, `X-Request-ID`.
- `allauth.mfa` is installed but inert (`MFA_SUPPORTED_TYPES = []`, [auth/](auth/README.md)). No `django.contrib.sites` (the domain lives in `ALLOWED_HOSTS` and `FRONTEND_URL`). Signup open by default (`DJANGO_SIGNUP_OPEN`).

## Settings

| Module | Used by | Email | Cache | Tasks |
| --- | --- | --- | --- | --- |
| `config.settings.local` | `manage.py`, dev container | Mailpit (SMTP) | Dev Valkey, DB 0 | Dev `celery_worker` |
| `config.settings.test` | pytest, mypy | locmem | LocMem | Inline, in-memory transport |
| `config.settings.production` | Production image | `DJANGO_MAILER_*` SMTP | Valkey, DB 0 | `celery_worker` service |

- Environment through typed classes ([settings.md#environment-variables](settings.md#environment-variables)). Email uses Django 6.1 `MAILERS`; production error mail uses the `admin-logging` mailer, which drops messages on SMTP failure.
- `config/celery.py` defaults to production settings; the dev worker sets `config.settings.local`.

## Deployment

```mermaid
flowchart LR
  Client --> HostProxy["Proxy on the host, TLS"]
  HostProxy -->|"127.0.0.1:8000"| Django["django: gunicorn and WhiteNoise"]
  Django --> Postgres["postgres_db: data, sessions"]
  Django --> Valkey["valkey: cache, session cache, broker"]
  Django --> Smtp["SMTP server"]
  Django --> MediaDir["uploads folder"]
  Worker["celery_worker"] --> Valkey
  Worker --> Postgres
  Worker --> MediaDir
  Beat["celery_beat, optional"] --> Valkey
  HostProxy -->|"/media/"| MediaDir
```

- `docker/prod/Dockerfile`: UID 1000, static files collected at build (WhiteNoise, hashed names), `APP_RELEASE` → env var and OCI `revision`. Base images pinned by tag and digest; Debian security updates at build; no pip; Trivy fails on fixed HIGH/CRITICAL ([ci.md](ci.md)).
- `docker/prod/start.sh`: `check --deploy`, `docker/prod/migrate.sh` (with `DJANGO_MIGRATE_LOCK_TIMEOUT_MS`, no statement timeout), then gunicorn. Several replicas: `DJANGO_MIGRATE_ON_START=false` and run `migrate.sh` once per deploy.
- `docker/prod/start-worker.sh`: the worker starts after `django` is healthy, also runs `check --deploy`. Run exactly one `celery_beat` (`--profile beat`).
- Database timeouts (sent as libpq `options`, overriding `PGOPTIONS`): `CONN_MAX_AGE` 60 s with `CONN_HEALTH_CHECKS`; `POSTGRES_CONNECT_TIMEOUT` 5 s, also [`tcp_user_timeout`](https://www.postgresql.org/docs/current/libpq-connect.html#LIBPQ-TCP-USER-TIMEOUT) so a dead peer frees the thread; `POSTGRES_STATEMENT_TIMEOUT_MS` 30 s; `POSTGRES_IDLE_IN_TRANSACTION_TIMEOUT_MS` 60 s (above nginx's 35 s). The worker gets 300 s for both (`CELERY_POSTGRES_*`). PgBouncer: [deploy.md#pgbouncer](deploy.md#pgbouncer).
- Containers: `no-new-privileges`, `cap_drop: ALL`, read-only root, pids and memory limits (`DOCKER_PROD_*_MEM_LIMIT`; django above the login-burst peak, [NEXT-STEPS.md](NEXT-STEPS.md#capacity)). PostgreSQL runs as uid 70 ([image notes](https://github.com/docker-library/docs/blob/master/postgres/README.md#arbitrary---user-notes)) with 256 MB `/dev/shm`; Valkey as its unprivileged user.
- Valkey AOF (`appendonly yes`, `everysec`) in `valkey_data`: only queued tasks exist nowhere else. `VALKEY_MAXMEMORY` 256 MB.
- No published ports for PostgreSQL, Valkey or Celery (`core/tests/test_compose.py`); Django on `127.0.0.1` only (Docker ports bypass the host firewall).
- The host proxy terminates TLS, sends `X-Forwarded-Proto` and `X-Forwarded-For`, serves `/media/`.
- Uploads: a host bind mount (`DOCKER_PROD_DJANGO_UPLOADS_PATH`, e.g. `/srv/project-name/uploads`) at `/app/uploads`, files in `uploads/public` (`DJANGO_MEDIA_ROOT`); `start.sh` exits if it cannot write. Uploads over 2.5 MB spool to the `/tmp` tmpfs (256 MB, counted in `mem_limit`): keep it ≥ `client_max_body_size × workers × threads` or set `FILE_UPLOAD_TEMP_DIR` inside the mount.
- Request ids: `core.middleware.RequestIdMiddleware` keeps a valid `X-Request-ID` or makes one; returned in the header, in every log line, on Sentry events and on tasks. Read it with `core.middleware.request_id_var.get()` (`"-"` outside a request); the request has no attribute. A task without one logs its task id. Logs are JSON in production (`DJANGO_LOG_FORMAT`); gunicorn's access log uses `X-Forwarded-For` and the request id ([deploy.md#gunicorn](deploy.md#gunicorn)).
- Probes, answered by `HealthCheckMiddleware` before `SecurityMiddleware` and `CommonMiddleware` (no HTTPS redirect, no host check): `GET /health/live/` is `ok` without dependencies; `GET /health/` runs `SELECT 1` and `ValkeyCache.ping()` (one `EXPIRE` on `project:1:health:ping`, so `VALKEY_USERNAME` needs write access) and answers 503 `database unavailable`/`cache unavailable`. `HEAD` like `GET`; other methods 405.
- The container healthcheck hits `/health/` every 10 s (unhealthy after 3 failures); the worker's runs `celery inspect ping` every 60 s. `restart: unless-stopped` only restarts exited processes, so an unhealthy django recovers in place instead of crash-looping in `migrate`.
- The host proxy should also gate on `/health/` (Docker health is invisible to it); orchestrators use `/health/live/` for liveness and `/health/` for readiness. nginx lets only `127.0.0.1` reach `/health/`.
