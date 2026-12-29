# Development

## Start

1. Copy `.env.example` to `.env`.
2. Personalize the names before the first start, so the database gets its final name: ask your agent to run the `personalize-django-template` skill, or follow [its file list](../.agents/skills/personalize-django-template/SKILL.md) by hand.
3. Pick a setup: [with Docker](#with-docker) (recommended) or [without](#without-docker).
4. `python manage.py createsuperuser` for `/admin/` and the staff-only `/api/v1/docs/`.
5. Try the API with [Bruno](../bruno/README.md): sign up, read the code in Mailpit, verify.

## With Docker

```bash
docker compose -f docker/dev/compose.yaml up --build
```

Run commands inside the container: `docker compose -f docker/dev/compose.yaml exec django <command>`.

| Service | URL | Port variable |
| --- | --- | --- |
| API | <http://localhost:8000> | `DOCKER_DEV_DJANGO_PORT` |
| Mailpit | <http://localhost:8025> | `DOCKER_DEV_MAILPIT_UI_PORT` |
| PostgreSQL | `localhost:5432` | `DOCKER_DEV_POSTGRES_DB_PORT` |
| Valkey | `localhost:6379` | `DOCKER_DEV_VALKEY_PORT` |

- `docker/dev/.env` is optional: copy `docker/dev/.env.example` to change one of its values.
- "port is already allocated": change the port there.
- On Linux, if `id -u` or `id -g` is not 1000, set `HOST_UID` and `HOST_GID` there to `id -u` and `id -g` and rebuild, so files the container writes are yours.
- PostgreSQL creates `POSTGRES_DB` only in an empty volume. After changing it in `.env`: `docker compose -f docker/dev/compose.yaml up -d --wait postgres_db`, then `docker compose -f docker/dev/compose.yaml exec postgres_db createdb -U django <name>`, then `up`.
- A changed `uv.lock` or Dockerfile needs a new image: `docker compose -f docker/dev/compose.yaml up -d --build`.
- The worker does not reload: `docker compose -f docker/dev/compose.yaml restart celery_worker`. Periodic tasks: `--profile beat up -d celery_beat` (one beat only).
- Dev Container: open the folder in VS Code; it copies `.env.example` if `.env` is missing and migrates on start. Start the server with `python manage.py runserver 0.0.0.0:8000`.
- Root shell: `exec -u root django bash`; permanent packages go in `docker/dev/Dockerfile`.
- A second stack from another worktree needs its own `PROJECT_NAME` and ports in its `docker/dev/.env`.

## Without Docker

Needs Python 3.14, [uv](https://docs.astral.sh/uv/), `build-essential` and `libpq-dev` (for `psycopg[c]`), PostgreSQL 19, Valkey on `localhost:6379` and [Mailpit](https://mailpit.axllent.org/) on `localhost:1025`.

```bash
sudo -u postgres psql -c "CREATE ROLE django LOGIN CREATEDB PASSWORD 'password123'" -c 'CREATE DATABASE project_db OWNER django'
uv sync --locked
uv run python manage.py migrate
uv run python manage.py runserver 127.0.0.1:8000
DJANGO_SETTINGS_MODULE=config.settings.local uv run celery --app config worker --loglevel INFO --concurrency 1
```

`CREATEDB` is for the test database. Run the checks with `uv run --env-file .env scripts/check.sh`.

## Checks

`scripts/check.sh` is the one entry point, locally and in CI ([ci.md](ci.md)):

- `lint`: ruff, deptry, mypy ([typing.md](typing.md)), `lint-imports`, `docs/openapi.json` drift.
- `test`: missing migrations, migration lint, pytest in parallel with coverage, [conventions](#conventions) included.
- `cookbook`: both, on a copy with every recipe pasted in ([ci.md#cookbook](ci.md#cookbook)). Needs `uv sync --group cookbook`.
- `openapi`: only the schema drift check. Regenerate the schema:

```bash
python manage.py export_openapi_schema --settings config.settings.test --api config.api.api --indent 2 > docs/openapi.json
```

## Conventions

ruff, mypy, import-linter and [deptry](https://deptry.com/) check what they can (`pyproject.toml`). The rest are tests in `core/tests/test_conventions.py`:

- a foreign key cascades only if it is in `CASCADE_ALLOWED`;
- services and selectors take keyword-only arguments and know nothing of HTTP;
- API paths are kebab-case with a trailing slash;
- no new inline `noqa`, type-checker ignore, skip or xfail ([typing.md#suppressions](typing.md#suppressions)); review looks for the ones in `pyproject.toml` and `scripts/check.sh`;
- only `conftest.py` clears a cache;
- only the settings read the environment.

`core/tests/test_env_examples.py` fails when a variable that production reads is missing from `docker/prod/.env.example`, or one that only development reads from its two examples.

A dependency used only by its name in the settings goes in deptry's `DEP002` list.

## Pre-commit

Run this where you run `git commit`, because a hook installed on the host does not work in the Dev Container, nor the other way round. It needs [uv](https://docs.astral.sh/uv/), also with the Docker setup. In the Dev Container, which has it, write `~/.local/bin/pre-commit`:

```bash
uv tool install pre-commit==4.7.0
pre-commit install
pre-commit run --all-files
```

## Pytest

Tests marked `valkey` need the dev Valkey and fail without it; `pytest -m "not valkey"` runs the rest. `scripts/check.sh test` runs in parallel ([pytest-xdist](https://pytest-xdist.readthedocs.io/)); plain `pytest` runs in one process.

### Concurrent requests

`@pytest.mark.django_db(transaction=True)`, a thread per request, a `threading.Barrier` to start them together, and `connection.close()` in each: see `apps/users/tests/http/test_signup_race.py`.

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

Fixtures, from the root `conftest.py`:

- `client`, `user`, `user_client` (signed in as `user` with a session token), `admin_client` (staff cookie).
- `assert_constant_queries(call, grow)`: the N+1 guard for lists.
- `security_events`, `clock`, `valkey_outage`, `no_email_rate_limits`.
- `on_commit_errors` fails a test whose `on_commit` callback raised unobserved.

Functions to import from `core/tests/accounts.py`: `verified_user(email)`, `session_token(email)`, `log_in(user)`, `emailed_code()`, and `client_token(*scopes)` for [another server](clients.md#another-server). Passwords are in `core/tests/credentials.py`.

### Production settings loader

`load_settings` (`core/tests/production_settings.py`) imports a fresh copy of the production settings with a scrubbed environment; a refusal raises `SettingsRefusedError`.
