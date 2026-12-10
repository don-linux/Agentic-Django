# Agentic Django

A Django Ninja template by don-linux, based on the [HackSoft Django Styleguide](https://github.com/HackSoftware/Django-Styleguide). It is a pure JSON API for clients: no HTML API views, and no i18n (`USE_I18N` is off). Registration is open; accounts verify by email code. The Django admin and, outside production, the staff schema UI at `/api/v1/docs/` are the only HTML pages.

## What it ships

- **Python 3.14** and **Django 6.1**, installed and locked with **uv**
- **Django Ninja**, with an OpenAPI 3.1 schema (`docs/openapi.json`) and Swagger UI (staff session at `/api/v1/docs/`, not in production)
- Type checked with **ty** on the whole repository, **mypy** with the django-stubs plugin, and **pyright** in strict mode on the API layer and the Sentry hooks ([docs/typing.md](docs/typing.md))
- **django-allauth** in headless mode: signup, login, email verification by code, and password reset over JSON
- **PostgreSQL 19**
- **Valkey**, on by default: cache, session cache (`cached_db`), and the Celery broker
- **Celery**, wired, with a worker that runs by default. The only shipped task is `core.ping`; there are no business tasks
- **Gunicorn** and **WhiteNoise** in production
- **Docker Compose** for development (Django, the Celery worker, PostgreSQL, Valkey, and Mailpit) and production (the same stack without Mailpit; TLS stays on a host proxy). An optional Dev Container uses the dev compose file
- A **Bruno** collection for trying the API by hand
- **GitHub Actions** CI: secrets scan, lint, API contract, tests, production image with a smoke test, and a dependency audit; image publishing is opt-in ([docs/ci.md](docs/ci.md))
- **Sentry**, optional (empty `SENTRY_DSN` sends nothing)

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
