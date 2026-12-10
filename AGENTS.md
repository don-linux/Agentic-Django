# AGENTS.md

Django 6.1 on Python 3.14, managed with uv. Pure JSON API with Django Ninja (Pydantic schemas, OpenAPI 3.1 in `docs/openapi.json`); accounts through django-allauth headless. No HTML views, no i18n (`USE_I18N = False`), no `django.contrib.sites`. Valkey is on by default (cache DB 0, Celery broker DB 1). Celery is wired and a worker runs by default; no business task ships.

[docs/README.md](docs/README.md) · [NEXT-STEPS](docs/NEXT-STEPS.md) · [architecture](docs/ARCHITECTURE.md) · [API](docs/api.md) · [data](docs/data.md) · [security](docs/security.md) · [email](docs/email.md) · [files](docs/files.md) · [tasks](docs/tasks.md) · [settings](docs/settings.md) · [development](docs/development.md) · [deploy](docs/deploy.md) · [CI](docs/ci.md)

Mandatory rules and links only. The "why" is in `docs/`, and the reasons for each design decision in [docs/decisions/](docs/decisions/README.md): read the record before undoing what it covers. Recipes are in `.agents/skills/`. Do not copy area-doc material back here.

## Init

- A repository made with *Use this template* already has `main`. A fresh folder copy: `git init -b main` first (CI runs on `main`).
- If `pyproject.toml` still says `name = "project"`, run [.agents/skills/personalize-django-template](.agents/skills/personalize-django-template/SKILL.md) before anything else, unless the task is to change the template itself.
- At kickoff, fill **Domain invariants** below with the product's rules, before adding domain apps. Do not create a glossary file.

## Language

All shipped repository text is English ([surface list](.agents/rules/only-english-code.md), keep in lockstep). No `gettext_lazy`, translation files or `LocaleMiddleware`.

- Translate a Spanish (or other) domain term yourself into an English identifier, without asking and without a glossary (`docs/glossary.md` is banned). Follow existing models: short PascalCase types, snake_case fields, no `Model`/`Data` filler. "documentos casa" → `HouseDocument` (not `DocumentosCasa`, `HouseDocumentsModel`). If several fit, pick one, use it consistently, mention it in the report.
- Spanish by design, do not translate: `bruno/` request/folder names and console messages (URLs, JSON keys, headers stay English; the personalize skill sets the collection name) and [the personalize skill](.agents/skills/personalize-django-template/SKILL.md). Conversation and planning may use any language.

## Layout

`config/`: settings (`base`, `local`, `test`, `production`), URLs, WSGI, Celery app. `apps/<app>/`: `models.py`, `services.py` (writes), `selectors.py` (reads), `api/`, `tests/`; service and selector rules in [docs/ARCHITECTURE.md#services-and-selectors](docs/ARCHITECTURE.md#services-and-selectors). Set `AppConfig.name = "apps.<app>"` (never a bare `"<app>"`) and register that dotted path in `LOCAL_APPS`. `core/`: shared code. `templates/`: allauth plain-text email only. `docker/dev/` and `docker/prod/`: one stack per environment (`.devcontainer/` reuses dev). `bruno/`: Spanish display names, English URLs. [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md#layers) · [docs/settings.md](docs/settings.md)

## Skills

- [.agents/skills/personalize-django-template](.agents/skills/personalize-django-template/SKILL.md) — first, when `name = "project"`.
- `.agents/skills/add-model-endpoint` — model, selector, schemas, Ninja operations, router, error tests, Bruno request.
- `.agents/skills/maintain-django-template` — read-only audit of outdated dependencies, images, hooks, actions, tool pins and end-of-life dates, then a tiered upgrade plan; upgrades only after approval.
- Optional `.agents/skills/graphify`: local use only; see **Graphify**.

`.claude/skills` links to `.agents/skills`, so Claude Code finds the same skills.

## Commands

Run inside the dev container (`docker compose -f docker/dev/compose.yaml exec django ...` from the host, or directly in the Dev Container). A second checkout needs its own `PROJECT_NAME` and `DOCKER_DEV_*_PORT` values. [docs/development.md](docs/development.md#checks) · [dev-stack](docs/development.md#dev-stack) · [worktrees](docs/development/with-docker.md#worktrees) · [CI](docs/ci.md)

```bash
python manage.py seed_dev   # idempotent dev users (DEBUG only); apps add data in apps/<app>/seed.py
scripts/check.sh            # or scripts/check.sh lint / test
python manage.py export_openapi_schema --settings config.settings.test --api config.api.api --indent 2 > docs/openapi.json
```

- Tests marked `valkey` need the dev-stack Valkey (`pytest -m "not valkey"` skips them); Valkey writes go through the `valkey` fixture, whose `run_prefix` isolates xdist workers ([parallel runs](docs/development.md#parallel-runs)). `scripts/check.sh test` runs `-n auto`; bare `pytest` is one process.
- Typing: ty, mypy (django-stubs) and pyright all run in lint, each for what only it checks ([docs/typing.md](docs/typing.md)). pyright is strict on `apps/*/api/`, `core/api/`, `core/sentry.py` only (except `auth.py`, [permanent](docs/typing.md#permanent)): no `Unknown` ([strict-api](docs/typing.md#strict-api)).
- Annotate every model field with its django-stubs generic; mark overrides `@override` ([overrides](docs/typing.md#overrides)).
- Prefer a real type to a suppression. Suppressions are rule-scoped per checker (`# ty: ignore[rule]`, `# type: ignore[code]`, `# pyright: ignore[rule]`; mypy's first on a shared line); a lasting one goes in [typing.md#upstream-workarounds](docs/typing.md#upstream-workarounds).

## API

[docs/api.md](docs/api.md). Staff-only Swagger, not in production: `/api/v1/docs/`. Or use Bruno.

- Routes: `/api/v1/`, kebab-case static segments, trailing `/` (missing → 404, no redirect). `/_allauth/` has no trailing slash. The admin still redirects.
- Thin views: validate, call one service or selector, return a schema. Selectors own the query shape.
- Expose `public_id` (UUIDv7) as string `id` and look up by it; integer pks never leave the server, `/_allauth/` included. Scope lookups to the requester; test that another user's object is 404.
- Request schemas: `extra="forbid"` (unknown key → 400 `unknown_field`), strict types (`StrictFloat`, `StrictBool`); datetimes and UUIDs in a body use `UTCDateTime`/`PublicId` from [cookbook/request-types.md](docs/cookbook/request-types.md), added with the first such field; integers, dates and decimals need a type added first ([field types](docs/api.md#field-types)).
- Errors: `{"code", "detail"}` (+ `fields`); `/_allauth/` keeps allauth's format. Raise `ApplicationError` with a registered code, never a Ninja/Django HTTP exception for a domain rule. Unauthenticated resource requests → 401 with `WWW-Authenticate: X-Session-Token`.
- `/api/v1/docs/` and `/api/v1/schema/` are staff-only; the docs page is not a JSON resource.
- Lists paginate, order on an indexed column, index their filters, and register their selector in `LIST_SELECTORS` (`scripts/checks/list_indexes.py`).
- `/api/` is `no-store`; never cache session-dependent responses; `cache_page` is banned (ruff `TID251`).
- One API, `/api/v1/`: every change is compatible; deprecate before removing ([ADR 0019](docs/decisions/0019-one-api-on-api-v1.md)). `docs/openapi.json` is the committed contract.
- Scoped throttle: `throttle=[AnonThrottle(), UserThrottle(), ScopedThrottle(scope="<app>.<action>")]` (`core.api.throttling`; replaces the API-level list), rate in `NINJA_DEFAULT_THROTTLE_RATES`, test that call N+1 is 429 `throttled`.

[paths](docs/api.md#paths) · [representation](docs/api.md#representation) · [errors](docs/api.md#error-codes) · [pagination](docs/api.md#pagination) · [caching](docs/api.md#caching) · [throttling](docs/api.md#throttling) · [deprecation](docs/api.md#deprecating-endpoints-and-fields)

## Data

Domain models inherit `core.models.BaseModel` (`public_id`, `created_at`, `updated_at`), which the first domain model adds from [docs/cookbook/base-model.md](docs/cookbook/base-model.md) with its tests. `User` is the exception: `AbstractBaseUser` + `PermissionsMixin` with its fields declared explicitly, plus its own `public_id`; it does not inherit `BaseModel` and has no timestamps. Its manager extends `BaseUserManager`, never Django's `UserManager`, which requires `username` ([ADR 0010](docs/decisions/0010-user-extends-abstractbaseuser-and-permissionsmixin.md)). `QuerySet.update()` bumps `updated_at`; `bulk_update()` does not. FKs default to `PROTECT`; `CASCADE` only for owned children in `CASCADE_ALLOWED` (`scripts/checks/on_delete.py`). Persist records by deactivating them. Users are never deleted through the ORM (`delete()` raises): deactivate, anonymize, or, as an operator, `manage.py hard_delete_user` ([docs/user-deletion/](docs/user-deletion/README.md)). Enforce invariants in the database and with `full_clean()`. Reference data: data migrations; demo data: `apps/<app>/seed.py`. No JSON fixtures. [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md#layers) · [docs/data.md](docs/data.md) · [encryption](docs/security.md#recipe-encrypting-sensitive-fields)

### Domain invariants

One bullet each: the rule, where it is enforced, and the proving test. Fill product rules at kickoff; agents must not break them.

Template (already enforced):

- Email is unique case-insensitively (`UniqueConstraint(Lower("email"), name="users_user_email_ci_uniq")`, `User.clean` / `normalize_email`; `apps/users/tests/test_managers.py`).
- Users are deactivated or anonymized, never deleted through the ORM (`User.delete()` and the queryset's `delete()` raise; the admin has no delete permission; [docs/user-deletion/](docs/user-deletion/README.md); `apps/users/tests/test_deletion.py`, `apps/users/tests/services/test_user_deactivate.py`, `apps/users/tests/http/test_admin.py`).
- The API identifier is `public_id` (UUIDv7), never the integer pk, including `/_allauth/` (`apps/users/tests/http/test_views.py`, `apps/users/tests/http/test_headless_auth.py`).

Product:

None yet.

## Services

Keyword-only arguments, `transaction.atomic`, `full_clean()` before save. Side effects (email, tasks, cache invalidation, webhooks, files) run in `transaction.on_commit(...)` — `enqueue_on_commit` already does this. Read-modify-write uses `select_for_update()` inside that transaction.

## Caching (Valkey)

[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md#caching) · [access](docs/security.md#valkey-access) · [outages](docs/security.md#valkey-outages)

Valkey is the only shared-state store. Never `LocMemCache` or `DatabaseCache` outside tests. DBs: 0 cache, 1 broker; the `valkey` suite uses 14 (broker) and 15 (cache) with its own prefix — never `FLUSHDB`. Never put credentials or a DB number in `VALKEY_URL`, and never log a Valkey or broker URL.

The template caches no reads. A project that caches one does it in the selector, never in a view, and never caches `request.user`, auth, permissions, or strictly consistent data. Per-user data includes `user.pk` (or the tenant id) in the key; never put PII in a key. Every key has a TTL; never pass `timeout=None`. Cache plain data, not model instances. The writing service drops the stale entries in `transaction.on_commit`.

Sessions are `cached_db`: delete with `SessionStore`, never a `Session` queryset. Reads/writes fail open; deletes raise (except allauth and axes keys); `/health/` is 503 while Valkey is down. Never `cache.clear()` outside `conftest.py` (`scripts/check.sh lint`; it is `FLUSHDB`). Never tie `DJANGO_CACHE_VERSION` to `APP_RELEASE`.

## Background tasks (Celery)

[docs/tasks.md](docs/tasks.md) · [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md#background-tasks). Wired in `config/celery.py` (broker on Valkey DB 1); a worker runs by default; no business task ships.

Add a task only when the work does not fit a request. `@shared_task` in `tasks.py` with `name="<app>.<task>"`. No `django.tasks` (Ruff `banned-api`). Tasks are thin (load by ID, call a service). Pass IDs and plain JSON kwargs, never models, files, or secrets. Enqueue with `core.tasks.enqueue_on_commit`, never `delay()` / `apply_async()` / `delay_on_commit()`. Tasks must be idempotent. Retry only transient errors, never `Exception`. Results are not stored; the API returns 202 and the client polls. Soft time limit < hard < `visibility_timeout` (a test enforces it). Statement timeouts: [docs/tasks.md](docs/tasks.md#database-timeouts-in-tasks). Eager mode and `memory://` exist only in `config/settings/test.py`; production refuses both. Tests: `task.apply(kwargs=...)` and `django_capture_on_commit_callbacks(execute=True)` plus a patched `apply_async` (one call after commit, none after rollback). Periodic tasks: `CELERY_BEAT_SCHEDULE` and the `beat` profile (one replica).

## Testing

[docs/development.md](docs/development.md#pytest) · [fixtures](docs/development.md#test-fixtures) · [N+1](docs/development.md#n-plus-one) · [coverage](docs/development.md#coverage) · [layout](docs/development.md#test-layout)

- Layout: `apps/<app>/tests/{services,selectors,http,ninja}/`, `core/tests/{http,ninja}/`, plus model/manager tests. `http/` is the HTTP contract: `django.test.Client` (`client`, `user_client`, `admin_client`), literal `/api/v1/...` paths, no `ninja` import; never change an `http/` assertion after a framework change, only the client or setup. `ninja/` tests Ninja itself.
- A test module never imports another (shared helpers go in a support module); enforced by the `api-framework-in-api-layer` contract and `scripts/checks/test_imports.py`. Markers `http`/`ninja` follow the directory.
- Shared fixtures in root `conftest.py`; one factory-boy factory per model; no JSON fixtures. Assert status, error `code` and body shape.
- `core/tests/test_openapi_conformance.py` (schemathesis) fuzzes every published operation; a failure is a server or schema bug to fix, no exceptions ([contract-conformance](docs/api.md#contract-conformance), ADR 0013).
- Every endpoint: 401, 403 (if applicable), 404 for another user's object, 400 validation, happy path, an exact query budget, and `assert_constant_queries` for lists. Every service tests its `full_clean()` failure.
- zeal fails N+1: fix the selector; allowlist only third-party models. Warnings are errors. Register custom markers in `pyproject.toml`. Paginated querysets are ordered.
- `fail_under = 98` branch coverage: never lower it, do not ratchet toward 100.

## Migrations

Name them `--name <verb_noun>`. Never edit a migration that may already have been applied. Every `RunPython` has a `reverse_code` and uses `apps.get_model`. CI unapplies and reapplies local apps (`scripts/local_apps_with_migrations.py`). [docs/ci.md](docs/ci.md#reversible-migrations)

A non-nullable or unique column on a populated table takes three migrations (add nullable, backfill, constrain). A callable default such as `uuid.uuid7` may stamp every existing row with one value. Large indexes: `AddIndexConcurrently` with `atomic = False`. Several django replicas: `DJANGO_MIGRATE_ON_START=false` and `docker/prod/migrate.sh` once per deploy. [docs/deploy.md](docs/deploy.md#migrate)

## Security, email, and files

Read env vars only through the typed classes in `config/settings/env.py` (pydantic-settings): a variable is a field of the class of the settings module that reads it, read as `_env.NAME`; never `os.environ` in settings. New production variables also go in `docker/prod/.env.example`. Production refuses example or weak secrets (`config/settings/guards.py`). [docs/settings.md](docs/settings.md#environment-variables) · [docs/security.md](docs/security.md#production-secrets)

Email uses `MAILERS`, not `EMAIL_*`. Dev → Mailpit; tests → locmem. Send email in the request; Celery is a per-project option. [docs/email.md](docs/email.md). `FileField`/`ImageField`: `upload_to` generates the name (never the client filename), plus an extension allow-list and a size limit; no unsanitized HTML/SVG. [docs/files.md](docs/files.md)

A model with a file follows `.agents/skills/add-model-endpoint` plus [docs/files.md](docs/files.md) (the `default` storage is public, multipart `File` parameters only on the upload).

New auth or secret headers go in `core.sentry.SENSITIVE_HEADERS`. Sentry's `RedisIntegration` and the Django cache spans stay disabled, and `data_collection` keeps `queues` off. django-axes protects only the admin login (`core.admin_lockout.is_outside_admin`). [docs/security.md](docs/security.md#error-tracking) · [admin lockout](docs/security.md#admin-lockout)

## Dependencies and commits

Pin dependencies with `==` and commit `uv.lock`. Run `uv lock` and `uv add --no-sync`, then `uv sync --locked` in the container; the dev container runs as your `HOST_UID`, so `uv.lock` stays yours ([running as root](docs/development/with-docker.md#running-as-root)). Apply Django and django-allauth security releases at once. A failing `audit` job is fixed by bumping the pin, never by ignoring it, unless `--ignore-vuln <ID>` is justified in a comment with an expiry date. [docs/ci.md](docs/ci.md#audit)

Commits follow Conventional Commits in English (`feat:`, `fix:`, `test:`, `docs:`, `refactor:`, `chore:`, `ci:`), imperative mood.

## Graphify

Optional local tool; it complements [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and does not replace it. Run with `--code-only` and `GRAPHIFY_BACKEND=none`. No Graphify Cloud, no `--strict`. Output: `graphify-out/` (gitignored). [docs/development.md](docs/development.md#graphify)
