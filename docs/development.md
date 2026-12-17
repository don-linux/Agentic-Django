# Development

## Start

1. Copy `.env.example` to `.env`.
2. Pick a setup: [with Docker](#with-docker) (recommended) or [without](#without-docker).
3. Personalize the names: ask your agent to run the `personalize-django-template` skill, or follow [its file list](../.agents/skills/personalize-django-template/SKILL.md) by hand.
4. `python manage.py createsuperuser` for `/admin/` and the staff-only `/api/v1/docs/`.
5. Try the API with [Bruno](../bruno/README.md): sign up, read the code in Mailpit, verify.

## With Docker

```bash
cp docker/dev/.env.example docker/dev/.env
docker compose -f docker/dev/compose.yaml up --build
```

Run commands inside the container: `docker compose -f docker/dev/compose.yaml exec django <command>`.

| Service | URL | Port variable |
| --- | --- | --- |
| API | <http://localhost:8000> | `DOCKER_DEV_DJANGO_PORT` |
| Mailpit | <http://localhost:8025> | `DOCKER_DEV_MAILPIT_UI_PORT` |
| PostgreSQL | `localhost:5432` | `DOCKER_DEV_POSTGRES_DB_PORT` |
| Valkey | `localhost:6379` | `DOCKER_DEV_VALKEY_PORT` |

- "port is already allocated": change the port in `docker/dev/.env`.
- On Linux, set `HOST_UID` and `HOST_GID` to `id -u` and `id -g` and rebuild, so files the container writes are yours.
- The worker does not reload: `docker compose -f docker/dev/compose.yaml restart celery_worker`. Periodic tasks: `--profile beat up -d celery_beat` (one beat only).
- Dev Container: open the folder in VS Code; it copies the env examples if missing and migrates on start. Start the server with `python manage.py runserver 0.0.0.0:8000`.
- Root shell: `exec -u root django bash`; permanent packages go in `docker/dev/Dockerfile`.
- A second stack from another worktree needs its own `PROJECT_NAME` and ports in its `docker/dev/.env`.

## Without Docker

Needs Python 3.14, [uv](https://docs.astral.sh/uv/), `build-essential` and `libpq-dev` (for `psycopg[c]`), PostgreSQL 19, Valkey on `localhost:6379` and [Mailpit](https://mailpit.axllent.org/) on `localhost:1025`.

```bash
uv sync --locked
uv run python manage.py migrate
uv run python manage.py runserver 127.0.0.1:8000
DJANGO_SETTINGS_MODULE=config.settings.local uv run celery --app config worker --loglevel INFO --concurrency 1
```

The test database role needs `CREATEDB`. Run the checks with `uv run --env-file .env scripts/check.sh`.

## Checks

`scripts/check.sh` is the one entry point, locally and in CI ([ci.md](ci.md)):

- `lint`: ruff, [repository checks](#repository-checks), ty, pyrefly and mypy ([typing.md](typing.md)), `lint-imports`, django-upgrade, `docs/openapi.json` drift.
- `test`: missing migrations, migration lint, pytest in parallel with coverage.
- `openapi`: only the schema drift check. Regenerate the schema:

```bash
python manage.py export_openapi_schema --settings config.settings.test --api config.api.api --indent 2 > docs/openapi.json
```

## Repository checks

`python -m scripts.checks` runs every module in `scripts/checks/`: rules no linter knows. Each states its rule in `RULE`.

| Check | Fails when |
| --- | --- |
| `cache_clear` | `cache.clear()` outside `conftest.py` |
| `suppressions` | a `noqa`, a type-checker ignore, a skip, xfail or `--deselect`, or a per-file-ignores rule or exclusion goes above `suppressions-allowed.txt`, or an entry there is stale ([typing.md#suppressions](typing.md#suppressions)) |
| `public_apis` | code imports a dependency's private API |
| `production_imports` | production loads a dev-only package |
| `layers` | a service or selector takes positional or HTTP arguments |
| `on_delete` | a foreign key cascades without a `CASCADE_ALLOWED` entry |
| `field_annotations` | a model field lacks its generic annotation |
| `env_reference` | a variable the code reads is in no `.env.example` |
| `list_indexes` | a list selector orders by an unindexed column |
| `route_names` | an API route is not kebab-case with a trailing slash |
| `type_checker_scopes` | a ty or pyrefly glob matches no file, a `core/api` module is not strict, the two scopes differ, or a `# pyrefly:` comment is out of scope or names no rule |
| `test_modules` | a test module holds no test, or a support module holds one pytest never runs |
| `action_pins` | an action is not pinned to a commit SHA, or a `docker://` image to a digest |
| `workflow_permissions` | a pull-request workflow can write or sign, or a signing workflow uses the shared build cache |
| `workflow_refs` | a workflow checks out a pull request's branch by name |
| `nginx_sample` | the nginx sample in [NEXT-STEPS.md](NEXT-STEPS.md) loses a production directive or pins TLS groups |
| `removed_support` | support the template removed on purpose comes back ([DECISIONS.md#code-layout](DECISIONS.md#code-layout)) |

To add one: a module with `RULE` and `problems()`; break it once by hand to see it fail.

## Pre-commit

```bash
uv tool install pre-commit==4.7.0
pre-commit install
pre-commit run --all-files
```

## Pytest

Tests marked `valkey` need the dev Valkey and fail without it; `pytest -m "not valkey"` runs the rest. `scripts/check.sh test` runs in parallel ([pytest-xdist](https://pytest-xdist.readthedocs.io/)); plain `pytest` runs in one process.

### Coverage

Branch coverage, `fail_under = 98`. Never lower it; cover security and data branches, not the percentage.

### N plus one

[django-zeal](https://github.com/taobojlen/django-zeal) fails a test request with an N+1. Fix it in the selector.

### SQL log

`DJANGO_LOG_SQL=True` prints every query under local settings.

### Async code

Test async code from a sync test with `async_to_sync` ([Django: testing async](https://docs.djangoproject.com/en/stable/topics/testing/tools/#testing-asynchronous-code)); never run the ORM under `asyncio.run`.

### Test layout

- `tests/http/`: the HTTP contract through `django.test.Client` and literal paths; no `ninja` import. Never change an assertion here to absorb a framework change.
- `tests/ninja/`: Django Ninja's own behaviour.
- `tests/services/`, `tests/selectors/` and the rest: framework-neutral.
- Shared helpers live in support modules (`core/tests/*.py`), never in `test_*.py`.

## Test fixtures

From the root `conftest.py` and `core/tests/accounts.py`:

- `client`, `user_client` (session token), `admin_client` (staff cookie).
- `verified_user`, `session_token`, `log_in`, `emailed_code`; passwords from `core/tests/credentials.py`.
- `assert_constant_queries(call, grow)`: the N+1 guard for lists.
- `security_events`, `clock`, `valkey_outage`, `no_email_rate_limits`.
- `on_commit_errors` fails a test whose `on_commit` callback raised unobserved.

### Production settings loader

`load_settings` (`core/tests/production_settings.py`) imports a fresh copy of the production settings with a scrubbed environment; a refusal raises `SettingsRefusedError`.
