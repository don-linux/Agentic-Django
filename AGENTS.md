# AGENTS.md

Django 6.1 on Python 3.14, managed with uv. Pure JSON API with Django Ninja (OpenAPI 3.1 in `docs/openapi.json`); accounts through django-allauth headless. No HTML views, no i18n, no `django.contrib.sites`. Valkey: cache DB 0, Celery broker DB 1. A Celery worker runs; no business task ships.

Rules and links only; the why is in [docs/](docs/README.md) and [docs/DECISIONS.md](docs/DECISIONS.md) (read it before undoing a decision). Recipes are in `.agents/skills/`.

## Init

- If `pyproject.toml` says `name = "project"`, run [personalize-django-template](.agents/skills/personalize-django-template/SKILL.md) first, unless the task is to change the template itself.
- At kickoff, fill **Domain invariants** below before adding domain apps.

## Language

All repository text is English: code, comments, messages, docs and commits. No translations (`gettext`) or `LocaleMiddleware`. Translate a domain term in another language into an English identifier yourself, without a glossary: "documentos casa" → `HouseDocument`. Use that one name everywhere, and say in your report which one you chose. Types are short, without `Model` or `Data` as filler. Conversation may use any language.

## Layout

`config/`: settings, URLs, WSGI, Celery. `apps/<app>/`: `models.py`, `services.py` (writes), `selectors.py` (reads), `api/`, `tests/`; `AppConfig.name = "apps.<app>"`, registered in `LOCAL_APPS`. `core/`: shared code. `templates/`: allauth plain-text email. `docker/dev/`, `docker/prod/`. `bruno/`: requests for trying the API by hand. [ARCHITECTURE.md](docs/ARCHITECTURE.md#layers)

## Skills

- `personalize-django-template`: first, when `name = "project"`.
- `add-model-endpoint`: model, selector, service, schemas, Ninja operations, tests.
- `maintain-django-template`: audit outdated dependencies and pins, then a tiered upgrade plan; upgrade only after approval.

`.claude/skills` links to `.agents/skills`.

## Commands

Inside the dev container (`docker compose -f docker/dev/compose.yaml exec django ...`). [development.md](docs/development.md#checks)

```bash
scripts/check.sh            # or: lint / test / openapi
python manage.py export_openapi_schema --settings config.settings.test --api config.api.api --indent 2 > docs/openapi.json
```

- One test: `pytest apps/users/tests/http/test_views.py -k name`. Without Docker, prefix with `uv run --env-file .env`.
- Tests marked `valkey` need the dev Valkey.
- mypy, with the django-stubs and Pydantic plugins, is strict on the whole repository ([typing.md](docs/typing.md)).
- Mark overrides `@override`.
- Fix causes. Never add `noqa`, `type: ignore`, `skip`, `xfail` or `--deselect` to make a check pass; a lasting suppression names its rule and goes in [typing.md#permanent](docs/typing.md#permanent).

## API

Plain [Django Ninja](https://django-ninja.dev/), as its guide documents it. [api.md](docs/api.md)

- `/api/v1/`, kebab-case segments, trailing `/` (missing → 404). Thin views: validate, find the object through a scoped selector, call one service for a write, return a schema.
- Expose `public_id` as `id`; integer pks never leave the server (allauth's session ids are the exception). Scope lookups to the requester; another user's object is 404.
- Request bodies subclass `core.api.schemas.InputSchema`, list filters `core.api.schemas.FilterSchema`; fields are plain Pydantic types ([schemas](docs/api.md#schemas)).
- Errors are `{"code", "detail"}`; raise `ApplicationError` with a code registered in [api.md#error-codes](docs/api.md#error-codes), never an HTTP exception for a domain rule. Every operation spreads `ERRORS` into `response=`.
- Lists use a bare `@paginate`, on an indexed ordering.
- No `from __future__ import annotations` in a module with Ninja views.
- Never cache session-dependent responses; `cache_page` is banned.
- Once a client uses the API, every change is compatible: deprecate before removing. Regenerate `docs/openapi.json` with every API change.

## Data

- Domain models inherit `core.models.BaseModel`. `User` is `AbstractBaseUser` + `PermissionsMixin` with its own `public_id`; its manager extends `BaseUserManager`.
- Foreign keys default to `PROTECT`; `CASCADE` only for owned children in `CASCADE_ALLOWED`.
- Users are never deleted through the ORM: deactivate, anonymize or `hard_delete_user` ([user-deletion.md](docs/user-deletion.md)).
- Invariants live in the database and `full_clean()`. Reference data: data migrations. Demo data: the API (Bruno) or the admin. No JSON fixtures.

### Domain invariants

One bullet each: the rule, where it is enforced, the test that proves it.

Template:

- Email is unique case-insensitively (`users_user_email_ci_uniq`; `apps/users/tests/test_managers.py`).
- Users are never deleted through the ORM (`apps/users/tests/test_deletion.py`).
- The API identifier is `public_id`, never the pk; allauth shows a user by it too (`apps/users/tests/http/test_views.py`, `test_headless_auth.py`).

Product:

None yet.

## Services

Keyword-only arguments, `transaction.atomic`, `full_clean()` before save. Side effects run in `transaction.on_commit` (`enqueue_on_commit` does it). Read-modify-write uses `select_for_update(no_key=True)`.

## Caching (Valkey)

Valkey is the only shared-state store. The template caches no reads; a project caches in the selector, with `user.pk` in per-user keys, a TTL on every key, plain data only, and invalidation on commit. Never cache auth or permissions. Never `cache.clear()` outside `conftest.py`. [ARCHITECTURE.md#caching](docs/ARCHITECTURE.md#caching)

## Background tasks

Only for work that does not fit a request ([tasks.md](docs/tasks.md)). `@shared_task(name="<app>.<task>")`, thin, ids and JSON kwargs only, enqueued with `core.tasks.enqueue_on_commit`. Idempotent; retry only transient errors. No `django.tasks`.

## Testing

[development.md#pytest](docs/development.md#pytest)

- `tests/http/` is the HTTP contract (`django.test.Client`, literal paths, no `ninja` import); never change its assertions to absorb a framework change.
- Every endpoint: 401, 403 if applicable, 404 for another user's object, 422 validation, the happy path, a query budget, and `assert_constant_queries` for lists. Every service tests its `full_clean()` failure.
- One factory per model; shared helpers in support modules, never in `test_*.py`.
- Warnings are errors. Branch coverage stays at 98% or more.

## Migrations

`--name <verb_noun>`. Never edit an applied migration. `RunPython` has `reverse_code` and uses `apps.get_model`. A required or unique column on a populated table takes three migrations; large indexes use `AddIndexConcurrently`. [deploy.md#migrate](docs/deploy.md#migrate)

## Security, email and files

- Read settings only through `config/settings/env.py` (`_env.NAME`), never `os.environ`; add new variables to the `.env.example` files ([settings.md](docs/settings.md#environment-variables)).
- No personal data or secrets in log and exception messages: Sentry gets them as written ([security.md#error-tracking](docs/security.md#error-tracking)).
- Email uses `MAILERS` and is sent in the request ([email.md](docs/email.md)).
- File fields generate their names, with an extension allow-list and a size limit; the `default` storage is public, and a user's own files go to `private` ([files.md](docs/files.md)).

## Dependencies and commits

Pin with `==` and commit `uv.lock` (`uv add --no-sync 'name==x.y.z'`, then rebuild: `docker compose -f docker/dev/compose.yaml up -d --build`). Apply Django and allauth security releases at once; fix a failing `audit` by bumping the pin ([ci.md#audit](docs/ci.md#audit)). Conventional Commits in English, imperative mood.
