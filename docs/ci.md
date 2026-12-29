# CI

GitHub Actions. Run the same checks locally with `scripts/check.sh` ([development.md#checks](development.md#checks)).

## Workflows

[`ci.yml`](../.github/workflows/ci.yml) runs on pull requests and pushes to `main`:

| Job | What it does |
| --- | --- |
| `secrets` | gitleaks over the whole history (`.gitleaks.toml` allows only the known placeholders) |
| `lint` | pre-commit (including zizmor and markdownlint), then `scripts/check.sh lint` |
| `api-contract` | pull requests only: oasdiff against the base commit ([api.md#breaking-changes](api.md#breaking-changes)) |
| `test` | `scripts/check.sh test` on PostgreSQL and Valkey services |
| `docker` | Compose validation, image build, Trivy scan, SBOM, `check --deploy`, startup smoke |

Also: [`audit.yml`](../.github/workflows/audit.yml) ([Audit](#audit)) and [`publish.yml`](../.github/workflows/publish.yml), which does nothing until you set `PUBLISH_IMAGE` ([supply-chain.md#publishing](supply-chain.md#publishing)).

### Migration lint

`lintmigrations --warnings-as-errors` ([django-migration-linter](https://github.com/3YOURMIND/django-migration-linter)) runs in `scripts/check.sh test`.

- A step that breaks the running release, such as adding a `NOT NULL` column or renaming one: split it ([deploy.md#migrate](deploy.md#migrate)).
- The last step of a split change, such as `SET NOT NULL` or dropping a column no release reads: the linter refuses it however late it ships. Add the migration's name to `ignore_name` in `config/settings/test.py`, with the release that made it safe.
- A foreign key on a table with rows: `db_index=False`, then the index with `AddIndexConcurrently`.
- Never import the linter's `IgnoreMigration`: production does not install the package.

### Docker compose validation

Both Compose files must parse with the example env files alone. CI unsets its own `POSTGRES_*` first, because Compose prefers shell values.

### Docker smoke

- Trivy fails on a fixed HIGH or CRITICAL vulnerability: bump the base image digest or the package.
- A failed login must answer 400 and leave allauth's counters in Valkey.
- The worker answers a ping and logs a task.

## Required checks

Mark `secrets`, `lint`, `api-contract`, `test`, `docker` and `audit` as required for `main` ([GitHub: protected branches](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches)). A check appears only after it has run once; renaming a job renames its check.

```bash
gh api -X PUT repos/<owner>/<repo>/branches/main/protection --input - <<'EOF'
{
  "required_status_checks": {
    "strict": false,
    "checks": [
      {"context": "secrets", "app_id": 15368},
      {"context": "lint", "app_id": 15368},
      {"context": "api-contract", "app_id": 15368},
      {"context": "test", "app_id": 15368},
      {"context": "docker", "app_id": 15368},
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

## Audit

pip-audit checks `uv.lock` on pull requests and pushes to `main`. Locally:

```bash
uv export --locked --no-emit-project --all-extras --all-groups --format requirements.txt -o /tmp/requirements.txt
uv run --isolated --locked --only-group audit pip-audit --strict --disable-pip -r /tmp/requirements.txt
```

An advisory that does not apply: `--ignore-vuln <ID>` in `audit.yml`, with a comment and an expiry date. Turn on [Dependabot alerts](https://docs.github.com/en/code-security/dependabot/dependabot-alerts/configuring-dependabot-alerts) for advisories published between pushes.

## Dependabot

Weekly per ecosystem with a 7-day cooldown (`.github/dependabot.yml`). PostgreSQL and Valkey majors are ignored: PostgreSQL needs a [dump and restore](deploy.md#postgresql-major-upgrade).

## Tool pins

Bump by hand: uv (`.github/actions/setup-python-env`, both Dockerfiles, the pre-commit hook), gitleaks and oasdiff (version and checksum in `ci.yml`), and pre-commit (`uvx pre-commit@<version>` in `ci.yml`). The [maintain-django-template](../.agents/skills/maintain-django-template/SKILL.md) skill lists them.

## Image pins

Dependabot updates each Dockerfile's first `FROM` and the Compose images, not workflow service images: copy a Postgres or Valkey bump into `ci.yml` on the same branch.
