# CI

How the GitHub Actions workflows check the template. Local commands are in [development.md#checks](development.md#checks).

## Workflows

[`.github/workflows/ci.yml`](../.github/workflows/ci.yml) runs on pull requests and pushes to `main`:

- `secrets`: scans the whole Git history with gitleaks ([Secrets](#secrets)).
- `lint`: pre-commit, then `scripts/check.sh lint`.
- `links`: internal Markdown links and heading anchors, offline ([Docs lint](#docs-lint)).
- `api-contract`: pull requests only. oasdiff compares `docs/openapi.json` with the copy at the pull request's base commit (`base.sha`, never the branch name, which a stacked pull request loses) and fails on a breaking change ([api.md#breaking-changes](api.md#breaking-changes)).
- `test`: `scripts/check.sh test` against PostgreSQL, on one pytest-xdist worker per CPU core of the runner (the tests marked `valkey` also use a Valkey service), then `scripts/check.sh reversible`.
- `docker`: validates the production and development Compose files with the example values, builds the production image, checks that `/app` holds only the runtime files `.dockerignore` lets in ([deploy.md#image](deploy.md#image)), scans it with Trivy and keeps its SBOM as an artifact ([supply-chain.md#sboms](supply-chain.md#sboms)), runs `manage.py check --deploy`, and smoke-tests it against a password-protected Valkey, including that gunicorn's access line for the login is JSON with the request id ([deploy.md#gunicorn](deploy.md#gunicorn)).
- `compose-smoke`: starts the production stack with `docker compose up --wait`, generated secrets and Mailpit as the relay, then signs up, verifies the emailed code and logs in ([Compose smoke](#compose-smoke)).
- `bruno`: the Bruno smoke requests against `runserver` ([Bruno smoke](#bruno-smoke)).

A new push to a pull request cancels the run still in progress for it. On `main`, a run in progress always finishes, and of the pushes waiting behind it only the newest runs. Every checkout drops the GitHub token after cloning (`persist-credentials: false`), and multi-line steps run under `set -euo pipefail`.

[`.github/workflows/audit.yml`](../.github/workflows/audit.yml) audits the dependencies ([Audit](#audit)) and keeps their SBOM ([supply-chain.md#sboms](supply-chain.md#sboms)). [`.github/workflows/publish.yml`](../.github/workflows/publish.yml) publishes a signed image on a version tag, only once the repository opts in ([supply-chain.md#publishing](supply-chain.md#publishing)). [`.github/workflows/links.yml`](../.github/workflows/links.yml) checks the external links every Monday ([Docs lint](#docs-lint)). [`.github/workflows/mutmut.yml`](../.github/workflows/mutmut.yml) runs mutation testing, only when started by hand ([Mutation testing](#mutation-testing)). [`.github/workflows/zap.yml`](../.github/workflows/zap.yml) scans the production stack with OWASP ZAP every Wednesday and when started by hand ([ZAP](#zap)).

### Lint

pre-commit runs every hook, then `scripts/check.sh lint` runs ruff, the repository checks (`python -m scripts.checks`), ty, mypy, pyright, the import contracts (`lint-imports`), `django-upgrade --check`, the OpenAPI export (`export_openapi_schema`, its stdout redirected to a temporary file) and a diff against the committed `docs/openapi.json`.

### Secrets

The gitleaks CLI is pinned by version and checksum and scans the full history. `gitleaks-action` is not used: it needs a license for repositories owned by an organization.

#### Gitleaks config

`.gitleaks.toml` allows only the known placeholders.

### Test

The tests marked `valkey` fail, never skip, when the Valkey service is missing. Each pytest-xdist worker creates its own test database, `test_ci_gw0` and so on, on the PostgreSQL service; the service is discarded with the job ([development.md#parallel-runs](development.md#parallel-runs)).

### Migration lint

`scripts/check.sh test` runs `lintmigrations --warnings-as-errors` ([django-migration-linter](https://github.com/David-Wobrock/django-migration-linter)) on the local apps' migrations, after `makemigrations --check`. It reads the SQL of each migration and fails on what locks or breaks a live database: a `NOT NULL` column without a database default, a dropped or renamed column or table, an index built without `CONCURRENTLY`, a `RunPython` without a reverse. Fix the migration ([deploy.md#migrate](deploy.md#migrate)); third-party apps are not linted, since their migrations are not ours to change.

### Reversible migrations

CI unapplies and reapplies each local app's migrations, so every `RunPython` needs a reverse, and a broken reverse is found here instead of during a rollback. `scripts/local_apps_with_migrations.py` lists the apps from disk, with no database. Locally, `scripts/check.sh reversible` runs the same loop with the test settings, and only against a throwaway database named `ci`, `test`, `ci_*` or `test_*`: unapplying `users` also unapplies every app that depends on it, so it refuses the dev database (`project_db`).

### Docker compose validation

The production Compose file must parse with the example values alone, with and without the `beat` profile. The example is copied to `docker/prod/.env`, as a deploy does, so the services' `env_file` is read too: `--no-env-resolution` cannot skip the copy, because Compose 2.38 loads env files before it looks at that flag.

The step unsets the workflow's `POSTGRES_*` and `DJANGO_SETTINGS_MODULE` first: Compose interpolation prefers the shell over `docker/prod/.env`, so CI's own values would hide a missing or broken example. It then checks that `postgres_db` received the example's `POSTGRES_DB`, `POSTGRES_USER` and `POSTGRES_PASSWORD`, printing names only. The development Compose file, with and without the Dev Container override, must parse with `.env.example` and `docker/dev/.env.example`.

### Docker smoke

- A fixed HIGH or CRITICAL vulnerability in an OS or Python package fails the build.
  - The image's `runtime` stage is built without its layer cache (`no-cache-filters`), so its `apt-get upgrade` installs the Debian security updates published that day. The `builder` stage is exported to the GitHub Actions cache (`type=gha`, `scope=django-prod`, `mode=min` on `--target builder`) and imported by this job and by `compose-smoke`. `mode=max` would also export the runtime layers, which this job rebuilds on every run and which therefore change every time ([Build cache mode](https://docs.docker.com/build/cache/backends/#cache-mode), [deploy.md#image-build-cache](deploy.md#image-build-cache)). A cache write that fails does not fail the build (`ignore-error=true`).
  - When the scan still fails, the fix is not in Debian yet, or the package is a Python one: bump the base image digest or the package to clear it.
- A service cannot override its command, so the image's flags are appended, and the throwaway Valkey password is repeated in the steps that start django. The first container is left running for the next request.
- A failed login must answer 400, never 500, and leave allauth's rate-limit counters in Valkey: a cache that failed open would also answer 400, and only the missing counters show it.
- The same image runs the Celery worker with the production settings: it must reach the broker, answer the healthcheck's ping, run a task and log it as one JSON object. No request enqueued that task, so its task id stands in for the request id.

### Compose smoke

The `docker` job runs the image by itself; `compose-smoke` runs `docker/prod/compose.yaml` the way [deploy.md](deploy.md) does, so it also checks the healthchecks, the `depends_on` order, the migrations on start, the read-only root and the uploads bind mount.

- `docker/prod/.env` comes from `docker/prod/.env.example` with every secret generated in the job (`secrets.token_*`) and never printed. The production guards refuse the example values, so the stack only starts with real ones.
- `docker/ci/compose-smoke.yaml` adds Mailpit (the image of `docker/dev/compose.yaml`; keep the two in sync). Production refuses plain SMTP, so Mailpit requires STARTTLS with a certificate for `mailpit` that the job generates, and django trusts only that certificate (`SSL_CERT_FILE`). `DJANGO_MAILER_HOST=mailpit` and that trust are the only changes from a real deployment.
- `up --wait` waits for every healthcheck, the Celery worker's included. Then one request each: `/health/`, a signup (401 until the email is verified), the code from Mailpit's API, the verification, a login and `GET /api/v1/users/me/`.
- The last step always prints the logs of `django` and `celery_worker` and runs `down --volumes`.
- The image is built by `docker/build-push-action` from the layers the `docker` job exported (`type=gha`, `scope=django-prod`, read only: one job writes the cache), with the image name and `APP_NAME` that `docker compose config` reports, so they follow a personalized `PROJECT_NAME`, and `up --no-build` fails when they drift apart. Compose alone would build it again with no cache.

### Docs lint

markdownlint-cli2 runs as a pre-commit hook, so the lint job's pre-commit step checks every Markdown file (`.markdownlint-cli2.yaml`: `MD013` off, `MD024` siblings only). The `links` job runs lychee offline: internal links and heading anchors only (`lychee.toml`), so a third-party outage cannot fail a pull request. `links.yml` checks the external URLs every Monday and on demand (`workflow_dispatch`), with retries, and counts a 429 as reachable; a red run there is a heads-up, not a merge gate. Both pin `lycheeVersion` next to the action SHA; bump them together. Locally, `lychee --offline` does the same; `lychee.toml` skips `.venv/`, because the glob is expanded without `.gitignore` and would reach the Markdown of every installed package. lychee reads only Markdown, so `scripts/checks/docs_anchors.py` checks the `docs/<file>.md#<anchor>` pointers everywhere else (code comments, Compose, scripts, env examples) against the headings.

### Bruno smoke

The `bruno` job migrates a fresh database, runs `seed_dev` with the local settings (no `.env` file; the workflow env holds every value), starts `runserver`, and runs the requests tagged `smoke` with the `seed` environment ([development.md#bruno](development.md#bruno)). None of them sends email, so the job has no Mailpit.

## Mutation testing

`mutmut.yml` runs only on `workflow_dispatch` (Actions > Mutmut > Run workflow), never on a push, a pull request or a schedule, and gates nothing: it runs `scripts/check.sh mutmut` over the whole template and lists the surviving mutants in the log. The job has the PostgreSQL and Valkey services, images and environment of the `test` job, and a 120-minute limit: a full run (2,935 mutants) took 24 minutes on 8 cores, so about 50 on the runner's 4, and the limit is twice that so a growing suite does not cut the run short ([GitHub-hosted runners](https://docs.github.com/en/actions/reference/runners/github-hosted-runners)). How to read the results: [development.md#mutation-testing](development.md#mutation-testing).

## Required checks

The jobs to mark as required in the branch protection rule for `main` (or a ruleset): `secrets`, `lint`, `links`, `api-contract`, `test`, `docker`, `compose-smoke` and `bruno` from `ci.yml`, and `audit` from `audit.yml`. GitHub lists a check only after it has run once on the repository. A required `audit` blocks every merge while a pinned dependency has a known vulnerability, which is the rule in [Audit](#audit): bump the pin, or ignore by its ID an advisory that does not apply. `audit` never leaves the required checks.

The rule for `main` (Settings → Branches), or a branch ruleset (Settings → Rules → Rulesets), takes these settings. A private repository needs a paid plan (GitHub Pro, Team or Enterprise) for either.

- **Require status checks to pass**, with the nine jobs above, each bound to the GitHub Actions app (ID 15368) so a status of the same name from another source cannot satisfy it. Leave "Require branches to be up to date before merging" off (`strict: false`): CI runs again on the push to `main` after the merge.
- **No required reviews.** The template has one maintainer, and GitHub does not let the author approve their own pull request, so a required review would block every merge.
- **Administrators can bypass** (`enforce_admins: false`), so in an emergency the owner can still merge with a red or missing check, for example while GitHub Actions is down.
- **Force pushes and deletion of `main` stay blocked**, the default for a new rule.

The same rule from the command line, as a repository admin. `PUT` replaces the whole rule, so send every field:

```bash
gh api -X PUT repos/<owner>/<repo>/branches/main/protection --input - <<'EOF'
{
  "required_status_checks": {
    "strict": false,
    "checks": [
      {"context": "secrets", "app_id": 15368},
      {"context": "lint", "app_id": 15368},
      {"context": "links", "app_id": 15368},
      {"context": "api-contract", "app_id": 15368},
      {"context": "test", "app_id": 15368},
      {"context": "docker", "app_id": 15368},
      {"context": "compose-smoke", "app_id": 15368},
      {"context": "bruno", "app_id": 15368},
      {"context": "audit", "app_id": 15368}
    ]
  },
  "enforce_admins": false,
  "required_pull_request_reviews": null,
  "restrictions": null,
  "allow_force_pushes": false,
  "allow_deletions": false
}
EOF
```

`gh api repos/<owner>/<repo>/branches/main/protection` reads it back. A ruleset gets the same settings: target the default branch; add "Require status checks to pass" with the nine checks from GitHub Actions and "Require branches to be up to date before merging" off; keep "Restrict deletions" and "Block force pushes"; add no pull request rule; and put the Repository admin role on the bypass list. A ruleset binds administrators too, so that bypass entry is what `enforce_admins: false` does in a classic rule. A renamed job is a new check name: change the rule together with the pull request that renames it, or every merge waits for a check that never reports.

## Audit

`.github/workflows/audit.yml` is separate from CI, so the weekly schedule audits dependencies without re-running lint, tests and the image build. It needs only uv: `uv export` reads `uv.lock` without installing anything, and the hashes let `pip-audit` skip pip's resolution and audit exactly the locked versions, optional extras and every dependency group included. pip-audit itself is the `audit` group of `uv.lock`, run with `uv run --isolated --only-group audit`: a throwaway environment without the project, so pip-audit and its dependencies install from the lock with their hashes, Dependabot bumps them with the other packages, and the audit covers them too. `uv sync` never installs that group.

It runs on pull requests, pushes to `main`, and every Monday, so new advisories surface without a push. Run it locally with:

```bash
uv export --locked --no-emit-project --all-extras --all-groups --format requirements.txt -o /tmp/requirements.txt
uv run --isolated --locked --only-group audit pip-audit --strict --disable-pip -r /tmp/requirements.txt
```

When an advisory does not apply to this project, ignore that one advisory, never the check: add `--ignore-vuln <ID>` (its PYSEC, GHSA or CVE ID) to the `pip-audit` command in `audit.yml`, with a comment that says why it does not apply and the date it expires. Never delete or skip the job, and never drop it from the [required checks](#required-checks).

## Dependabot

Dependabot checks each ecosystem weekly and keeps at most 5 of its pull requests open, for versions at least 7 days old (`cooldown.default-days: 7` in `.github/dependabot.yml`); security updates ignore both the schedule and the cooldown. This 7-day cooldown applies only to Dependabot. Manual upgrades of this template may pin the latest stable release without waiting. Composite actions under `.github/actions/` need their own directory entry. The Python image gets patch updates only. Major PostgreSQL and Valkey upgrades are ignored: a major PostgreSQL needs a dump and restore ([deploy.md#postgresql-major-upgrade](deploy.md#postgresql-major-upgrade)), and a new Valkey may write data files the old one refuses to load, so changing the tag back does not undo it.

What Dependabot skips (the [tool pins](#tool-pins), the service images in `ci.yml`, Python minor releases, PostgreSQL and Valkey majors, end-of-life dates), and everything after a long pause, is covered by the [maintain-django-template](../.agents/skills/maintain-django-template/SKILL.md) skill: a read-only audit first, then a tiered upgrade plan.

## Tool pins

Dependabot does not bump these, so they move together, by hand. The `pins_agree` repository check (`scripts/checks/pins_agree.py`, in `scripts/check.sh lint`) fails while two copies of one differ, and when a copy it looks for is gone:

- uv: `.github/actions/setup-python-env`, both Dockerfiles (`COPY --from`, which Dependabot does not update; the image is pinned by tag and digest, so update both, from `docker buildx imagetools inspect ghcr.io/astral-sh/uv:<version>`) and the uv pre-commit hook: update all four together. The same action sets Python 3.14 (`UV_PYTHON`) and caches the uv-managed Python.
- gitleaks: the pre-commit hook and the version and checksum in `ci.yml`.
- oasdiff: the version and checksum in `ci.yml` (`api-contract` job) and the command in [api.md#breaking-changes](api.md#breaking-changes).
- pre-commit: `uvx pre-commit@<version>` in `ci.yml` and `uv tool install pre-commit==<version>` in [development.md#pre-commit](development.md#pre-commit). It stays a uv tool, unlike pip-audit: its hooks run on the host, where a Docker setup has no project environment to hold it, and a group in `uv.lock` would leave the host's pin to drift from CI's.
- lychee: `lycheeVersion` and the action SHA in `ci.yml` and `links.yml`.
- The Bruno CLI: `@usebruno/cli@<version>` in `ci.yml` and [development.md#bruno](development.md#bruno).
- Graphify, optional and local: `graphifyy==<version>` in [development.md#graphify](development.md#graphify) and twice in `.agents/skills/graphify/SKILL.md`.

Dependabot does bump ruff and django-upgrade, but twice: the pre-commit hook in the pre-commit pull request, and the `dev` group of `pyproject.toml` in a pull request of its own (they are left out of the grouped `python` one). `pins_agree` fails on each until the other is pushed to its branch: merge the two together.

## Image pins

Each Dockerfile builds every stage on its first `FROM`, the only one Dependabot updates ([deploy.md#image](deploy.md#image)). The service images in `ci.yml` (Postgres and Valkey) must match both compose files: Dependabot does not update service images in workflows, so push the same tag and digest for `ci.yml` and `mutmut.yml` to the branch of a Dependabot pull request that bumps the Postgres or Valkey image. Dependabot moves an image in every compose file in one pull request (the `docker-compose` group, `docker/ci` included). The `pins_agree` check fails while any two references to one image differ, in any compose file, Dockerfile or workflow.

## ZAP

`.github/workflows/zap.yml` runs `docker/zap/scan.sh`: the production stack behind the nginx sample, scanned by OWASP ZAP ([zap.md](zap.md)). It runs every Wednesday at 14:00 UTC (08:00 in Mexico City) and on `workflow_dispatch`, and not on pull requests or pushes: it builds the image and runs about half an hour of scans, so it would add that time to every pull request. It has `contents: read` and drops the GitHub token after checkout. The job fails when a scan reports an alert that [`.zap/rules.tsv`](../.zap/rules.tsv) does not document; the text reports are printed in the job log.
