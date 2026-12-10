# Development

Local work on a project built from this template. How to bring the stack up is in [development/](development/README.md); this page holds what both setups share.

## Dev stack

Run the stack in Docker ([development/with-docker.md](development/with-docker.md)) or directly on your machine ([development/without-docker.md](development/without-docker.md)). The steps both setups share are in [development/README.md](development/README.md).

## Personalize

The template uses generic placeholders. Ask your AI agent to run the `personalize-django-template` skill: it asks for the project name, Python slug, Docker name, domain, database, admin, time zone and package author, then renames every placeholder.

| Placeholder | What it is |
| --- | --- |
| `project` | Python package name in `pyproject.toml`, the Bruno collection and the prefix of the cache keys |
| `Project` | Display name: the API title and description, and the email From, subject and signature in the env examples (the code defaults stay `Project`) |
| `project-name` | Docker name: `PROJECT_NAME` and the Dev Container name |
| `example.com` | Domain |
| `project_db` | Database name |
| `admin@example.com` | The commented `DJANGO_ADMINS` example in `docker/prod/.env.example`: who gets the error emails |

It also runs `uv lock`, because the lock file stores the project name. Secrets, SMTP credentials and ports stay with you: the skill lists them when it finishes.

Without an agent, follow the same order by hand ([the skill](../.agents/skills/personalize-django-template/SKILL.md) lists every file):

1. `project`: the Python slug in `pyproject.toml` (`name`), `bruno/opencollection.yml` (`info.name`), the `DJANGO_CACHE_KEY_PREFIX` default in `config/settings/base.py` and its row in `docs/environment/production.md`, and the example key `project:1:health:ping` in `docs/ARCHITECTURE.md`.
2. `Project`: `NINJA_TITLE` and `NINJA_DESCRIPTION` in `config/settings/base.py`, and the email variables of `.env.example` and `docker/prod/.env.example`. Leave the code defaults in `config/settings/env.py` and `config/settings/test.py` as they are.
3. `project-name`, `project_db` and `example.com`: `PROJECT_NAME` in `docker/dev/.env.example` and `docker/prod/.env.example`, `.devcontainer/devcontainer.json`, the `/srv/project-name` paths, `POSTGRES_DB`, and the hosts and origins in `docker/prod/.env.example` and `docs/NEXT-STEPS.md`.
4. Run `uv lock`, then regenerate `docs/openapi.json` ([without-docker.md](development/without-docker.md#checks) has the command).
5. Run the placeholder sweep and the checks from the skill's closing section ([Cierre](../.agents/skills/personalize-django-template/SKILL.md#cierre)).

## Accounts

Users sign up and verify over the headless API:

1. `POST /_allauth/app/v1/auth/signup` with `{"email": "...", "password": "..."}`. The response is a 401 with the `verify_email` flow pending. The session token is in the JSON body, as `meta.session_token` (there is no `X-Session-Token` response header): send it as the `X-Session-Token` header on the next calls.
2. The verification code arrives in Mailpit, in the message body. Send it with `POST /_allauth/app/v1/auth/email/verify` and `{"key": "<code>"}`. The 200 logs the user in with a new token in `meta.session_token`: use it from then on, because the signup token no longer works ([auth/threat-model.md#session-fixation](auth/threat-model.md#session-fixation)).
3. `POST /_allauth/app/v1/auth/email/verify/resend` (same header) sends a new code, up to two times per flow; logging in again starts a new flow.

`python manage.py createsuperuser` creates a staff account. Staff sign in at `/admin/` (`/` redirects there only when `DEBUG=True`), and `/api/v1/docs/` requires that session.

## Seed dev

`python manage.py seed_dev` creates demo users with a known password, and running it again changes nothing. Each app can add its own demo data in `apps/<app>/seed.py` (a `seed_dev()` function). Reference data that every environment needs belongs in a data migration instead. The command refuses to run with `DEBUG=False` unless you pass `--allow-non-debug` and a `--password` of your own (the default one is published below); it is never for production.

It creates `admin@example.com` (a superuser) and `user@example.com`, both with the password `dev-password-123`.

## Bruno

The `bruno/` collection (request names in Spanish) covers the account flow and the users API: sign up, resend the code, verify, log in, the profile, list, the session list, detail and PATCH by public id (each PATCH is read back to prove it was stored), the unauthenticated and not-found answers, a wrong login, password reset and its confirmation, and logout (the old token then answers 401 under `/api/v1/` and 410 under `/_allauth/`). Its `Sistema` folder checks the health probes. Every request asserts its status and body, and the requests that read a user compare it with the id and email that login returned.

It has two environments:

- `seed`: the `seed_dev` user (`user@example.com`, `dev-password-123`). The requests tagged `smoke` run headless with it, locally and in CI.
- `local`: for trying things by hand, including signing up a new account.

The CLI runs on the host and needs Node.js with `npx` (the dev image has no Node):

```bash
python manage.py seed_dev
cd bruno && npx --yes @usebruno/cli@4.4.0 run --env seed --tags=smoke
```

Logout must find a session token (it fails otherwise, since allauth answers 401 even without one), and the next request proves the old token no longer works. The CLI may print a `toBrunoAuth` warning; it comes from Bruno itself and is harmless.

The environment files hold only fixed values: the URLs, and the email and password to log in with. What a script captures (the session token, the user id, the reset session) goes into runtime variables (`bru.setVar`): Bruno keeps them in memory until it closes, or until the CLI run ends, and never writes them to disk, so a run leaves `bruno/` unchanged. They belong to the collection, not to an environment: after reopening Bruno or switching between `seed` and `local`, run "Iniciar sesión" again. Never call `bru.setEnvVar` in a script: since Bruno 4 it saves the value into the environment file, where a commit would publish it, and `scripts/checks/bruno.py` fails. CI runs the same smoke requests in the `bruno` job ([ci.md#bruno-smoke](ci.md#bruno-smoke)).

Signup, verification and password reset stay manual, because their codes arrive in Mailpit. "Verificar correo" and "Confirmar restablecimiento" ask for the code when you send them (a prompt variable, never saved), so the CLI and the Collection Runner skip them. "Reenviar código" goes between signup and verification: allauth sends one code per address every 10 seconds and answers 429 before that, so the request waits out what is left, and it answers 409 once the address is verified. With code-based password reset, requesting a reset answers 401 with a pending `password_reset_by_code` flow and keeps its session token; then send "Confirmar restablecimiento" with the code, which answers 401 too (the new password is set, and the user is not logged in).

## Checks

`scripts/check.sh` is the one entry point for local runs and CI. `scripts/check.sh lint` runs ruff, the repository checks ([#repository-checks](#repository-checks)), ty, mypy, pyright ([#type-checking](#type-checking)), the import contracts (`lint-imports`, [ARCHITECTURE.md#import-contracts](ARCHITECTURE.md#import-contracts)), django-upgrade, and the OpenAPI export compared with the committed `docs/openapi.json` (`scripts/check.sh openapi` runs only that comparison); `scripts/check.sh test` checks for missing migrations, then runs pytest in parallel with coverage ([#parallel-runs](#parallel-runs)); with no argument it runs both. `scripts/check.sh reversible` unapplies and reapplies each local app's migrations, as CI does ([ci.md#reversible-migrations](ci.md#reversible-migrations)). `scripts/check.sh mutmut` runs mutation testing, never by default ([#mutation-testing](#mutation-testing)). It is not everything CI runs ([ci.md#workflows](ci.md#workflows)). It uses `config.settings.test`, unless the shell already exports another `DJANGO_SETTINGS_MODULE`, and `docs/openapi.json` is generated with those settings. The test part needs PostgreSQL. Without Docker, run it as `uv run --env-file .env scripts/check.sh` ([development/without-docker.md#checks](development/without-docker.md#checks)).

## Repository checks

`scripts/check.sh lint` runs `python -m scripts.checks`: rules about the repository itself, which no linter knows and which test no product behavior, so they live beside the linters and not in the suite. Each module in `scripts/checks/` has a `problems()` that names every file and line that breaks its rule:

| Check | Fails when |
| --- | --- |
| `cache_clear` | Code outside `conftest.py` calls `cache.clear()`, which is `FLUSHDB` on Valkey and wipes sessions, rate limits and throttles ([ARCHITECTURE.md](ARCHITECTURE.md)) |
| `artifacts` | Work notes (`FASE0-*`, `ronda*/`, audit or prompt files), logs, patches, editor state (`.vscode/`, `.idea/`), coverage data or `mutants/` are tracked |
| `suppressions` | A file holds more `noqa`, type-checker ignores, ShellCheck, hadolint or zizmor directives, `skip`, `xfail` or `--deselect`, or a `[tool.ruff.lint.per-file-ignores]` glob or `lint.ignore` turns off more rules, or ruff's `extend-exclude` or a pre-commit `exclude:` skips more patterns, than `scripts/checks/suppressions-allowed.txt` lists, or fewer: lower the count when you remove one; or a per-file-ignores rule hides no violation in the files its glob covers ([typing.md](typing.md#suppressions-that-stay)) |
| `removed_support` | Code brings back what the template removed (the script prefix, the async user creators, `ConflictError`, `CONFLICT_ERRORS`, `UTCDateTime`, `PublicId`); copy the recipe from `docs/cookbook/` instead |
| `public_apis` | Project code, tests included, imports a dependency's private or undocumented API |
| `production_imports` | A module imported at load time, or an app or middleware production loads, comes only from the dev group |
| `layers` | A public service or selector takes a positional argument or a transport object, or imports HTTP code |
| `on_delete` | A foreign key cascades without an entry in `CASCADE_ALLOWED` |
| `field_annotations` | A model field has no generic annotation ([typing.md](typing.md#model-field-annotations)) |
| `test_imports` | A test module imports another, a module outside `tests/ninja/` imports from one, the root `conftest.py` imports `ninja`, or a test imports a private (`_name`) from project code |
| `parametrize_cases` | A `@pytest.mark.parametrize` lists a single case: write a plain test |
| `test_modules` | A `test_*.py` module holds no test, or a support module under `tests/` defines a `test_*` function or `Test*` class that pytest never collects |
| `type_checker_scopes` | A ty or pyright glob matches no file, the two scopes differ, a `core/api/` module is not strict, or a `# pyright:` comment sits where pyright never reads it |
| `bruno` | A Bruno script writes a variable to a file (`bru.setEnvVar` and friends), a request has no assertion on `res.status`, or two requests of a folder share a `seq` |
| `commit_refs` | A Markdown file cites a commit by its hash, which points at nothing in a project made from the template or after a squash merge |
| `docs_anchors` | A `docs/<file>.md#<anchor>` pointer outside Markdown names a missing heading |
| `doc_paths` | A Markdown page outside `docs/cookbook/` names a repository file (`scripts/…`, `core/…`, `docker/…`) that does not exist, such as a script since renamed |
| `asvs_counts` | The result and by-chapter tables of [asvs.md](asvs.md) disagree with its requirement rows |
| `env_reference` | An environment variable the stack reads, or an example holds, is missing from `docs/environment/` |
| `list_indexes` | A list operation has no selector in `LIST_SELECTORS`, or orders by an unindexed column |
| `route_names` | An API route is not kebab-case with a trailing slash |
| `workflow_refs` | A workflow checks out `github.base_ref` or `github.head_ref`, a branch that may be gone, instead of the pull request's `base.sha` or `head.sha` |
| `action_pins` | A workflow or composite action `uses:` an action by tag instead of a full commit SHA, or a `docker://` image without a digest ([supply-chain.md#pins](supply-chain.md#pins)) |
| `pins_agree` | A tool (uv, ruff, django-upgrade, gitleaks, pre-commit, the Bruno CLI, oasdiff, lychee, Graphify) or an image (in a compose file, Dockerfile or workflow) is pinned differently in two files, or a pin the check looks for is gone ([ci.md#tool-pins](ci.md#tool-pins), [ci.md#image-pins](ci.md#image-pins)) |
| `workflow_permissions` | A workflow has no top-level `permissions:` or grants write there, a workflow a pull request triggers grants a job any write scope, or a job with `id-token: write` builds from the `type=gha` cache ([supply-chain.md#pins](supply-chain.md#pins)) |
| `nginx_sample` | The nginx sample in [NEXT-STEPS.md#nginx](NEXT-STEPS.md#nginx) loses a directive production needs: the catch-all `default_server` that closes unknown host names, the per-IP `limit_req`, the `X-Forwarded-Proto`, `X-Forwarded-For` and `X-Request-ID` headers, the localhost-only `/health/`, the refusal (instead of a redirect) of `/api/` and `/_allauth/` on port 80, `server_tokens off` in every server block (the version stays out of the `Server` header of the port 80 redirect and nginx's error pages), Mozilla's intermediate TLS (TLS 1.2 and 1.3, forward-secret AEAD ciphers for TLS 1.2, a shared session cache and no session tickets), sets in the http context a directive that Debian's or Ubuntu's `nginx.conf` already sets there (nginx would refuse the duplicate and not start), or it pins `ssl_ecdh_curve`, which would drop the post-quantum hybrid key exchange ([cookbook/post-quantum.md](cookbook/post-quantum.md#tls-on-the-host)) |
| `dockerfile_cache_order` | The layers of `docker/prod/Dockerfile` lose the order the build cache needs: `COPY . .`, code before the dependency install or before the `.venv`, a `uv sync` without `--no-install-project` or the uv cache mount, `docker/prod/` before `collectstatic`, or release metadata in the builder or before `collectstatic` |

Add a rule as a module with a `RULE` line and a `problems()` function (`scripts/checks/__main__.py` runs every module of the package whose name does not start with `_`), and break it once by hand to see it fail.

## Type checking

`scripts/check.sh lint` runs three type checkers, each for what only it checks: ty on the whole repository, first; mypy with the django-stubs plugin on the whole repository; and pyright on `apps/*/api/`, `core/api/` and `core/sentry.py` only, in `strict` mode ([typing.md#strict-api](typing.md#strict-api)). Run them on the host with `uv run --env-file .env scripts/check.sh lint`, or one at a time with `uv run ty check`, `uv run --env-file .env mypy .` and `uv run pyright`: the django-stubs plugin imports the settings, which need the `.env` values. Model fields carry their django-stubs generic type, and each checker has its own rule-scoped suppression comment. What each checker catches, how to suppress, and the upstream workarounds still in the code: [typing.md](typing.md).

## Pre-commit

Install the Git hooks once after cloning. They run on the host (ruff, django-upgrade, file hygiene, `uv lock`, gitleaks, ShellCheck on the shell scripts, zizmor on the workflows, markdownlint); ty, mypy, pyright and pytest stay in the container and CI:

```bash
uv tool install pre-commit==4.7.0
pre-commit install
```

`pre-commit run --all-files` runs every hook on the whole repository, as CI does. The markdownlint rules are in `.markdownlint-cli2.yaml` ([ci.md#docs-lint](ci.md#docs-lint)).

## Pytest

Running the test suite.

The tests marked `valkey` (`core/tests/test_valkey_integration.py` and `core/tests/ninja/test_valkey_integration.py`, plus `core/tests/test_celery_worker.py`, which starts a real `celery worker` on database 14, and the Sentry test of a traced cache read, which only reads one key) are the only ones that reach a server: the Valkey of the dev stack at `VALKEY_URL`, or the CI service. Without it they fail, never skip, because a skipped integration suite in CI would hide exactly what it is for; run the rest with `pytest -m "not valkey"`. The ones that write use databases 14 (broker) and 15 (cache) with a key prefix of their own, and delete only their own keys, one by one: nothing empties a whole database.

### Parallel runs

`scripts/check.sh test` runs pytest with [pytest-xdist](https://pytest-xdist.readthedocs.io/en/stable/distribution.html): `-n auto` starts one worker per CPU core and hands each a share of the tests. pytest-django gives each worker its own test database, `test_<name>_gw0`, `test_<name>_gw1` and so on, for a database named `<name>`. Coverage follows the workers through `patch = ["subprocess"]` in `pyproject.toml`, each into its own data file, and `scripts/check.sh` combines them before `coverage report`.

`pytest` without `-n`, or with `-n 0`, runs in one process: for one file (`pytest core/tests/test_net.py`), for `--pdb`, and to tell whether a failure depends on another test. `pytest -n auto` runs the suite in parallel without coverage.

The Valkey tests run on any worker, at the same time as each other and as another checkout's run against the same server: each module, in each worker, writes under its own `run_prefix`, and deletes only its own keys and ACL users. A new test that writes to Valkey goes through the `valkey` fixture; any other test that shares state outside its own database and `tmp_path` keeps it apart per worker the same way.

### Coverage

`coverage report` fails below `fail_under = 98` (branch coverage, `pyproject.toml`). The floor stays at 98: never lower it, and do not ratchet it toward 100. New tests target security and data branches, not the percentage.

### N plus one

[django-zeal](https://github.com/taobojlen/django-zeal) fails any test request that runs an N+1 query, and only logs a warning under the local settings. It watches requests through its middleware only, since a global context would also watch factory setup and report false positives. Its threshold is 3, because allauth and factory-boy legitimately repeat a lookup twice in one request. `ZEAL_SHOW_ALL_CALLERS` reports the real call site instead of the first middleware frame, and `account.EmailAddress` is allowlisted because allauth fetches it several times per request. Fix an N+1 with `select_related`/`prefetch_related` in the selector; only third-party models go on the allowlist. One N+1 is known and left visible: at each allauth login and each read of the session list, `allauth.usersessions` loads the user once per live session (`users.User.get()` from `UserSession.objects.purge_and_list`), with no setting or adapter method to batch it. `USER_SESSION_LIMIT` bounds it ([security.md#session-list](security.md#session-list)). It is not allowlisted, because the entry would also hide an N+1 of `User.get()` in this project's code, and the threshold stays 3: a test that logs one user in with three or more live sessions keeps `USER_SESSION_LIMIT` below 3, as `apps/users/tests/http/test_session_limit.py` does, and locally zeal logs it as a warning.

### SQL log

Set `DJANGO_LOG_SQL=True` to print every query under the local settings. Django's `django.db.backends` logger writes at DEBUG level only while `DEBUG` is true.

Query budgets (`django_assert_num_queries`) are measured with the test cache (LocMem) and `cached_db` sessions; in production Valkey serves throttling, rate limits and sessions, so they add no queries.

### Async code

pytest-django runs no `async def` test, and no async pytest plugin is installed. Test async code from a sync test through `asgiref.sync.async_to_sync`, the wrapper Django's own `TestCase` puts around an `async def` test ([Testing asynchronous code](https://docs.djangoproject.com/en/6.1/topics/testing/tools/#testing-asynchronous-code)):

```python
user = async_to_sync(User.objects.aget)(email="ada@example.com")
```

Called this way, the ORM's `sync_to_async` work runs on the test's own thread and connection, inside the test transaction, so `django_db` and query budgets behave as in a sync test. Never call the ORM under `asyncio.run`: it runs that work on another thread with its own connection, which commits outside the test transaction and leaves rows behind under `--reuse-db`. `asyncio.run` stays fine for async code that touches no database.

### Test layout

Tests are grouped by what they depend on, so the API framework can change without touching the contract tests:

- `apps/<app>/tests/http/` and `core/tests/http/`: the HTTP contract. Each test calls a literal path (`/api/v1/...`, `/_allauth/...`, `/admin/...`, `/health/...`) with `django.test.Client` and asserts the status, the headers and the body. These modules never import `ninja`. The root fixtures `client`, `user_client` (logged in through allauth headless, sending `X-Session-Token` as app clients do) and `admin_client` (a staff session cookie) authenticate; `throttled_api` serves the API with low global throttle rates, and `trusted_proxies` sets the trusted proxy count. Never change an assertion here to make a test pass after a framework change: only the client or the setup may change.
- `apps/<app>/tests/ninja/` and `core/tests/ninja/`: tests of Django Ninja itself, such as schemas, routers, exception handlers, paginators, throttle classes, parsers and the OpenAPI schema. `core/tests/ninja/fixtures.py` implements `trusted_proxies`.
- `apps/<app>/tests/services/`, `apps/<app>/tests/selectors/` and the rest of `apps/<app>/tests/` and `core/tests/`: framework-neutral tests of models, services, selectors, settings, the cache, tasks and tooling.
- `core/tests/test_openapi_conformance.py`: the API against its OpenAPI contract, with requests schemathesis generates and sends through the WSGI application ([api.md#contract-conformance](api.md#contract-conformance)). It is not under `http/`: the client is schemathesis's, not `django.test.Client`, and the test commits to the database (`transactional_db`), since the WSGI handler closes the connection of a test transaction.

A `@pytest.mark.parametrize` lists two cases or more; one case is a plain test (`scripts/checks/parametrize_cases.py`).

A helper that several test modules use lives in a support module (`core/tests/routes.py`, `core/tests/cache_helpers.py`, `core/tests/valkey_fixtures.py`), never in a `test_*.py`: a test module never imports another one. `scripts/checks/test_imports.py` enforces it, and also fails when a module outside `tests/ninja/` imports from one. The `api-framework-in-api-layer` import contract keeps `ninja` out of every test package outside `tests/ninja/`; the root `conftest.py` belongs to no package, so `scripts/checks/test_imports.py` checks it.

The root `conftest.py` marks every test under `tests/http/` with `http` and every test under `tests/ninja/` with `ninja`, by path: `pytest -m http` runs the HTTP contract alone and `pytest -m ninja` the Ninja tests.

## Mutation testing

[mutmut](https://mutmut.readthedocs.io/) changes the code one small edit at a time (`<` for `<=`, a value for `None`, a call left out) and runs the tests that reach it. An edit no test notices is a surviving mutant: a line the suite runs but does not check. `scripts/check.sh mutmut` mutates `core`, `apps` and `config`, never tests or migrations, then lists the survivors; `scripts/check.sh mutmut "core.errors*"` runs only the mutants whose names match. It needs the PostgreSQL and Valkey of the tests, with the same variables (`DJANGO_SETTINGS_MODULE=config.settings.test`, `POSTGRES_*`, `VALKEY_URL`). A full run (about 2,900 mutants) takes about 25 minutes on 8 cores. `mutmut show <name>` prints one mutant as a diff and `mutmut browse` explores the results; `mutmut apply` writes a mutant into the working tree, so never run it on uncommitted work. In CI it runs only when started by hand ([ci.md#mutation-testing](ci.md#mutation-testing)).

`[tool.mutmut]` in `pyproject.toml` sets it up:

- mutmut copies the source and the `also_copy` files into `mutants/`, which git ignores, and runs the tests there.
- `process_isolation = "forkserver"`: a fork server imports pytest and Django once and forks a clean worker per mutant. With plain `fork`, the workers would inherit the stats run's PostgreSQL connections.
- `-p core.tests.mutmut_databases`: the mutant workers run at the same time and are not pytest-xdist workers, so each claims a free slot under a file lock and uses its own test database, `test_<name>_m<slot>`. The clean and stats runs use pytest-xdist and its `test_<name>_gwN` databases. Only mutmut loads this plugin.
- `-W ignore:…`: the stats run imports mutmut's own pytest-xdist worker plugin before pytest can rewrite its asserts. Only that warning is ignored, and only in mutmut's runs; the suite keeps `filterwarnings = ["error"]`.

Two limits of mutmut 3.10.0 matter when reading the results. It mutates no function under a decorator other than `@staticmethod` or `@classmethod`: `@override` methods, Celery tasks and signal receivers, Pydantic validators, `@transaction.atomic` services and the Ninja views; check those with hand-made mutants. And the fork server imports the application before a mutant is active, so code that runs at import, such as the settings and `response_docs`, never sees the mutant, and a function called only at import shows "no tests". Check such a survivor with the whole suite in a new process, from `mutants/`:

```bash
MUTANT_UNDER_TEST=<name> python -m pytest -x -p core.tests.mutmut_databases -p no:cacheprovider
```

The run also prints `--- Logging error ---` tracebacks for mutmut's own log lines. They change no result: the fork server collects the tests in its own process, Django's console handler keeps the stream pytest captured stderr with, and pytest closes that stream when the collection ends.

## Test fixtures

The shared fixtures live in the root `conftest.py`:

- `CELERY_BROKER_URL` is removed from the environment first: Celery reads it before the Django setting, so an exported value would point the tests at a real broker.
- `clear_caches` empties every cache before each test, and refuses any backend that is not in memory: on Valkey, `clear()` is `FLUSHDB`.
- Uploads go to an in-memory storage, so tests never touch the disk.
- `on_commit_errors` fails a test when a robust `on_commit` callback raised and the test did not look. `core.tasks` registers its callbacks with `robust=True`, so Django logs the error and runs the other callbacks, in tests as in production. A test that expects such an error asserts on the records and clears the list (`core/tests/on_commit.py`).
- `assert_constant_queries(call, grow)` runs `call()`, adds rows with `grow()`, runs `call()` again and fails when the query count changed: the N+1 guard for list endpoints.
- `valkey_outage` points the default cache at a closed port, with sessions in `cached_db`: Valkey down, as the outage tests need it ([security.md#valkey-outages](security.md#valkey-outages)).
- `security_events` is `caplog` recording the `apps.users.security` logger (`SECURITY_LOGGER` in `core/tests/accounts.py`) at INFO, for a test of an account event ([security.md#security-events](security.md#security-events)).
- `no_email_rate_limits` lifts allauth's caps on verification and password reset emails, for a test that sends more of them than a user may.
- `clock` (`core/tests/clock.py`) replaces `time.time()` with a value the test moves with `clock.advance(seconds)`, for limits counted in minutes or hours: allauth's rate limits, django-axes's counters and the in-memory cache all read it.

`core/tests/accounts.py` makes the accounts: `verified_user(email)` creates a user whose primary email is verified, as after signup; `session_token(email)` also logs it in and returns its `X-Session-Token`; `token_for(user)` does the same for an existing user; `log_in(user)` logs a user in and fails the test unless the login succeeds; `post_login(email, password)` sends the login and returns the response, for a test of a refused login; and `emailed_code()` reads the verification or reset code from the last email sent.

A test that signs up, logs in or sets a password uses `PASSWORD` from `core/tests/credentials.py`. It is defined once, so ruff's hardcoded-password checks (S105, S106) need no `noqa` anywhere else. A test that needs a second password, such as a wrong or a new one, defines it next to the test.

### Production settings loader

Tests that need `config.settings.production` (or another settings module) call `load_settings` in `core/tests/production_settings.py`. It imports a fresh copy of the `config.settings` modules in the test process and puts the old ones back afterwards: `production.py` mutates dicts it shares with `base.py` (for example `DATABASES` and `CACHES`), and a fresh `base.py` gives it new dicts, so the settings the run uses never change. During the import the environment has no `DJANGO_*`, `POSTGRES_*`, `ALLAUTH_*`, `SENTRY_*`, `VALKEY_*`, `CELERY_*` or `CORS_*` variable, `FRONTEND_URL` or `DATABASE_URL`, so nothing inherited leaks in; the old environment comes back afterwards. A refusal raises `SettingsRefusedError`, whose `stderr` is the traceback Python would print.

`run_python` and `load_settings_in_a_new_process` start a new interpreter. Use them only for what changes the whole process: a `SENTRY_DSN` (it initializes the Sentry SDK), `django.setup()` or a management command, a patched import system, or the defaults `manage.py` and `config/__init__.py` write to `os.environ`.

## Graphify

[Graphify](https://github.com/Graphify-Labs/graphify) builds a local code graph that answers "what calls what". It is optional, local and code-only: it never runs in CI, never uses Graphify Cloud, and its output (`graphify-out/`) is ignored by Git. It complements [ARCHITECTURE.md](ARCHITECTURE.md), which keeps the decisions.

Install the CLI once (`uv tool install graphifyy==0.9.109`), then build the graph without any LLM call:

```bash
GRAPHIFY_BACKEND=none graphify extract . --code-only
GRAPHIFY_BACKEND=none graphify cluster-only .
```

The first command writes `graphify-out/graph.json`; the second adds `GRAPH_REPORT.md` and `graph.html`. Do not use `--strict` or `graphify hook install`. The optional agent skill is `.agents/skills/graphify/`.
