# Development

What every local setup shares. Bringing the stack up: [development/](development/README.md).

## Dev stack

[With Docker](development/with-docker.md) or [without](development/without-docker.md); shared steps in [development/README.md](development/README.md).

## Personalize

Ask your agent to run the `personalize-django-template` skill: it asks for the names below, renames every placeholder, runs `uv lock` (the lock stores the project name) and lists the secrets, SMTP credentials and ports left to you.

| Placeholder | What it is |
| --- | --- |
| `project` | Python package (`pyproject.toml`), Bruno collection, cache key prefix |
| `Project` | Display name: API title/description, email From/subject/signature in the env examples (code defaults stay `Project`) |
| `project-name` | Docker name: `PROJECT_NAME`, Dev Container name |
| `example.com` | Domain |
| `project_db` | Database name |
| `admin@example.com` | Commented `DJANGO_ADMINS` example in `docker/prod/.env.example` |

By hand, follow the same order; [the skill](../.agents/skills/personalize-django-template/SKILL.md) lists every file and the closing sweep ([Cierre](../.agents/skills/personalize-django-template/SKILL.md#cierre)). Afterwards run `uv lock` and regenerate `docs/openapi.json`.

## Accounts

Headless signup:

1. `POST /_allauth/app/v1/auth/signup` `{"email", "password"}` → 401 with the `verify_email` flow pending; the token is `meta.session_token` in the body. Send it as `X-Session-Token`.
2. The code arrives in Mailpit. `POST /_allauth/app/v1/auth/email/verify` `{"key": "<code>"}` → 200 with a **new** token; the signup token stops working ([auth/threat-model.md#session-fixation](auth/threat-model.md#session-fixation)).
3. `POST .../email/verify/resend` sends a new code (twice per flow).

`python manage.py createsuperuser` makes a staff account for `/admin/` (and the staff-only `/api/v1/docs/`). `/` redirects to the admin only with `DEBUG=True`.

## Seed dev

`python manage.py seed_dev` (idempotent) creates `admin@example.com` (superuser) and `user@example.com`, password `dev-password-123`. Apps add demo data in `apps/<app>/seed.py` (`seed_dev()`); reference data belongs in a data migration. Outside DEBUG it needs `--allow-non-debug` and your own `--password`; never for production.

## Bruno

`bruno/` (Spanish request names) covers the account flow, the users API and the health probes (`Sistema`); every request asserts status and body. Environments: `seed` (the seed user; requests tagged `smoke` run headless locally and in CI, [ci.md#bruno-smoke](ci.md#bruno-smoke)) and `local` (manual, including signup).

```bash
python manage.py seed_dev
cd bruno && npx --yes @usebruno/cli@4.4.0 run --env seed --tags=smoke
```

- Runs on the host (needs Node.js; the dev image has none). A `toBrunoAuth` warning is Bruno's own and harmless.
- Environment files hold only fixed values. Captured values (token, user id, reset session) use `bru.setVar` (memory only), never `bru.setEnvVar`, which writes the file ([ADR 0007](decisions/0007-bruno-runtime-variables.md); `scripts/checks/bruno.py`). After reopening Bruno or switching environment, run "Iniciar sesión" again.
- Signup, verification and reset stay manual: "Verificar correo" and "Confirmar restablecimiento" prompt for the Mailpit code, so runners skip them. "Reenviar código" waits out allauth's 10-second resend limit.

## Checks

`scripts/check.sh` is the one entry point, locally and in CI (with `config.settings.test` unless the shell exports another module; the test part needs PostgreSQL):

- `lint`: ruff, [repository checks](#repository-checks), ty/mypy/pyright ([typing.md](typing.md)), `lint-imports` ([ARCHITECTURE.md#import-contracts](ARCHITECTURE.md#import-contracts)), django-upgrade, and the `docs/openapi.json` drift check (`openapi` runs only that).
- `test`: missing-migration check, migration lint, pytest in parallel with coverage.
- No argument: both. `reversible`: [ci.md#reversible-migrations](ci.md#reversible-migrations). `mutmut`: [below](#mutation-testing).
- Not everything CI runs ([ci.md#workflows](ci.md#workflows)). Without Docker: `uv run --env-file .env scripts/check.sh` ([without-docker.md#checks](development/without-docker.md#checks)).

## Repository checks

`python -m scripts.checks` (in `lint`) runs every module of `scripts/checks/` not starting with `_`: repository rules no linter knows. Each module's docstring and `RULE` state the rule; failures name file and line.

| Check | Fails when |
| --- | --- |
| `cache_clear` | `cache.clear()` outside `conftest.py` (`FLUSHDB` on Valkey) |
| `artifacts` | Work notes, logs, patches or editor state are tracked |
| `suppressions` | A suppression count rises above `suppressions-allowed.txt`, or an entry is stale ([typing.md#suppressions-that-stay](typing.md#suppressions-that-stay)) |
| `removed_support` | Removed support comes back ([ADR 0022](decisions/0022-the-template-ships-no-helper-its-endpoints-do-not-use.md)) |
| `public_apis` | Code or tests import a dependency's private API |
| `production_imports` | Production loads something only the dev group installs |
| `layers` | A public service/selector takes positional or transport arguments, or imports HTTP code |
| `on_delete` | A FK cascades without a `CASCADE_ALLOWED` entry |
| `field_annotations` | A model field lacks its generic annotation ([typing.md](typing.md#model-field-annotations)) |
| `test_imports` | A test module imports another, or `ninja` leaks outside `tests/ninja/` |
| `parametrize_cases` | A `parametrize` has a single case |
| `test_modules` | A `test_*.py` has no test, or a support module defines one |
| `type_checker_scopes` | ty/pyright scopes match nothing, differ, or miss a `core/api/` module |
| `bruno` | A Bruno script writes variables to disk, or a request asserts nothing |
| `commit_refs` | Markdown cites a commit hash |
| `docs_anchors` | A `docs/<file>.md#<anchor>` pointer outside Markdown names a missing heading |
| `doc_paths` | Markdown outside `docs/cookbook/` names a missing repository file |
| `asvs_counts` | [asvs.md](asvs.md) totals disagree with its rows |
| `env_reference` | A variable read or exemplified is missing from `docs/environment/` |
| `list_indexes` | A list operation lacks a `LIST_SELECTORS` entry or orders by an unindexed column |
| `route_names` | An API route is not kebab-case with a trailing slash |
| `workflow_refs` | A workflow checks out `base_ref`/`head_ref` |
| `action_pins` | An action or `docker://` image is not pinned by digest/SHA |
| `pins_agree` | A tool or image is pinned differently in two files |
| `workflow_permissions` | Workflow permissions are missing or too broad ([supply-chain.md#pins](supply-chain.md#pins)) |
| `nginx_sample` | The [nginx sample](NEXT-STEPS.md#nginx) loses a directive production needs |
| `dockerfile_cache_order` | `docker/prod/Dockerfile` layers lose their cache order |

Add a rule as a module with `RULE` and `problems()`, and break it once by hand to see it fail.

## Type checking

[typing.md](typing.md).

## Pre-commit

Hooks run on the host (ruff, django-upgrade, file hygiene, `uv lock`, gitleaks, ShellCheck, zizmor, markdownlint); type checkers and pytest stay in the container and CI.

```bash
uv tool install pre-commit==4.7.0
pre-commit install
```

`pre-commit run --all-files` runs every hook as CI does. markdownlint rules: `.markdownlint-cli2.yaml` ([ci.md#docs-lint](ci.md#docs-lint)).

## Pytest

- Tests marked `valkey` (the Valkey integration modules, `core/tests/test_celery_worker.py`, the Sentry traced-cache test) need the dev-stack Valkey and fail, never skip, without it; `pytest -m "not valkey"` runs the rest. They use DBs 14 (broker) and 15 (cache) and delete only their own keys.

### Parallel runs

- `scripts/check.sh test` uses [pytest-xdist](https://pytest-xdist.readthedocs.io/en/stable/distribution.html) `-n auto`: one test database per worker (`test_<name>_gwN`); coverage follows workers (`patch = ["subprocess"]`) and is combined.
- `pytest` alone runs in one process (single file, `--pdb`, order-dependence checks).
- Tests sharing state outside their database and `tmp_path` keep it apart per worker; Valkey writes go through the `valkey` fixture (`run_prefix`).

### Coverage

`fail_under = 98`, branch coverage. Never lower it; do not ratchet toward 100. Target security and data branches, not the percentage.

### N plus one

- [django-zeal](https://github.com/taobojlen/django-zeal) fails test requests with an N+1 (warns under local settings); middleware-only, threshold 3 (allauth and factory-boy repeat lookups twice). Fix in the selector; allowlist only third-party models (`account.EmailAddress` is).
- Known and left visible: `allauth.usersessions` loads the user once per live session at login and list read. `USER_SESSION_LIMIT` bounds it ([security.md#session-list](security.md#session-list)); tests logging in with ≥3 live sessions lower the limit (`apps/users/tests/http/test_session_limit.py`).

### SQL log

`DJANGO_LOG_SQL=True` prints queries under local settings (DEBUG only). Query budgets are measured with LocMem and `cached_db`; in production Valkey adds no queries.

### Async code

No async pytest plugin. Test async code from a sync test with `async_to_sync` ([Django: testing async](https://docs.djangoproject.com/en/6.1/topics/testing/tools/#testing-asynchronous-code)):

```python
user = async_to_sync(User.objects.aget)(email="ada@example.com")
```

Never call the ORM under `asyncio.run`: it uses another connection outside the test transaction and leaves rows under `--reuse-db`.

### Test layout

- `apps/<app>/tests/http/`, `core/tests/http/`: the HTTP contract via `django.test.Client` and literal paths; no `ninja` import. Fixtures: `client`, `user_client` (allauth login, `X-Session-Token`), `admin_client` (staff cookie), `throttled_api`, `trusted_proxies`. Never change an assertion here to absorb a framework change ([ADR 0008](decisions/0008-http-and-ninja-test-layout.md)).
- `tests/ninja/`: tests of Django Ninja behaviour (schemas, handlers, paginators, throttles, parsers, OpenAPI).
- `tests/services/`, `tests/selectors/`, other `tests/` modules: framework-neutral.
- `core/tests/test_openapi_conformance.py`: schemathesis client, `transactional_db` ([api.md#contract-conformance](api.md#contract-conformance)).
- Shared helpers live in support modules (`core/tests/routes.py`, `cache_helpers.py`, `valkey_fixtures.py`), never in `test_*.py`. Enforced by `scripts/checks/test_imports.py`, `test_modules.py`, `parametrize_cases.py` and the `api-framework-in-api-layer` contract.
- `conftest.py` marks `tests/http/` with `http` and `tests/ninja/` with `ninja` (`pytest -m http`).

## Mutation testing

[mutmut](https://mutmut.readthedocs.io/) via `scripts/check.sh mutmut [pattern]` mutates `core`, `apps`, `config` and lists survivors. Needs the test PostgreSQL and Valkey and their variables. A full run takes about 25 minutes on 8 cores. Never `mutmut apply` on uncommitted work. CI runs it only by hand ([ci.md#mutation-testing](ci.md#mutation-testing)).

- `[tool.mutmut]`: copies into `mutants/` (gitignored); `process_isolation = "forkserver"` (plain fork would inherit DB connections); `-p core.tests.mutmut_databases` gives each mutant worker its own database (`test_<name>_m<slot>`); one `-W ignore` for mutmut's own xdist plugin import.
- Blind spots: functions under any decorator but `@staticmethod`/`@classmethod` (`@override`, tasks, receivers, validators, `@transaction.atomic` services, Ninja views) are not mutated; check them with hand mutants. Import-time code never sees the mutant; recheck such a survivor from `mutants/`:

```bash
MUTANT_UNDER_TEST=<name> python -m pytest -x -p core.tests.mutmut_databases -p no:cacheprovider
```

- `--- Logging error ---` tracebacks during a run are harmless.

## Test fixtures

Root `conftest.py`:

- Drops `CELERY_BROKER_URL` from the environment (Celery reads it before settings).
- `clear_caches` empties in-memory caches before each test and refuses any other backend.
- Uploads go to in-memory storage.
- `on_commit_errors` fails a test whose robust `on_commit` callback raised unobserved (`core/tests/on_commit.py`).
- `assert_constant_queries(call, grow)`: the N+1 guard for lists.
- `valkey_outage`: cache on a closed port, `cached_db` sessions ([security.md#valkey-outages](security.md#valkey-outages)).
- `security_events`: `caplog` on `apps.users.security` ([security.md#security-events](security.md#security-events)).
- `no_email_rate_limits`, `clock` (`core/tests/clock.py`, moves `time.time()` for allauth, axes and LocMem).

`core/tests/accounts.py`: `verified_user`, `session_token`, `token_for`, `log_in`, `post_login`, `emailed_code`. Passwords come from `PASSWORD` in `core/tests/credentials.py` (so S105/S106 need no `noqa`).

### Production settings loader

`load_settings` (`core/tests/production_settings.py`) imports a fresh copy of `config.settings` with a scrubbed environment and restores modules and environment afterwards (`production.py` mutates dicts shared with `base.py`). A refusal raises `SettingsRefusedError` with the traceback in `stderr`. `run_python` / `load_settings_in_a_new_process` start a new interpreter: only for process-wide effects (`SENTRY_DSN`, `django.setup()`, management commands, patched imports, `os.environ` defaults).

## Graphify

Optional, local, code-only [Graphify](https://github.com/Graphify-Labs/graphify) graph ("what calls what"); never in CI or Graphify Cloud; output `graphify-out/` is gitignored. It complements [ARCHITECTURE.md](ARCHITECTURE.md).

```bash
uv tool install graphifyy==0.9.109
GRAPHIFY_BACKEND=none graphify extract . --code-only
GRAPHIFY_BACKEND=none graphify cluster-only .
```

No `--strict`, no `graphify hook install`. Agent skill: `.agents/skills/graphify/`.
