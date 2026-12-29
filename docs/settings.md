# Settings

## Env files

| Module | Reads |
| --- | --- |
| `config.settings.local` | the root `.env` (python-dotenv, no `${VAR}` expansion); `DJANGO_ENV_FILE` points at another file, empty turns it off |
| `config.settings.test` | the process environment; `test.py` pins what the tests assert ([Test](#test)) |
| `config.settings.production` | the process environment; Compose passes `docker/prod/.env` |

The process environment wins over a file. Never put `DJANGO_SETTINGS_MODULE` in a `.env` file. Single-quote a value that contains `$` (`DJANGO_MAILER_PASSWORD='pa$word'`): Compose expands it in any other value ([env_file format](https://docs.docker.com/reference/compose-file/services/#env_file-format)).

## Environment variables

`config/settings/env.py` declares each variable with its type and default ([pydantic-settings](https://docs.pydantic.dev/latest/concepts/pydantic_settings/)): `BaseEnv`, `LocalEnv`, `ProductionEnv`. An empty variable counts as unset. Missing or invalid values stop startup with one error naming them. Lists are comma-separated; booleans accept `true/false/1/0/yes/no/on/off`.

To add a variable:

1. Add a field to the class of the module that reads it (no default = required).
2. Read it as `_env.NAME`; never `os.environ` in a settings module.
3. Add it, with a comment, to the `.env.example` of the environment that reads it; `core/tests/test_env_examples.py` checks it.
4. Pin it in `test.py` if it could change what a test sees.

Secrets from files: set `DJANGO_SECRETS_DIR` ([security.md#secret-files](security.md#secret-files)).

## Settings module default

| Entry point | Default module |
| --- | --- |
| `manage.py` | `config.settings.local` |
| pytest | `config.settings.test` |
| `scripts/check.sh` | `config.settings.test` unless the shell exports another |
| `config/wsgi.py`, `config/celery.py` | `config.settings.production` (both must agree) |

## Local

- Refuses remote database, Valkey and broker hosts so dev never hits production; `DJANGO_ALLOW_REMOTE_LOCAL=true` allows a hosted dev database.
- Answers to `localhost` and the Android emulator's `10.0.2.2`: add any other name, such as `host.docker.internal`, to `ALLOWED_HOSTS` in `config/settings/local.py`.
- `DEBUG` on, mail to Mailpit, N+1 queries logged ([development.md#n-plus-one](development.md#n-plus-one)), optional SQL log ([development.md#sql-log](development.md#sql-log)).

## Test

- `LocMemCache`, emptied before each test; only `valkey`-marked tests use the real Valkey.
- A `memory://` broker: a published task never runs ([tasks.md#testing](tasks.md#testing)).
- MD5 hashing, locmem mail, throttles on.
- Project values (time zone, frontend URL, CORS, email identity, signup, lockout) pinned to template defaults; `core/tests/test_settings_env.py` enforces it.

## Production

Refuses example and weak secrets when it loads, and unsafe hosts and connections in `check --deploy` ([security.md#production-secrets](security.md#production-secrets)).

## Logging

`DJANGO_LOG_FORMAT`: `json` (one object per line) or `text`. The worker writes the same lines; `CELERY_WORKER_LOG_LEVEL` sets its level. Error emails go to `DJANGO_ADMINS` when `SENTRY_DSN` is empty.
