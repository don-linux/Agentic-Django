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
| `cookbook` | the [recipes](#cookbook), pasted into a copy of the template |
| `docker` | Compose validation, image build, Trivy scan, then `scripts/smoke-production.sh` |

Also: [`audit.yml`](../.github/workflows/audit.yml) ([Audit](#audit)) and [`publish.yml`](../.github/workflows/publish.yml), which does nothing until you set `PUBLISH_IMAGE` ([supply-chain.md#publishing](supply-chain.md#publishing)).

### Migration lint

`lintmigrations --warnings-as-errors` ([django-migration-linter](https://github.com/3YOURMIND/django-migration-linter)) runs in `scripts/check.sh test`.

- A step that breaks the running release, such as adding a `NOT NULL` column or renaming one: split it ([deploy.md#migrate](deploy.md#migrate)).
- The last step of a split change, such as `SET NOT NULL` or dropping a column no release reads: the linter refuses it however late it ships. Add the migration's name to `ignore_name` in `config/settings/test.py`, with the release that made it safe.
- A foreign key on a table with rows: `db_index=False`, then the index with `AddIndexConcurrently`.
- A unique constraint on a table with rows: writes wait while its index is built. On a small table, accept that and add the name to `ignore_name`. On a large one, `RunSQL` a `CREATE UNIQUE INDEX CONCURRENTLY` and then an `ALTER TABLE ... ADD CONSTRAINT ... UNIQUE USING INDEX` ([PostgreSQL](https://www.postgresql.org/docs/current/sql-altertable.html)), with Django's `AddConstraint` in the `state_operations` of a `SeparateDatabaseAndState`. The linter refuses this one too.
- `CREATE INDEX locks table` on a table that the same migration creates: the linter trips on the parentheses of a condition such as `~Q(ref="")`. Write `Q(ref__gt="")`.
- Never import the linter's `IgnoreMigration`: production does not install the package.

### Cookbook

`scripts/check.sh cookbook` reads the code from [docs/cookbook/](cookbook/README.md) and from the `add-model-endpoint` skill, pastes it all into one temporary copy of the template and runs `scripts/check.sh` there. It fails when a recipe no longer fits the template or another recipe: fix the `.md`, since the repository has no second copy. The packages that a recipe installs are the `cookbook` group of `pyproject.toml`, which Dependabot bumps.

The [personalize skill](../.agents/skills/personalize-django-template/SKILL.md) removes it from a new project, whose own code replaces the lines that the recipes edit.

### Docker

- Trivy fails on a fixed HIGH or CRITICAL vulnerability: bump the base image digest or the package.
- `scripts/smoke-production.sh` fills `docker/prod/.env.example`, starts `docker/prod/compose.yaml` with every profile and uses it as [deploy.md](deploy.md) says: the nginx sample, a failed login that Valkey counts, a task, a backup and its restore.

## Required checks

Mark `secrets`, `lint`, `api-contract`, `test`, `cookbook`, `docker` and `audit` as required for `main` ([GitHub: protected branches](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches)). A check appears only after it has run once; renaming a job renames its check. Until a client uses the API you may leave `api-contract` out: it fails on every breaking change.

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
      {"context": "cookbook", "app_id": 15368},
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

mypy has no pin of its own in `pyproject.toml`. `django-stubs[compatible-mypy]` brings one that its plugin supports, and `uv.lock` fixes the version. With a pin, Dependabot tried each new mypy and failed every week until django-stubs supported it. As an indirect dependency under [`allow`](https://docs.github.com/en/code-security/reference/supply-chain-security/dependabot-options-reference#allow--), it is skipped meanwhile, and then comes in the pull request of the group.

## Tool pins

Dependabot bumps uv and Python in the Dockerfiles: copy both to the other places on the same branch, so CI tests with the Python of the images. `core/tests/test_pins.py` fails until they match. CI's uv downloads that Python, so it has to be a uv that knows it. The rest is bumped by hand ([the list](../.agents/skills/maintain-django-template/SKILL.md#tools-pinned-by-hand)).

## Image pins

Dependabot updates the Dockerfiles and the Compose images, not workflow service images: copy a Postgres or Valkey bump into `ci.yml` on the same branch. `core/tests/test_pins.py` fails until every file has the same version.
