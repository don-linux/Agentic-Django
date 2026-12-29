---
name: maintain-django-template
description: Audit this repository for outdated Python dependencies, Docker images, pre-commit hooks, GitHub Actions, hand-pinned tools and end-of-life dates, then propose a tiered upgrade plan (security, patch, minor, major). Read-only until the user approves; then one commit per upgrade with scripts/check.sh green. Use when the repository has not been updated for a while, or when the user asks what can be updated, to bump dependencies, images, hooks or actions, or to check end-of-life dates.
---

# Maintain the template

Dependabot proposes part of this weekly ([docs/ci.md#dependabot](../../../docs/ci.md#dependabot)). This skill covers what it skips: hand-pinned tools, CI service images, Python minors, PostgreSQL and Valkey majors, and end-of-life dates.

## Rules

- **Read-only until approved.** Scratch files go in `mktemp -d`. No `uv lock` without `--dry-run`, no `uv sync`, no `pre-commit autoupdate` on the repository's config.
- **Primary sources, read now.** Every version comes from the registry or release page in this session; read changelogs and upgrade notes (Context7 `query-docs` when available) and cite them.
- **Never downgrade.** `pre-commit autoupdate` can propose a tag older than the pin.
- **Nothing gets weaker.** `audit` stays required; coverage floor, `filterwarnings = ["error"]` and pytest `strict` stay; no `.gitignore`/`.dockerignore` secret pattern is removed.
- **Pins move together.** Bump each group below in one commit; `rg -n -F '<old version>' .` must find nothing afterwards.
- **Decisions hold.** Read [docs/DECISIONS.md](../../../docs/DECISIONS.md); an upgrade that would undo one says so in the plan.

## 1. Starting point

```bash
git status --short                   # must print nothing
git log -1 --format='%h %cs %s'
gh pr list --app dependabot --state open
gh run list --workflow audit.yml --limit 3
scratch="$(mktemp -d)"
uv_pin="$(sed -n 's/^ *version: "\([0-9.]*\)"$/\1/p' .github/actions/setup-python-env/action.yml)"
ci_uv() { uvx "uv@${uv_pin}" "$@"; }
```

Open Dependabot pull requests go in the plan instead of being redone.

## 2. Audit

### Python packages

```bash
ci_uv lock --upgrade --dry-run
ci_uv tree --outdated --depth 1 --all-groups --locked
ci_uv export --locked --no-emit-project --all-extras --all-groups --format requirements.txt --quiet -o "$scratch/requirements.txt"
ci_uv run --isolated --locked --only-group audit pip-audit --strict --disable-pip -r "$scratch/requirements.txt"
```

Move together: `django-stubs` and `django-stubs-ext` with Django; `celery-types` and `kombu` with Celery; `pydantic` within django-ninja's range, `pydantic-settings` with it. A Django feature release also moves django-upgrade `--target-version` (`.pre-commit-config.yaml`) and the `/en/X.Y/` doc links. A new mypy, ruff, hypothesis or schemathesis may report new problems: fix them, or scope a suppression and record it in [docs/typing.md#permanent](../../../docs/typing.md#permanent).

### Docker images

```bash
rg -n --no-heading -e '\S+@sha256:' docker .github scripts
docker buildx imagetools inspect postgres:19.0-alpine3.24   # current digest of a tag
```

- `postgres` and `valkey/valkey`: same tag and digest in both Compose files and every `ci.yml` service. A major is its own tier ([docs/deploy.md#postgresql-major-upgrade](../../../docs/deploy.md#postgresql-major-upgrade)).
- `python`: a minor is a Python upgrade (below).

### Tools pinned by hand

| Tool | Where |
| --- | --- |
| uv | `.github/actions/setup-python-env/action.yml`, `FROM` in both Dockerfiles, the `uv-pre-commit` hook |
| Python (patch) | `.github/actions/setup-python-env/action.yml`, `FROM` in both Dockerfiles |
| gitleaks | the pre-commit hook, `GITLEAKS_VERSION` and `GITLEAKS_SHA256` in `ci.yml` |
| oasdiff | `OASDIFF_VERSION` and `OASDIFF_SHA256` in `ci.yml`; ids in `.github/oasdiff-levels.txt` must still exist |
| pre-commit | `uvx pre-commit@<version>` in `ci.yml`, `docs/development.md#pre-commit` |
| nginx | tag and digest in `scripts/smoke-production.sh` |
| cosign | `cosign-release` in `publish.yml` |

```bash
latest() { curl -fsSL "https://api.github.com/repos/$1/releases/latest" | jq -r .tag_name; }
latest astral-sh/uv; latest gitleaks/gitleaks; latest oasdiff/oasdiff
```

### pre-commit hooks

```bash
cp .pre-commit-config.yaml "$scratch/"
pre-commit autoupdate --config "$scratch/.pre-commit-config.yaml"
diff -u .pre-commit-config.yaml "$scratch/.pre-commit-config.yaml" || true
```

ruff is also in the `dev` group: keep both copies equal.

### GitHub Actions

```bash
rg -o --no-filename -r '$1 $2' 'uses: ([\w.-]+/[\w.-]+)@[0-9a-f]{40} # (v\S+)' .github | sort -u \
  | while read -r repo pinned; do echo "$repo $pinned -> $(latest "$repo")"; done
git ls-remote --tags https://github.com/actions/checkout 'v7.0.1' 'v7.0.1^{}'   # SHA of a tag
```

zizmor refuses any action not pinned to a SHA.

### End of life

```bash
for product in python django postgresql valkey; do
  curl -fsSL "https://endoflife.date/api/v1/products/$product/" | jq -r --arg p "$product" \
    '.result.releases[:3][] | "\($p) \(.name): latest \(.latest.name // "-"), EOL \(.eolFrom // "-")"'
done
```

Flag anything reaching end of life within 6 months.

## 3. Report and stop

| Tier | Component | From → to | Files | Notes (changelog, EOL, migration) | Risk |
| --- | --- | --- | --- | --- | --- |

- **Tier 0, security**: pip-audit or Trivy findings, Django or allauth security releases.
- **Tier 1, patch**: same-line patches, transitive updates, new digests of the same tag.
- **Tier 2, minor**: no breaking change for what the template uses.
- **Tier 3, major or breaking**: each with what breaks, the steps and the rollback.

Wait for approval.

## 4. Apply

1. Branch `chore/maintenance-<yyyy-mm>` from `main`.
2. One commit per upgrade or group, in tier order: `chore(deps): bump django from 6.1.3 to 6.1.4`.
3. Python packages: edit the `==` pin, `uv lock`, then rebuild: `docker compose -f docker/dev/compose.yaml up -d --build`.
4. After each commit:

   ```bash
   scripts/check.sh
   python manage.py export_openapi_schema --settings config.settings.test --api config.api.api --indent 2 > docs/openapi.json
   git diff --exit-code docs/openapi.json
   ```

5. After a django-stubs, django-ninja or django-allauth bump, walk [docs/typing.md#upstream-workarounds](../../../docs/typing.md#upstream-workarounds): apply each tracked fix that ships in that release, and rerun the [Django Ninja mechanisms](../../../docs/typing.md#django-ninja-mechanisms) tests.
6. A schema diff after a django-ninja, pydantic or allauth bump is an API change: commit it with the upgrade and report it. A failure under `tests/http/` is a contract change: report it, never edit the assertion.
7. A deprecation warning fails the suite: fix the call.
8. After Django, django-ninja, allauth or image bumps, run the [Bruno collection](../../../bruno/README.md) by hand.
9. Push, wait for every CI job, and report per commit: component, from → to, what you read, what else changed.

### Python minor release

One commit: `.python-version`, `requires-python` and classifier, ruff `target-version`, mypy `python_version`, `.github/actions/setup-python-env/action.yml`, both Dockerfiles' `FROM`, and docs naming the version (`rg -n '3\.14' .`). Check wheels first.

### PostgreSQL or Valkey major

The plan covers dump and restore for existing deployments and a test run against the new image. Never in a patch tier.
