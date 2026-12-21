# Decisions

One line per decision that shapes the template. To change one, edit its line in the same pull request as the code and say why in the commit.

## Accounts and data

- **Accounts through allauth headless.** `HEADLESS_ONLY = True`; every account flow is under `/_allauth/` with the session in the `X-Session-Token` header. Customize through `apps/users/adapters.py`, never by rewriting allauth views. ([allauth headless](https://docs.allauth.org/en/latest/headless/index.html))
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

- **One API on `/api/v1/`.** `docs/openapi.json` is the committed contract; CI fails on drift, and oasdiff fails a pull request with a breaking change. Replace, deprecate, never break.
- **One error body.** Every API error is `{"code", "detail"}` (plus `fields` or `extra`); codes are stable and listed in [api.md#error-codes](api.md#error-codes). `/_allauth/` keeps allauth's format.
- **Error texts come from their source.** Pydantic keeps its error type and message; Ninja and Django keep their own titles.
- **The API accepts exactly its contract.** Unknown keys are `unknown_field`; `page` is 1 to 1000; `page_size` is cut to 100.
- **Strict request fields.** JSON bodies take their own JSON type only (`StrictBool`, `StrictFloat`); query parameters stay lax; datetimes are exact RFC 3339.
- **A business rule never answers 400.** `ApplicationError` defaults to 409 and refuses 400; 403 for a visible object the caller may not change, 404 to hide one.
- **OPTIONS, `Allow` and 406 follow Django and RFC 9110.** 404, then 405, then 406, then authentication. ([RFC 9110](https://www.rfc-editor.org/rfc/rfc9110))
- **Schema and docs are Ninja's own views,** staff only. Production serves the schema but no Swagger UI (`API_DOCS_URL = None`).

## Tooling

- **Three type checkers, each for what only it checks.** ty checks the whole repository and understands Pydantic, `@override` and deprecations, but reads Django only as plain stubs and treats `Unknown` as `Any` ([ty: Django](https://docs.astral.sh/ty/features/third-party/django/), [ty 1.0](https://astral.sh/blog/ty-1.0)). mypy with the django-stubs plugin is the only one that checks settings, ORM lookups and `pk` ([django-stubs](https://github.com/typeddjango/django-stubs)). pyrefly checks the whole repository and, on the API scope only (`apps/*/api`, `core/api`, `core/sentry.py`), refuses `Unknown` and implicit `Any` ([pyrefly](https://pyrefly.org/en/docs/error-kinds/)). pyright used to be that third checker. Dropping it without a replacement was tried and reverted: hand mutants showed ty and mypy miss an `Unknown` from an untyped call or decorator, an untyped lambda, a `NotRequired` key read without a check and an `except` clause that never runs. Matching that in mypy takes `disallow_any_expr`, which flags 56 places in clean API code and needs suppressions ([evidence table](typing.md#what-each-one-catches)). pyrefly covers those rows and ships no Node.js runtime. `scripts/checks/type_checker_scopes.py` keeps the three scopes consistent.
- **Workflow security: zizmor plus three small checks.** `.github/zizmor.yml` requires a commit SHA on every action and zizmor flags a top-level `write-all`. Hand mutants showed it misses a `packages: write` or `id-token: write` job in a pull-request workflow, the shared build cache in a signing workflow, and a checkout by branch name, so `workflow_permissions`, `workflow_refs` and `action_pins` stay. ([zizmor audits](https://docs.zizmor.sh/audits/))
- **Reversible migrations: django-migration-linter.** `RUNPYTHON_REVERSIBLE` with `--warnings-as-errors` refuses a `RunPython` without `reverse_code`. It does not run the reverse or check `RunSQL`: try `migrate <app> <previous>` by hand on a throwaway database before shipping a data migration. ([django-migration-linter](https://github.com/3YOURMIND/django-migration-linter))
- **Dependency audit runs on pull requests and pushes.** pip-audit on the locked versions; ignore an advisory only by its ID, with a reason. Turn on Dependabot alerts for new advisories between pushes. ([pip-audit](https://github.com/pypa/pip-audit))
- **CI stays small.** No scheduled jobs, no mutation testing, no ZAP scan in the template. The OWASP, ASVS and ZAP evidence of the original audit, and the full text of every decision record (`docs/decisions/`), are on the [`evidence` branch](https://github.com/don-linux/Agentic-Django/tree/evidence/docs).
- **Repository checks stay for what no linter knows:** layers, `ON DELETE`, route names, `cache.clear()`, the nginx sample's security directives, the type-checker scopes, workflow permissions and the removed-support list ([development.md#repository-checks](development.md#repository-checks)). Checks that only policed this repository's own documents or process are gone. django-stubs 6.1.3 types model fields from the constructor ([#3763](https://github.com/typeddjango/django-stubs/pull/3763)), so the field-annotation check is gone.
- **The backup line is tested.** `core/tests/test_backups.py` fails when the documented `pg_dump` stops excluding the tables that hold session keys (a dump with a session key signs its reader in).
- **No `seed_dev`.** Demo accounts come from the API (Bruno) through Mailpit, staff from `createsuperuser`. A seed command shipped a known superuser password.
- **Bruno is a manual collection.** Numbered in real usage order, English, no tests. The only script stores the session token with `bru.setVar`, which keeps it in memory and out of the environment files. ([Bruno: variables](https://docs.usebruno.com/variables/runtime-variables))
