# CI

GitHub Actions. Local commands: [development.md#checks](development.md#checks).

## Workflows

[`ci.yml`](../.github/workflows/ci.yml), on pull requests and pushes to `main` (a new PR push cancels the running one; on `main` runs finish and only the newest queued push runs; checkouts use `persist-credentials: false`):

- `secrets`: gitleaks over the whole history ([Secrets](#secrets)).
- `lint`: pre-commit, then `scripts/check.sh lint` ([Lint](#lint)).
- `links`: lychee offline ([Docs lint](#docs-lint)).
- `api-contract` (PRs): oasdiff against the PR's `base.sha` ([api.md#breaking-changes](api.md#breaking-changes)).
- `test`: `scripts/check.sh test` on PostgreSQL and Valkey services, then `scripts/check.sh reversible`.
- `docker`: Compose validation, image build, `/app` contents check ([deploy.md#image](deploy.md#image)), Trivy + SBOM ([supply-chain.md#sboms](supply-chain.md#sboms)), `check --deploy`, smoke against a password-protected Valkey ([Docker smoke](#docker-smoke)).
- `compose-smoke`: the production stack end to end ([Compose smoke](#compose-smoke)).
- `bruno`: smoke requests against `runserver` ([Bruno smoke](#bruno-smoke)).

Other workflows: [`audit.yml`](../.github/workflows/audit.yml) ([Audit](#audit)), [`publish.yml`](../.github/workflows/publish.yml) (opt-in signed image, [supply-chain.md#publishing](supply-chain.md#publishing)), [`links.yml`](../.github/workflows/links.yml) (external links, Mondays), [`mutmut.yml`](../.github/workflows/mutmut.yml) (by hand, [Mutation testing](#mutation-testing)), [`zap.yml`](../.github/workflows/zap.yml) ([ZAP](#zap)).

### Lint

pre-commit (every hook), then `scripts/check.sh lint`: ruff, `python -m scripts.checks`, ty, mypy, pyright, `lint-imports`, `django-upgrade --check`, and the `docs/openapi.json` diff.

### Secrets

The gitleaks CLI is pinned by version and checksum (`gitleaks-action` needs a license for organizations). `.gitleaks.toml` allows only the known placeholders.

### Migration lint

`lintmigrations --warnings-as-errors` ([django-migration-linter](https://github.com/David-Wobrock/django-migration-linter)) runs in `scripts/check.sh test` on local apps: fix the migration, never silence it ([deploy.md#migrate](deploy.md#migrate)).

### Reversible migrations

Each local app's migrations are unapplied and reapplied (`scripts/local_apps_with_migrations.py`), so every `RunPython` needs a working reverse. `scripts/check.sh reversible` refuses any database not named `ci`, `test`, `ci_*` or `test_*` (unapplying `users` cascades).

### Docker compose validation

The production and development Compose files must parse with the example env files alone (production with and without `beat`). CI's own `POSTGRES_*` and `DJANGO_SETTINGS_MODULE` are unset first, since Compose interpolation prefers the shell; `postgres_db` must receive the example's values.

### Docker smoke

- Trivy fails on a fixed HIGH/CRITICAL OS or Python vulnerability. `runtime` is built without layer cache (fresh Debian updates); only `builder` is exported to the Actions cache (`type=gha`, `scope=django-prod`, `mode=min`). If the scan still fails, bump the base image digest or the package.
- A failed login must answer 400 and leave allauth's counters in Valkey (proves the cache did not fail open).
- The same image runs the worker: broker reachable, ping answered, a task logged as one JSON line.

### Compose smoke

Runs `docker/prod/compose.yaml` as [deploy.md](deploy.md) does, with secrets generated in the job and never printed.

- `docker/ci/compose-smoke.yaml` adds Mailpit (same image as `docker/dev/compose.yaml`; keep them in sync) with STARTTLS and a job-generated certificate trusted via `SSL_CERT_FILE`; that is the only difference from a real deployment.
- `up --wait`, then `/health/`, signup, the Mailpit code, verification, login, `GET /api/v1/users/me/`; always prints `django`/`celery_worker` logs and runs `down --volumes`.
- The image comes from the `docker` job's cache (read-only), named from `docker compose config`; `up --no-build` fails if names drift.

### Docs lint

- markdownlint-cli2 runs in pre-commit (`.markdownlint-cli2.yaml`).
- `links` runs lychee offline (internal links and anchors, `lychee.toml`); `links.yml` checks external URLs weekly as a heads-up, not a merge gate. Both pin `lycheeVersion` next to the action SHA; bump together.
- `scripts/checks/docs_anchors.py` checks `docs/<file>.md#<anchor>` pointers outside Markdown.

### Bruno smoke

Migrates, runs `seed_dev`, starts `runserver`, runs the `smoke` requests with the `seed` environment ([development.md#bruno](development.md#bruno)). No email, so no Mailpit.

## Mutation testing

`mutmut.yml`: `workflow_dispatch` only, gates nothing, lists survivors in the log; same services as `test`, 120-minute limit. Reading results: [development.md#mutation-testing](development.md#mutation-testing).

## Required checks

Mark as required for `main` (classic rule under Settings → Branches, or a ruleset under Settings → Rules; private repositories need a paid plan): `secrets`, `lint`, `links`, `api-contract`, `test`, `docker`, `compose-smoke`, `bruno` (`ci.yml`) and `audit` (`audit.yml`). A check appears only after it has run once.

- Bind each check to the GitHub Actions app (ID 15368). "Require branches to be up to date" off (`strict: false`).
- No required reviews (a single maintainer cannot approve their own PR).
- Admins can bypass (`enforce_admins: false`) for emergencies.
- Force pushes and deletion of `main` stay blocked.
- `audit` never leaves the list: a known vulnerability blocks merges until the pin is bumped or the advisory is ignored by ID ([Audit](#audit)).
- Renaming a job renames its check: update the rule in the same PR.

As a repository admin (`PUT` replaces the whole rule):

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

Read back with `gh api repos/<owner>/<repo>/branches/main/protection`. A ruleset: target the default branch, the nine checks with up-to-date off, keep "Restrict deletions" and "Block force pushes", no PR rule, Repository admin on the bypass list.

## Audit

`audit.yml` runs on PRs, pushes to `main` and every Monday. `uv export` reads `uv.lock` (all extras and groups) with hashes; pip-audit is the `audit` group, run isolated (`uv run --isolated --only-group audit`) so it is locked, bumped by Dependabot and audited itself. Locally:

```bash
uv export --locked --no-emit-project --all-extras --all-groups --format requirements.txt -o /tmp/requirements.txt
uv run --isolated --locked --only-group audit pip-audit --strict --disable-pip -r /tmp/requirements.txt
```

An advisory that does not apply: add `--ignore-vuln <ID>` to the command in `audit.yml` with a comment saying why and an expiry date. Never skip or delete the job, never drop it from the [required checks](#required-checks).

## Dependabot

- Weekly per ecosystem, ≤5 open PRs, 7-day cooldown (`.github/dependabot.yml`; security updates skip both). Manual upgrades may take the latest release at once.
- Composite actions under `.github/actions/` need their own entry. The Python image gets patches only. PostgreSQL and Valkey majors are ignored (PostgreSQL needs a [dump and restore](deploy.md#postgresql-major-upgrade); a newer Valkey may write files the old one refuses).
- What Dependabot skips (tool pins, workflow service images, Python minors, majors, EOL dates): the [maintain-django-template](../.agents/skills/maintain-django-template/SKILL.md) skill.

## Tool pins

Bumped by hand, together; `scripts/checks/pins_agree.py` fails while copies differ or one goes missing:

- uv: `.github/actions/setup-python-env`, both Dockerfiles' `COPY --from` (tag + digest, from `docker buildx imagetools inspect ghcr.io/astral-sh/uv:<version>`), the uv pre-commit hook.
- gitleaks: pre-commit hook; version and checksum in `ci.yml`.
- oasdiff: version and checksum in `ci.yml`; [api.md#breaking-changes](api.md#breaking-changes).
- pre-commit: `uvx pre-commit@<version>` in `ci.yml`; [development.md#pre-commit](development.md#pre-commit). It stays a uv tool because its hooks run on the host.
- lychee: `lycheeVersion` + action SHA in `ci.yml` and `links.yml`.
- Bruno CLI: `ci.yml`; [development.md#bruno](development.md#bruno).
- Graphify: [development.md#graphify](development.md#graphify) and `.agents/skills/graphify/SKILL.md`.

Dependabot bumps ruff and django-upgrade twice (pre-commit hook PR and `dev` group PR); `pins_agree` fails on each until both land: merge them together.

## Image pins

Dependabot updates only each Dockerfile's first `FROM` ([deploy.md#image](deploy.md#image)) and moves compose images together (`docker-compose` group). It does not update workflow service images: when it bumps Postgres or Valkey, push the same tag and digest to `ci.yml` and `mutmut.yml` on its branch. `pins_agree` fails while any two references differ.

## ZAP

`zap.yml` runs `docker/zap/scan.sh` (production stack behind the nginx sample, [zap.md](zap.md)) on Wednesdays at 14:00 UTC and by hand, not on PRs (about half an hour). `contents: read`, token dropped. Fails on any alert [`.zap/rules.tsv`](../.zap/rules.tsv) does not document.
