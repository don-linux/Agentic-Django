# Agentic Django

A Django Ninja template by don-linux, based on the [HackSoft Django Styleguide](https://github.com/HackSoftware/Django-Styleguide). It is a pure JSON API for clients: no HTML API views, and no i18n (`USE_I18N` is off). Registration is open; accounts verify by email code. The Django admin and, outside production, the staff schema UI at `/api/v1/docs/` are the only HTML pages.

## What it ships

Stack:

- **Python 3.14** and **Django 6.1** (6.1.4), installed and locked with **uv**
- **Django Ninja** 1.8 with an OpenAPI 3.1 schema (`docs/openapi.json`) and Swagger UI (staff session at `/api/v1/docs/`, not in production)
- **django-allauth** 65.23 in headless mode, with **django-axes** for admin lockout
- **PostgreSQL 19**, **Valkey** (cache, `cached_db` sessions, throttle state and the Celery broker), **Gunicorn** and **WhiteNoise** in production
- **Celery**, wired, with a worker that runs by default. The only shipped task is `core.ping`; there are no business tasks

Product features, all under `/_allauth/` (allauth headless) and `/api/v1/` (Ninja):

- **Signup** with a mandatory email verification **by code** (10 minutes, resend supported); signup can be closed with `DJANGO_SIGNUP_OPEN`
- **Login and logout**, session cookie with CSRF, admin lockout after repeated failures
- **Sessions**: list and end them, an opaque id per session, at most 10 per account (`USER_SESSION_LIMIT`: a login past it ends the oldest)
- **User profile**: `GET` and `PATCH` `/api/v1/users/me/`, plus a paginated user list and lookup by public id
- **Password change** and **password reset by code**; the account's address is told when its password or email changes
- **Account removal** for operators: deactivate, anonymize (the recommended erase) or hard delete, by service or management command ([docs/user-deletion.md](docs/user-deletion.md)). No self-service endpoint ships
- **Rate limits**: allauth's per-action limits plus hourly caps per address on reset and confirmation emails, and Ninja throttles (60/min anonymous, 600/min per user by default)
- **Email**: Mailpit in development, SMTP in production
- **Errors**: one JSON error body for every failure, also outside the API views

Operations:

- **Structured logs** (text or one JSON object per line) with an `X-Request-ID` on every request, response and Celery task
- **Health checks**: `/health/` (queries PostgreSQL and pings Valkey) and `/health/live/` (never touches the database or the cache)
- **Sentry**, optional (empty `SENTRY_DSN` sends nothing)
- **Production guards**: the settings module refuses to start with placeholder or weak secrets, wildcard or example hosts, an email setup that cannot reach users or sends unencrypted, an unprotected Valkey, a database link that does not verify TLS, eager Celery or a memory broker, HSTS off, or Argon2 below OWASP's minimums
- **Docker Compose** for development (Django, the Celery worker, PostgreSQL, Valkey, Mailpit; an optional Dev Container) and production (the same stack without Mailpit). TLS stays on a host proxy: [docs/NEXT-STEPS.md](docs/NEXT-STEPS.md) has the nginx sample, which negotiates post-quantum hybrid key exchange with OpenSSL 3.5 or newer ([docs/cookbook/post-quantum.md](docs/cookbook/post-quantum.md))
- **GitHub Actions** CI: secrets scan, lint, API contract, tests, production image with a smoke test and a dependency audit; image publishing is opt-in ([docs/ci.md](docs/ci.md))

For the people and agents who change it:

- Type checked with **ty** on the whole repository, **pyrefly** (strict on the API layer and the Sentry hooks), and **mypy** with the django-stubs plugin ([docs/typing.md](docs/typing.md))
- A **Bruno** collection with the account journey in order: sign up, verify, log in, profile, users, sessions, change password, log out, reset password
- `AGENTS.md` and three agent skills (`personalize-django-template`, `add-model-endpoint`, `maintain-django-template`)

## Tests

A template with about 1,100 tests looks heavy. Most of them check what a project must not break when it changes a setting, a dependency or a deploy, not business logic the template does not have.

![Tests by area: production and configuration guards 292 (26%), infrastructure 245 (22%), API contract 205 (18%), accounts and sessions 195 (17%), security 103 (9%), admin 66 (6%), dev tooling 19 (2%)](docs/assets/tests-by-area.svg)

- **Production and configuration guards** and **infrastructure** (48%): the settings that refuse to start in production when a secret, host, TLS link or hasher is wrong, and the cache, Celery, email, logging, Sentry, Docker and health plumbing that fails silently when misconfigured.
- **API contract** and **accounts and sessions** (35%): the OpenAPI schema, error body, content negotiation and user endpoints stay what the docs promise, and signup, login, verification codes, sessions and account removal behave the same under races and abuse.

## Run it

With Docker Compose installed, from a fresh clone:

```bash
cp .env.example .env
cp docker/dev/.env.example docker/dev/.env
docker compose -f docker/dev/compose.yaml up --build
```

When the stack is healthy, <http://localhost:8000/health/> answers `ok` and Mailpit shows the emails at <http://localhost:8025>. Create an account with the [Bruno collection](bruno/README.md); the checks and the setup without Docker are in [docs/development.md](docs/development.md).

## Start here

- Follow the checklist in [docs/NEXT-STEPS.md](docs/NEXT-STEPS.md); it starts with renaming the placeholders with the `personalize-django-template` skill.
- Development: [docs/development.md](docs/development.md)
- Production: [docs/deploy.md](docs/deploy.md)
- Documentation index: [docs/README.md](docs/README.md)

## License

[MIT](LICENSE)
