# Decisions

One line per decision that shapes the template. To change one, edit its line in the same pull request as the code and say why in the commit.

## Accounts and data

- **Accounts through allauth headless.** `HEADLESS_ONLY = True`; every account flow is under `/_allauth/`. Browsers keep the session in an `HttpOnly` cookie with CSRF, other clients in the `X-Session-Token` header ([clients.md](clients.md)). Customize through `apps/users/adapters.py`, never by rewriting allauth views. ([allauth headless](https://docs.allauth.org/en/latest/headless/index.html))
- **Servers through OAuth client credentials.** Another server gets a scoped, one-hour token from allauth's provider, not a user account or a hand-written API key. Only its token and revoke endpoints are mounted. ([clients.md](clients.md#another-server))
- **Custom user.** `User` extends `AbstractBaseUser` and `PermissionsMixin` with email as the login, and declares `is_staff`, `is_active` and `date_joined` with `AbstractUser`'s options. ([Django: custom user](https://docs.djangoproject.com/en/stable/topics/auth/customizing/#specifying-a-custom-user-model))
- **Public UUIDv7 ids.** Exposed models get a `public_id` (UUIDv7) shown as `id`; the integer `pk` never leaves the server. ([RFC 9562](https://www.rfc-editor.org/rfc/rfc9562))
- **Users are deactivated, not deleted.** `User.delete()` raises `ProtectedError`; deactivate, anonymize, or run `hard_delete_user` ([user-deletion.md](user-deletion.md)). Foreign keys default to `PROTECT`.
- **Typed environment.** Each settings module reads its variables through one pydantic-settings class in `config/settings/env.py`; errors name the variable, never the value. ([pydantic-settings](https://docs.pydantic.dev/latest/concepts/pydantic_settings/))
- **Secrets may come from files.** Only when `DJANGO_SECRETS_DIR` is set; a file is named like its variable, and a variable set in both places is refused.

## Code layout

- **Services and selectors.** Writes are services, reads are selectors: keyword-only, typed, framework-free. Only `apps/<app>/api/`, `core/api/` and `tests/ninja/` import Django Ninja; `lint-imports` enforces it. ([HackSoft Django Styleguide](https://github.com/HackSoftware/Django-Styleguide))
- **Test layout.** `tests/http/` tests the HTTP contract with literal paths through `django.test.Client`; `tests/ninja/` tests Ninja itself; the rest is framework-neutral.
- **No unused helpers.** The template ships only what its own endpoints, settings and checks use. The first endpoint that needs ETags, deprecation headers or cursor pagination brings its helper and tests.

## API contract

- **Plain Django Ninja.** The API uses Ninja as its guide documents it: one `NinjaAPI`, `Schema`, `FilterSchema`, `@paginate`, throttles, exception handlers. `core/api/` adds only what fails without it: the shared error body, a page cap, throttles that are safe with threads ([#1857](https://github.com/vitalik/django-ninja/pull/1857)), and request schemas that refuse values that cannot be stored or sent back. ([Ninja guide](https://django-ninja.dev/))
- **One API on `/api/v1/`.** `docs/openapi.json` is the committed contract; CI fails on drift, and oasdiff fails a pull request with a breaking change. Replace, deprecate, never break.
- **One error body.** Every API error is `{"code", "detail"}` (plus `errors` or `extra`); codes are stable and listed in [api.md#error-codes](api.md#error-codes). Validation keeps Ninja's 422 and its list of errors. `/_allauth/` keeps allauth's format.
- **Plain Pydantic types.** Requests are validated in Pydantic's lax mode, as Ninja does it: `"1"` is accepted for an `int`. The conformance test therefore does not check that the API refuses everything the schema excludes; it checks that nothing is a 5xx or an undeclared answer. ([Pydantic: conversion](https://docs.pydantic.dev/latest/concepts/conversion_table/))
- **A business rule answers 409,** 403 for a visible object the caller may not change, or 404 to hide one. `ApplicationError` takes no other status.
- **Schema and docs are Ninja's own views,** for the staff session of the admin (`docs_decorator=staff_member_required`). Production serves neither (`API_SCHEMA_URL = None`): their redirect to the login would reveal `DJANGO_ADMIN_URL`, and clients read `docs/openapi.json`. ([Ninja: API docs](https://django-ninja.dev/guide/api-docs/))

## Tooling

- **One type checker: mypy with the django-stubs and Pydantic plugins, strict on the whole repository.** The django-stubs plugin is what checks settings, ORM lookups and `pk` ([django-stubs](https://github.com/typeddjango/django-stubs)). ty and pyrefly run no Django plugin, so they reject documented Django (`choices=Status`, `related_name` accessors, `<fk>_id`, `annotate()`, the `HttpRequest` subclass django-stubs documents) ([ty: Django](https://docs.astral.sh/ty/features/third-party/django/)). Of 74 seeded mistakes the three together catch 66 and mypy alone 63. It misses a wrong attribute on the result of an unannotated allauth function, a `NotRequired` key read without a check and an `except` clause that never runs, and also the deprecated `@contextmanager` overload ([what it does not catch](typing.md#what-it-does-not-catch)). Strictness is global, not a list of modules, so a new module has it too.
- **Workflow security: zizmor plus three small checks.** `.github/zizmor.yml` requires a commit SHA on every action and zizmor flags a top-level `write-all`. zizmor misses a `packages: write` or `id-token: write` job in a pull-request workflow, the shared build cache in a signing workflow, and a checkout by branch name; `workflow_permissions`, `workflow_refs` and `action_pins` cover those. ([zizmor audits](https://docs.zizmor.sh/audits/))
- **Reversible migrations: django-migration-linter.** `RUNPYTHON_REVERSIBLE` with `--warnings-as-errors` refuses a `RunPython` without `reverse_code`. It does not run the reverse or check `RunSQL`: try `migrate <app> <previous>` by hand on a throwaway database before shipping a data migration. ([django-migration-linter](https://github.com/3YOURMIND/django-migration-linter))
- **Dependency audit runs on pull requests and pushes.** pip-audit on the locked versions; ignore an advisory only by its ID, with a reason. Turn on Dependabot alerts for new advisories between pushes. ([pip-audit](https://github.com/pypa/pip-audit))
- **CI stays small.** Pull requests and pushes run secret scanning, lint, tests, the API contract, the dependency audit and the Docker build.
- **Repository checks cover what no linter knows:** layers, `ON DELETE`, route names, `cache.clear()`, the nginx sample's security directives and workflow permissions ([development.md#repository-checks](development.md#repository-checks)).
- **The backup line is tested.** `core/tests/test_backups.py` fails when the documented `pg_dump` stops excluding the tables that hold session keys (a dump with a session key signs its reader in).
- **Demo accounts come from the API.** Sign-up goes through Bruno and Mailpit; staff accounts come from `createsuperuser`. The template ships no default superuser password.
- **Bruno is a manual collection.** Numbered in real usage order, English, no tests. The only script stores the session token with `bru.setVar`, which keeps it in memory and out of the environment files. ([Bruno: variables](https://docs.usebruno.com/variables/runtime-variables))
