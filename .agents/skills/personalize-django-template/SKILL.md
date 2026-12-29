---
name: personalize-django-template
description: Personalize this Django template by asking for the display name, slug, Docker name, domain, database, admin email, time zone and package author, then plan the replacement of the placeholders project, Project, project-name, example.com, project_db and the DJANGO_ADMINS example. Use when starting a project from this template, naming the project, setting the domain, database, Docker name or package author, or replacing the generic placeholders.
---

# Personalize the Django template

Replace the template's generic identity with the project's. The output is a plan: edit nothing until the user confirms it.

## When to run

Only while `pyproject.toml` has `name = "project"`, unless the user asks to rename.

## Placeholders

| Placeholder | What it is | Where |
| --- | --- | --- |
| `project` | Python slug | `pyproject.toml`, `bruno/opencollection.yml`, the `DJANGO_CACHE_KEY_PREFIX` default |
| `Project` | Display name | `title` and `description` in `config/api.py`, email values in the env examples |
| `project-name` | Docker name, uploads path | `PROJECT_NAME`, `devcontainer.json`, `/srv/project-name` in `docker/prod/.env.example`, `docker/prod/compose.yaml` messages, `docker/prod/nginx.conf.example`, `docs/deploy.md`, `docs/security.md`, `docs/supply-chain.md` |
| `example.com` | Domain in examples and docs | `docker/prod/.env.example`, `docker/prod/nginx.conf.example`, `docs/deploy.md` |
| `project_db` | Database | `.env.example`, `docker/prod/.env.example`, `docs/development.md` |
| `admin@example.com` | `DJANGO_ADMINS` (commented) | `docker/prod/.env.example` |

**Never change the example values in code**: production refuses the example addresses, and the tests expect all of them.

- `config/settings/env.py`: `FRONTEND_URL`, `DJANGO_DEFAULT_FROM_EMAIL`, `DJANGO_EMAIL_SUBJECT_PREFIX`, `DJANGO_EMAIL_SIGNATURE_NAME` defaults.
- `core/checks.py`: `EXAMPLE_NAMES`.

Real values go in the env files. In code, change only the API's `title` and `description` (`config/api.py`) and the `DJANGO_CACHE_KEY_PREFIX` default in `config/settings/env.py` (two projects must not share Valkey keys).

## Ask

- Display name (now `Project`).
- Python slug (now `project`): a valid identifier. Default: the display name lowercased, spaces and hyphens to `_`.
- Docker name (now `project-name`): lowercase letters, digits, `-`, `_`. Default: the repository folder name; ask if it is still the template's.
- Domain (now `example.com`), optional.
- Database (now `project_db`). Default: `{slug}_db`.
- Admin email (and optional name) for `DJANGO_ADMINS`, optional.
- Time zone (now `UTC`), e.g. `America/Mexico_City`.
- Package author name and email for `pyproject.toml`.
- License of the project (now `MIT`, in `pyproject.toml`). `LICENSE` stays: MIT requires its notice in every copy of the template's code. A closed project removes the `license` line of `pyproject.toml` and says in its README that `LICENSE` covers the template only.

## Show the derived values

- Docker stacks `{docker}-dev` and `{docker}-prod`; uploads path `/srv/{docker}/uploads`.
- From (env examples only): `{Name} <noreply@{domain}>`; subject prefix `[{Name}]` plus a trailing space.
- API `title`: `{Name} API`; `description`: `The {Name} JSON API. Account endpoints under /_allauth/ belong to django-allauth and keep its own format (docs/api.md).`
- `pyproject.toml` and README description: `Backend for {domain}` (or `{Name}` without a domain).
- Production: `DJANGO_ALLOWED_HOSTS={domain}`, `DJANGO_CSRF_TRUSTED_ORIGINS`, `FRONTEND_URL` and `CORS_ALLOWED_ORIGINS` as `https://app.{domain}`.

## Plan

Only these files.

### Code and config

- `config/api.py`: `title`, `description`.
- `config/settings/env.py`: the `DJANGO_CACHE_KEY_PREFIX` default.
- `pyproject.toml`: `name`, `description`, `authors`, `license`.
- `bruno/opencollection.yml`: `info.name: {slug}`.
- `.env.example`, and `.env` if it exists: `POSTGRES_DB`, `DJANGO_TIME_ZONE`, `DJANGO_EMAIL_SIGNATURE_NAME`, `DJANGO_EMAIL_SUBJECT_PREFIX`, `DJANGO_DEFAULT_FROM_EMAIL`. In `.env`, change nothing else, and never print it.
- `docker/prod/.env.example`: `PROJECT_NAME`, `POSTGRES_DB`, `DJANGO_TIME_ZONE`, `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS`, `FRONTEND_URL`, `CORS_ALLOWED_ORIGINS`, `DJANGO_DEFAULT_FROM_EMAIL`, `DJANGO_EMAIL_SIGNATURE_NAME`, `DJANGO_EMAIL_SUBJECT_PREFIX`, the commented `DJANGO_ADMINS` (uncomment it if there is an address; with a name: `'"{Admin}" <{email}>'`), and `/srv/{docker}/uploads`.
- `docker/dev/.env.example`, and `docker/dev/.env` if it exists: `PROJECT_NAME`.
- `docker/dev/compose.yaml`: the `${PROJECT_NAME:-project-name}` fallbacks, so two projects on one machine do not share a stack.
- `.devcontainer/devcontainer.json`: `"name"`.
- `docker/prod/compose.yaml`: the `e.g. /srv/project-name/uploads` text only.
- Quote every env value that contains spaces; `uv run --env-file` stops reading at the first unquoted one.
- `docker/prod/nginx.conf.example`: `example.com` and `/srv/project-name`. `staff-path` and `203.0.113.0/24` stay for whoever deploys.
- The check of the recipes, which only fits the template as it ships: remove the `cookbook` job of `.github/workflows/ci.yml` and the `&services` mark, `scripts/cookbook.py`, `cookbook` in `scripts/check.sh`, the `cookbook` group of `pyproject.toml`, and what names them in `docs/ci.md`, `docs/development.md`, `docs/DECISIONS.md` and `docs/cookbook/README.md`. The recipes stay.
- Tests stay as they are: `config/settings/test.py` pins `Project` and `example.com` on purpose.

### Docs

- `README.md`: replace all of it, since it describes the template:

  ````markdown
  # {Name}

  Backend for {domain}: a JSON API with Django and Django Ninja.

  ## Run it

  ```bash
  cp .env.example .env
  docker compose -f docker/dev/compose.yaml up --build
  ```

  The API is at <http://localhost:8000>, and the emails it sends at <http://localhost:8025>. Try it with the [Bruno collection](bruno/README.md).

  ## More

  - Development and checks: [docs/development.md](docs/development.md)
  - Production: [docs/deploy.md](docs/deploy.md)
  - Everything else: [docs/README.md](docs/README.md)
  ````

- `AGENTS.md`: remove the bullets of this skill under `## Init` and `## Skills`. The skill stays, for a later rename.
- `docs/deploy.md`: `project-name` and `example.com`.
- `docs/development.md`: `project_db`.
- `docs/security.md`: `/srv/project-name`.
- `docs/supply-chain.md`: `project-name-prod-django`.
- `docs/openapi.json`: regenerate, never edit by hand.

If the stack already ran, warn that a new `PROJECT_NAME` creates a new stack with an empty database. Stop the old one with `docker compose -p project-name-dev down` (`-v` only if its data does not matter). With the same `PROJECT_NAME`, a new `POSTGRES_DB` needs a new database ([development.md#with-docker](../../../docs/development.md#with-docker)).

## Close

1. `uv lock` (the lock stores the package name). Without uv on the machine: `docker run --rm -u "$(id -u):$(id -g)" -e HOME=/tmp -v "$PWD:/app" -w /app ghcr.io/astral-sh/uv:python3.14-trixie-slim uv lock`.
2. Sweep:

   ```bash
   rg -n --hidden -g '!.git' -g '!.venv' -g '!.agents/skills/**' -g '!uv.lock' -g '!docs/openapi.json' \
     -g '!graphify-out/**' -g '!**/tests/**' -g '!config/settings/test.py' -g '!docs/cookbook/**' \
     -e 'project-name' -e 'project_db' -e 'example\.com' -e '\bProject\b' \
     -e '"project' -e 'name: project$' .
   ```

   Only these may remain:

   - Test addresses in `conftest.py` and `bruno/`.
   - `security-contact@example.com` in `SECURITY.md`, which the team fills in ([NEXT-STEPS.md](../../../docs/NEXT-STEPS.md)).
   - The explanations in `core/admin_lockout.py` and `docs/clients.md`.
   - The example values in `config/settings/env.py` and `core/checks.py`.
   - `${PROJECT_NAME:-project-name}` fallbacks in `docker/prod/compose.yaml`.
   - Guard explanations and syntax examples in `docker/prod/.env.example` (`you@example.com`, `ops@example.com`, `.example.com`, `every change-me and example.com`).
   - `# Project` in `.gitignore`.
   - The "Project values" bullet in `docs/settings.md`.
   - `media.example.com` in `docs/deploy.md`.
   - The "Personalize the placeholders" step in `docs/NEXT-STEPS.md`.
   - Anything left pending (domain, `DJANGO_ADMINS`).

3. `graphify-out/` describes the template: rebuild it with graphify, or delete it with its entries in `.gitignore`, `.pre-commit-config.yaml`, `.markdownlint-cli2.yaml` and `docs/typing.md`.
4. Checks, in the dev container rebuilt for the new lock. On Linux, if `id -u` or `id -g` is not 1000, set `HOST_UID` and `HOST_GID` in `docker/dev/.env` before `up`:

   ```bash
   [ -f .env ] || cp .env.example .env
   [ -f docker/dev/.env ] || cp docker/dev/.env.example docker/dev/.env
   docker compose -f docker/dev/compose.yaml config | awk '/^name:/{print; exit}'   # name: {docker}-dev
   docker compose -f docker/dev/compose.yaml up -d --build --wait
   docker compose -f docker/dev/compose.yaml exec -T django python manage.py export_openapi_schema --settings config.settings.test --api config.api.api --indent 2 > docs/openapi.json
   docker compose -f docker/dev/compose.yaml exec django scripts/check.sh
   ```

   If `up` fails because the database does not exist, create it ([development.md#with-docker](../../../docs/development.md#with-docker)) and run it again before the export, which would empty the file.

   Then validate production Compose with a temporary `docker/prod/.env` copied from the example (delete it afterwards only if you created it): `docker compose -f docker/prod/compose.yaml config --quiet`, also with `--profile beat`.

   Without Docker: `uv run --env-file .env scripts/check.sh` against local PostgreSQL and Valkey.

## Left for the user

List these; do not edit them:

- Production secrets: `DJANGO_SECRET_KEY`, `DJANGO_ADMIN_URL`, `POSTGRES_PASSWORD`, `VALKEY_PASSWORD`.
- SMTP: `DJANGO_MAILER_HOST`, `DJANGO_MAILER_USERNAME`, `DJANGO_MAILER_PASSWORD`.
- Dev ports, if other stacks run on the host (Bruno's `baseUrl` follows `DOCKER_DEV_DJANGO_PORT`).
- An existing `docker/prod/.env`.
- The `<placeholders>` in `CONTRIBUTING.md` and `SECURITY.md`: how the team works, the security contact, the supported versions and the response times.
- The domain and `DJANGO_ADMINS`, if unanswered.
- **Domain invariants** in `AGENTS.md`, with the product owner.

## Out of scope

The `config` package, test values, other skills, Dockerfiles, the rest of `.github/` and `LICENSE`.
