# Agentic Django

A template to start a JSON API with Django 6.1, Django Ninja and Python 3.14: accounts, typed code, tests and a production setup, ready for a browser app, a mobile app or another server. You add the domain.

## Run it

You need Docker with Compose.

```bash
cp .env.example .env
docker compose -f docker/dev/compose.yaml up --build
```

The API answers at <http://localhost:8000/health/>, and every email it sends arrives at <http://localhost:8025>.

## Call it

Sign up. The 401 means that the address is not verified yet, and `meta.session_token` is the session:

```bash
curl http://localhost:8000/_allauth/app/v1/auth/signup \
  --json '{"email": "ana@example.com", "password": "correct-horse-battery"}'
```

Verify it with the code from the email. The answer has a new token:

```bash
curl http://localhost:8000/_allauth/app/v1/auth/email/verify \
  --header "X-Session-Token: $TOKEN" --json '{"key": "<code>"}'
```

Call the API:

```bash
curl http://localhost:8000/api/v1/users/me/ --header "X-Session-Token: $TOKEN"
```

A browser app uses a cookie instead ([docs/clients.md](docs/clients.md)). The [Bruno collection](bruno/README.md) has every request, and staff open Swagger at <http://localhost:8000/api/v1/docs/>.

## What it ships

- **API.** [Django Ninja](https://django-ninja.dev/) as its guide documents it: schemas, filters, pagination, throttles, one error body, an OpenAPI 3.1 contract in [docs/openapi.json](docs/openapi.json).
- **Accounts.** [django-allauth](https://docs.allauth.org/) headless: sign-up and password reset with emailed codes, change of password and address, a list of sessions to end, rate limits. A person reads, updates and deletes their own account at `/api/v1/users/me/`. MFA, phone and OAuth are off ([docs/auth/README.md](docs/auth/README.md)).
- **Data.** PostgreSQL 19 for everything that must last, sessions included. Valkey for the cache, the limits and the task queue.
- **Tasks.** Celery is wired and has no task of its own; without tasks, turn its worker off ([docs/tasks.md](docs/tasks.md)).
- **Production.** Docker Compose behind nginx on one server, or the image alone on a platform. Backups, health checks, JSON logs with a request id, optional Sentry. A setting that would be unsafe stops the start ([docs/deploy.md](docs/deploy.md)).
- **Checks.** One command runs ruff, strict mypy, migration checks and the tests, on your machine and in CI ([docs/development.md](docs/development.md#checks)).
- **Recipes.** Organizations and roles, private files, idempotent creates, audit log, encrypted fields, reports, outbox: code to copy when you need it ([docs/cookbook/](docs/cookbook/README.md)).
- **Agents.** Rules in [AGENTS.md](AGENTS.md), and skills to personalize the template, add a model with its endpoints and update dependencies.

It has no HTML pages besides the admin and Swagger, and no translations. The code follows the services and selectors of the [HackSoft Django Styleguide](https://github.com/HackSoftware/Django-Styleguide) ([docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)).

## Start a project

Follow [docs/NEXT-STEPS.md](docs/NEXT-STEPS.md), from the names to the first deploy. All the documentation: [docs/README.md](docs/README.md).

## License

[MIT](LICENSE)
