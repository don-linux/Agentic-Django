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
| `Project` | Display name | `NINJA_TITLE`, `NINJA_DESCRIPTION`, email values in the env examples |
| `project-name` | Docker name, uploads path | `PROJECT_NAME`, `devcontainer.json`, `/srv/project-name` in `docker/prod/.env.example`, `docker/prod/compose.yaml` messages, `docs/NEXT-STEPS.md`, `docs/deploy.md`, `docs/security.md`, `docs/supply-chain.md` |
| `example.com` | Domain in examples and docs | `docker/prod/.env.example`, `docs/NEXT-STEPS.md` |
| `project_db` | Database | `.env.example`, `docker/prod/.env.example`, `docs/NEXT-STEPS.md`, `docs/deploy.md` |
| `admin@example.com` | `DJANGO_ADMINS` (commented) | `docker/prod/.env.example` |

**Never change the denylist defaults in code**: they must stay values production refuses.

- `config/settings/env.py`: `FRONTEND_URL`, `DJANGO_DEFAULT_FROM_EMAIL`, `DJANGO_EMAIL_SUBJECT_PREFIX`, `DJANGO_EMAIL_SIGNATURE_NAME` defaults.
- `config/settings/guards.py`: `EXAMPLE_DOMAINS` and its checks.

Real values go in the env examples. In code, change only `NINJA_TITLE`, `NINJA_DESCRIPTION` and the `DJANGO_CACHE_KEY_PREFIX` fallback (two projects must not share Valkey keys).

## Ask

- Display name (now `Project`).
- Python slug (now `project`): a valid identifier. Default: the display name lowercased, spaces and hyphens to `_`.
- Docker name (now `project-name`): lowercase letters, digits, `-`, `_`. Default: the repository folder name; ask if it is still the template's.
- Domain (now `example.com`), optional.
- Database (now `project_db`). Default: `{slug}_db`.
- Admin email (and optional name) for `DJANGO_ADMINS`, optional.
- Time zone (now `UTC`), e.g. `America/Mexico_City`.
- Package author name and email for `pyproject.toml`. `LICENSE` keeps "Don Linux"; the adopter may add a line.

## Show the derived values

- Docker stacks `{docker}-dev` and `{docker}-prod`; uploads path `/srv/{docker}/uploads`.
- From (env examples only): `{Name} <noreply@{domain}>`; subject prefix `[{Name}]` plus a trailing space.
- `NINJA_TITLE`: `{Name} API`; `NINJA_DESCRIPTION`: `The {Name} JSON API. Account endpoints under /_allauth/ belong to django-allauth and keep its own format (docs/api.md).`
- `pyproject.toml` and README description: `Backend for {domain}` (or `{Name}` without a domain).
- Production: `DJANGO_ALLOWED_HOSTS={domain}`, `DJANGO_CSRF_TRUSTED_ORIGINS`, `FRONTEND_URL` and `CORS_ALLOWED_ORIGINS` as `https://app.{domain}`.

## Plan

Only these files.

### Code and config

- `config/settings/base.py`: `NINJA_TITLE`, `NINJA_DESCRIPTION`, the `or "project"` cache prefix fallback.
- `pyproject.toml`: `name`, `description`, `authors`.
- `bruno/opencollection.yml`: `info.name: {slug}`.
- `.env.example`: `POSTGRES_DB`, `DJANGO_TIME_ZONE`, `DJANGO_EMAIL_SIGNATURE_NAME`, and the commented subject prefix and From.
- `docker/prod/.env.example`: `PROJECT_NAME`, `POSTGRES_DB`, `DJANGO_TIME_ZONE`, `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS`, `FRONTEND_URL`, `CORS_ALLOWED_ORIGINS`, `DJANGO_DEFAULT_FROM_EMAIL`, `DJANGO_EMAIL_SIGNATURE_NAME`, the commented subject prefix and `DJANGO_ADMINS` (with a name: `'"{Admin}" <{email}>'`), and `/srv/{docker}/uploads`.
- `docker/dev/.env.example`, and `docker/dev/.env` if it exists: `PROJECT_NAME`.
- `.devcontainer/devcontainer.json`: `"name"`.
- `docker/prod/compose.yaml`: the `e.g. /srv/project-name/uploads` text only.
- Quote every env value that contains spaces; `uv run --env-file` stops reading at the first unquoted one.
- Tests stay as they are: `config/settings/test.py` pins `Project` and `example.com` on purpose.

### Docs

- `README.md`: title `# {Name}` and first paragraph `Backend for {domain}`.
- `AGENTS.md`: remove the `## Init` bullet that sends here and `: first, when name = "project"` under `## Skills`.
- `docs/NEXT-STEPS.md`: `example.com`, `project_db`, `/srv/project-name`, except in the "Personalize the placeholders" step.
- `docs/deploy.md`: `/srv/project-name` and `project_db`.
- `docs/security.md`: `/srv/project-name`.
- `SECURITY.md`: `<security-contact@example.com>` and the `<placeholder>` values on lines 7 and 15–20.
- `docs/supply-chain.md`: `project-name-prod-django`.
- `docs/openapi.json`: regenerate, never edit by hand.

Warn that a new `PROJECT_NAME` creates a new stack and database volume; stop the old one with `docker compose -p project-name-dev down` (`-v` only if its data does not matter).

## Close

1. `uv lock` (the lock stores the package name).
2. Sweep:

   ```bash
   rg -n --hidden -g '!.git' -g '!.venv' -g '!.agents/skills/**' -g '!uv.lock' -g '!docs/openapi.json' \
     -e 'project-name' -e 'project_db' -e 'example\.com' -e '\bProject\b' \
     -e '"project' -e 'name: project$' .
   ```

   Only these may remain:

   - Test addresses and hosts in `apps/**/tests/`, `core/tests/`, `config/settings/test.py` and `bruno/environments/local.yml`.
   - Denylist defaults in `config/settings/env.py`, `guards.py` and the comment in `production.py`.
   - `${PROJECT_NAME:-project-name}` fallbacks in the Compose files.
   - Guard explanations and syntax examples in `docker/prod/.env.example` (`you@example.com`, `ops@example.com`, `every example.com / example.org / example.net`).
   - `# Project` in `.gitignore`, `checks@example.com` in `scripts/checks/list_indexes.py`, `project["project"]` in `scripts/checks/production_imports.py`.
   - The "Project values" bullet in `docs/settings.md`.
   - `"project-excludes"` and `"project-includes"` in `scripts/checks/type_checker_scopes.py`.
   - The `openssl s_client -connect example.com:443` example in `docs/cookbook/post-quantum.md` and `media.example.com` in `docs/NEXT-STEPS.md`.
   - The "Personalize the placeholders" step in `docs/NEXT-STEPS.md`.
   - Anything left pending (domain, `DJANGO_ADMINS`).

3. Checks, in the dev container rebuilt for the new lock:

   ```bash
   [ -f .env ] || cp .env.example .env
   [ -f docker/dev/.env ] || cp docker/dev/.env.example docker/dev/.env
   docker compose -f docker/dev/compose.yaml config | awk '/^name:/{print; exit}'   # name: {docker}-dev
   docker compose -f docker/dev/compose.yaml up -d --build
   docker compose -f docker/dev/compose.yaml exec -T django python manage.py export_openapi_schema --settings config.settings.test --api config.api.api --indent 2 > docs/openapi.json
   docker compose -f docker/dev/compose.yaml exec django scripts/check.sh
   ```

   Then validate production Compose with a temporary `docker/prod/.env` copied from the example (delete it afterwards only if you created it): `docker compose -f docker/prod/compose.yaml config --quiet`, also with `--profile beat`.

   Without Docker: `uv run --env-file .env scripts/check.sh` against local PostgreSQL and Valkey.

## Left for the user

List these; do not edit them:

- Production secrets: `DJANGO_SECRET_KEY`, `DJANGO_ADMIN_URL`, `POSTGRES_PASSWORD`, `VALKEY_PASSWORD`.
- SMTP: `DJANGO_MAILER_HOST`, `DJANGO_MAILER_USERNAME`, `DJANGO_MAILER_PASSWORD`.
- Dev ports, if other stacks run on the host (Bruno's `baseUrl` follows `DOCKER_DEV_DJANGO_PORT`).
- `POSTGRES_DB` in an existing `.env` or `docker/prod/.env`.
- The `<placeholders>` in `SECURITY.md` and `CONTRIBUTING.md`.
- The domain and `DJANGO_ADMINS`, if unanswered.
- **Domain invariants** in `AGENTS.md`, with the product owner.

## Out of scope

The `config` package, test values, other skills, Dockerfiles, `.github/` and `LICENSE`.
