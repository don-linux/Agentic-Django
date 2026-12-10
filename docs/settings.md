# Settings

How the settings modules are chosen and composed. Area policy lives in its own doc.

## Env files

Every settings module reads the process environment through its class in `config/settings/env.py` ([Environment variables](#environment-variables)). Who fills that environment depends on the module:

| Module | Env file it reads |
| --- | --- |
| `config.settings.local` | The root `.env`, loaded into the process environment by `config/settings/_env_file.py` (python-dotenv) before `base.py` runs. Values are taken as written: `${OTHER}` is not expanded. `DJANGO_ENV_FILE` points at another file; an empty value turns the read off. The `ENV_FILE` setting shows which file was loaded. |
| `config.settings.test` | The process environment, for the database and Valkey connection only. Dev Compose injects the root `.env` into the containers, so `test.py` pins every other value the tests depend on (time zone, frontend URL, CORS, email identity, registration, admin lockout). |
| `config.settings.production` | None. Compose passes `docker/prod/.env` to the containers through `env_file`, and the image contains no `.env`. Compose also sets `DJANGO_SETTINGS_MODULE` under `environment:`, which wins over that file, and the start scripts refuse any other module. |

The process environment always wins over a file. Never put `DJANGO_SETTINGS_MODULE` in a `.env` file.

## Environment variables

`config/settings/env.py` declares every variable with type and default: `BaseEnv` (`base.py`), `LocalEnv`, `TestEnv`, `ProductionEnv`. A class lists only what its module reads; a variable with different rules per module is in both (`DJANGO_DEBUG` defaults `True` only in `LocalEnv`; `VALKEY_URL` is required in `ProductionEnv`). Each module reads its class once: `_env = read_env(ProductionEnv)`.

- Missing or mistyped variables stop the import with one `ImproperlyConfigured` naming all of them, never printing values.
- Field name = variable name, case-sensitive.
- Booleans: `true/false/1/0/yes/no/on/off/t/f/y/n`, any case; anything else (empty included) is refused.
- Lists are comma-separated, stripped, empties dropped; never JSON.
- No `$NAME` expansion.
- Empty is a value (so guards can refuse an empty password), except `None`-when-unset fields, where empty means unset: S3 region, endpoint, custom domain, `DJANGO_MAILER_PORT`, `DATABASE_URL`.
- No class reads a `.env` file ([Env files](#env-files)).
- `DJANGO_SECRETS_DIR` (e.g. `/run/secrets`): a file named like a variable holds its value (whitespace stripped); set in both places is refused; a non-directory stops the import ([security.md#secret-files](security.md#secret-files)).

To add a variable:

1. Add a field to the class of the module that reads it, with its type and default. A field with no default is required.
2. Read it as `_env.NAME`.
3. List it in its `.env.example` and in `docs/environment/`; `scripts/checks/env_reference.py` checks both.
4. Pin it in `test.py` if a project value could change what a test sees ([Test](#test)).

Never read `os.environ` in a settings module (`env_reference` fails); the only exceptions are `DJANGO_ENV_FILE` in `_env_file.py` and `DJANGO_SECRETS_DIR` in `env.py`.

## Settings module default

| Entry point | Module when `DJANGO_SETTINGS_MODULE` is unset |
| --- | --- |
| `manage.py` | `config.settings.local` |
| pytest | `config.settings.test` (`--ds` in `pyproject.toml`) |
| `scripts/check.sh` | `config.settings.test`, unless the shell already exports another module, which it keeps |
| `config/wsgi.py`, `config/celery.py` | `config.settings.production` |

- `config/wsgi.py` and `config/celery.py` must agree: the worker imports `config/celery.py` first, and Celery's Django integration needs `DJANGO_SETTINGS_MODULE` set before the app is built. `config/__init__.py` imports it, so a different default there would silently win over `wsgi.py`.
- Dev Compose sets `config.settings.local` only on the worker; the web service runs `manage.py`.

## Local

`config/settings/local.py`:

- Refuses remote `DATABASE_URL`, `POSTGRES_HOST`, `VALKEY_URL`, `CELERY_BROKER_URL` (loopback or Compose service names only) so dev settings never hit production; `DJANGO_ALLOW_REMOTE_LOCAL=true` allows a hosted dev database.
- `DEBUG` on by default, insecure default `SECRET_KEY` accepted, mail to Mailpit.
- `whitenoise.runserver_nostatic` first in `INSTALLED_APPS` so `runserver` serves static like production.
- django-extensions; N+1 queries logged instead of failing ([development.md#n-plus-one](development.md#n-plus-one)); optional SQL log ([development.md#sql-log](development.md#sql-log)).

## Test

`config/settings/test.py`:

- `LocMemCache` (prefix `test`), emptied before each test by `conftest.py`; only `valkey`-marked tests use the real Valkey, on their own databases and prefix ([development.md#pytest](development.md#pytest)).
- Tasks run eager with a `memory://` broker (production refuses eager). The on-commit publisher logs task errors and `conftest.py` fails a test that does not check them ([development.md#test-fixtures](development.md#test-fixtures)).
- `axes.W001` silenced (per-process `LocMemCache` is fine for one test process).
- MD5 hashing, locmem mail. `WHITENOISE_AUTOREFRESH` on: tests skip `collectstatic`, and WhiteNoise's missing-`staticfiles/` warning would be an error.
- Throttles stay on; a test that needs other rates patches them ([api.md#throttling](api.md#throttling)).
- Project values are pinned to template defaults: `TIME_ZONE`, `FRONTEND_URL`, `CORS_ALLOWED_ORIGINS`, email identity (and the derived `PASSWORD_CONTEXT_WORDS`), `SIGNUP_OPEN`, `AXES_FAILURE_LIMIT`; `core/tests/test_settings_env.py` enforces it. Pin new `.env.example` variables too unless they cannot change an assertion.

## Production overrides

`config/settings/production.py`:

- Requires `VALKEY_URL` and `VALKEY_PASSWORD` (`base.py`'s localhost default and empty password must never be used).
- Never sets eager tasks; guards check the final value whatever its origin.
- Calls `config/settings/guards.py` last ([security.md#production-secrets](security.md#production-secrets)).

## Logging

`DJANGO_LOG_FORMAT` picks `json` (one object per line) or `text`. Celery must not take over logging (`CELERY_WORKER_HIJACK_ROOT_LOGGER = False`), and both the `celery` and the `celery.task` loggers need the handler, or task log lines are lost. The JSON formatter drops Celery's `data` attribute, which would attach task arguments to Celery's own log lines; the line already carries `task_id` and `task_name`.

Request ids and `APP_RELEASE` in log lines: [ARCHITECTURE.md#deployment](ARCHITECTURE.md#deployment). Printing SQL: [development.md#sql-log](development.md#sql-log). What error reports hide: [security.md#exception-reports](security.md#exception-reports). Account security events: [security.md#security-events](security.md#security-events).

## Templates

`TEMPLATES` finds only the allauth email overrides in `templates/` and keeps the context processors the admin needs; Swagger UI builds its own page. The file contract for those emails is in [email.md#templates](email.md#templates).
