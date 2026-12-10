# Deploy

Running `docker/prod/compose.yaml`. Topology: [ARCHITECTURE.md#deployment](ARCHITECTURE.md#deployment). Host checklist: [NEXT-STEPS.md](NEXT-STEPS.md).

## Start

Django (Gunicorn + WhiteNoise), a Celery worker, PostgreSQL and Valkey; TLS stays outside ([TLS](#tls)). First deploy, from the repository root:

```bash
cp docker/prod/.env.example docker/prod/.env   # then fill it (Env)
sudo mkdir -p /srv/project-name/uploads/public && sudo chown -R 1000:1000 /srv/project-name/uploads
APP_RELEASE=$(git rev-parse --short HEAD) docker compose -f docker/prod/compose.yaml up -d --build
docker compose -f docker/prod/compose.yaml exec django python manage.py createsuperuser
```

- `docker/prod/start.sh`: exits unless `DJANGO_SETTINGS_MODULE=config.settings.production`, runs `check --deploy --fail-level ERROR` (ERROR, so a warning cannot crash-loop), checks the upload folders are writable, migrates unless told not to ([Migrate](#migrate)), starts Gunicorn.
- `docker/prod/start-worker.sh`: the same checks, no migrations, starts the worker.

## Env

- Copy `docker/prod/.env.example` to `docker/prod/.env`, replace every `change-me`, the domain and SMTP values; production refuses example secrets ([security.md#production-secrets](security.md#production-secrets)). `chmod 600 docker/prod/.env`.
- Compose passes values as environment variables (visible to `docker inspect`); prefer [secret files](security.md#secret-files).
- Mail must work before signup: production requires real `DJANGO_MAILER_HOST`, `DJANGO_DEFAULT_FROM_EMAIL`, `FRONTEND_URL` ([email.md](email.md)). Test:

```bash
docker compose -f docker/prod/compose.yaml exec django python manage.py sendtestemail you@example.com
```

## Managed PostgreSQL or Valkey

Set `DATABASE_URL` or `VALKEY_URL` ([environment/production.md](environment/production.md)) and add `docker/prod/compose.override.yaml` so the bundled services never start (Compose ≥ 2.24 for `!reset`/`!override`):

```yaml
services:
  postgres_db:
    profiles: [bundled]
  valkey:
    profiles: [bundled]
  django:
    depends_on: !reset []
  celery_worker:
    depends_on: !override
      django:
        condition: service_healthy
  celery_beat:
    depends_on: !override
      django:
        condition: service_healthy
```

- Drop the lines of a service that stays bundled. Keep `POSTGRES_DB`, `POSTGRES_USER`, a strong `POSTGRES_PASSWORD` and `VALKEY_PASSWORD` set (Compose still reads them; Django reads a managed Valkey's password from `VALKEY_PASSWORD`). Check with `docker compose -f docker/prod/compose.yaml -f docker/prod/compose.override.yaml config --services`.
- PostgreSQL over a network: `?sslmode=verify-full` (+ `&sslrootcert=system` for a public CA, or a mounted CA file). Weaker modes are refused ([libpq SSL](https://www.postgresql.org/docs/current/libpq-ssl.html#LIBPQ-SSL-PROTECTION)).
- Plain connections are accepted only on the private network: a dotless host (Compose service), `host.docker.internal`, a Unix socket, or a non-global address (`is_on_a_private_network` in `config/settings/guards.py`; [ASVS 12.3.1](https://github.com/OWASP/ASVS/blob/v5.0.0/5.0/en/0x21-V12-Secure-Communication.md)). A VPC name with dots needs `verify-full` too.
- Valkey: `rediss://` with `ssl_cert_reqs=required` ([security.md#valkey-access](security.md#valkey-access)); `redis://` off the private network is refused.

### PgBouncer

In transaction mode:

- `POSTGRES_DISABLE_SERVER_SIDE_CURSORS=True` ([Django docs](https://docs.djangoproject.com/en/6.1/ref/databases/#transaction-pooling-and-server-side-cursors)).
- PgBouncer refuses the `options` startup parameter ([docs](https://www.pgbouncer.org/config.html#ignore_startup_parameters)): set `POSTGRES_STATEMENT_TIMEOUT_MS`, `POSTGRES_LOCK_TIMEOUT_MS`, `POSTGRES_IDLE_IN_TRANSACTION_TIMEOUT_MS`, `DJANGO_MIGRATE_LOCK_TIMEOUT_MS` and both `CELERY_POSTGRES_*_TIMEOUT_MS` to `0`, then `ALTER ROLE app SET statement_timeout = '30s'; ALTER ROLE app SET idle_in_transaction_session_timeout = '60s';`. Give the worker and `migrate` their own role for longer limits.
- Leave `OPTIONS["prepare_threshold"]` unset ([Django docs](https://docs.djangoproject.com/en/6.1/ref/databases/#server-side-parameters-binding)).

## Uploads

`DOCKER_PROD_DJANGO_UPLOADS_PATH` is required (e.g. `/srv/project-name/uploads`) with a `public` folder, owned by uid 1000 ([Start](#start)); the proxy serves `public` ([Proxy](#proxy)). Checklist: [NEXT-STEPS.md#the-uploads-folder](NEXT-STEPS.md#the-uploads-folder).

## Image

One image runs web and worker; its name has no release tag so `run` and `up` find what `build` made. `APP_RELEASE` stamps the commit (default `dev`). Signed published images: [supply-chain.md#publishing](supply-chain.md#publishing).

- Both stages share one `FROM ... AS base`, pinned by tag and digest (Dependabot updates only the first `FROM`, [ci.md#image-pins](ci.md#image-pins)).
- Installs Debian security updates and removes pip. A cached build keeps the updates of the build that first ran `apt-get upgrade`: on a server use `build --no-cache` to pick up new ones; CI rebuilds `runtime` every run ([ci.md#docker-smoke](ci.md#docker-smoke)).
- `collectstatic` runs at build with throwaway values that must still pass the production guards.
- `.dockerignore` denies everything except what production runs (`apps/`, `config/`, `core/`, `templates/`, `docker/prod/`, `manage.py`, `pyproject.toml`, `uv.lock`); a new top-level path must be listed there and copied in the Dockerfile. The `docker` CI job fails when `/app` holds anything else.

### Image build cache

Layers go from least to most frequently changed ([Docker: cache](https://docs.docker.com/build/cache/optimize/), [uv in Docker](https://docs.astral.sh/uv/guides/integration/docker/#intermediate-layers)): dependencies (`uv sync --locked --no-dev --no-install-project` with a cache mount) → `.venv` → code by folder → `collectstatic` → `docker/prod/` → release metadata. `scripts/checks/dockerfile_cache_order.py` enforces it. CI exports only the `builder` stage to the Actions cache ([ci.md#docker-smoke](ci.md#docker-smoke)).

## Migrate

`docker/prod/migrate.sh` runs on every start unless `DJANGO_MIGRATE_ON_START=false`; set that with several replicas and migrate once per deploy:

```sh
docker compose -f docker/prod/compose.yaml run --rm django sh /app/docker/prod/migrate.sh
```

- No statement timeout, but a lock timeout (`DJANGO_MIGRATE_LOCK_TIMEOUT_MS`).
- The previous release keeps serving during a migration: add columns nullable or with `db_default`, build indexes with `AddIndexConcurrently` (`atomic = False`), drop or rename only in a later release. CI's [migration lint](ci.md#migration-lint) checks this.

With the new image:

```bash
APP_RELEASE=$(git rev-parse --short HEAD) docker compose -f docker/prod/compose.yaml build
docker compose -f docker/prod/compose.yaml run --rm django sh /app/docker/prod/migrate.sh
docker compose -f docker/prod/compose.yaml up -d
```

## PostgreSQL major upgrade

A new major cannot read the old data files and refuses to start while an older cluster is on the volume ("there appears to be PostgreSQL data in"). Dump and restore, keeping the old cluster until the new one proves itself. On the release that still pins the old major:

```bash
docker compose -f docker/prod/compose.yaml stop django celery_worker celery_beat
umask 077   # the dump holds every password hash and session key
docker compose -f docker/prod/compose.yaml exec -T postgres_db pg_dump -U django -Fc project_db > /var/backups/project_db-before-upgrade.dump
docker compose -f docker/prod/compose.yaml stop postgres_db
```

Then, on the release with the new major, set the old cluster aside and restore:

```bash
docker compose -f docker/prod/compose.yaml run --rm --no-deps --user root --cap-add DAC_OVERRIDE --cap-add FOWNER --entrypoint mv postgres_db /var/lib/postgresql/18/docker /var/lib/postgresql/18/pre-upgrade
docker compose -f docker/prod/compose.yaml up -d --wait postgres_db
docker compose -f docker/prod/compose.yaml exec -T postgres_db pg_restore -U django -d project_db --exit-on-error < /var/backups/project_db-before-upgrade.dump
APP_RELEASE=$(git rev-parse --short HEAD) docker compose -f docker/prod/compose.yaml build
docker compose -f docker/prod/compose.yaml up -d
```

- `18` is the old major; `django`/`project_db` are `POSTGRES_USER`/`POSTGRES_DB`. `--exit-on-error` means a finished restore is complete.
- Roll back: stop, check out the previous release, `mv /var/lib/postgresql/18/pre-upgrade /var/lib/postgresql/18/docker` in the same `run` form, `up -d` (remove `/var/lib/postgresql/19` before retrying).
- Later, free space: the same `run` form with `--entrypoint rm postgres_db -rf /var/lib/postgresql/18`. (Root with two capabilities because `postgres_db` has none and older volumes are root-owned.)
- The dump holds session rows and password hashes: delete it once the new major is proven (the [daily cleanup](NEXT-STEPS.md#backups) removes it after 30 days).
- Too large to dump within the downtime: [Upgrading a PostgreSQL Cluster](https://www.postgresql.org/docs/current/upgrading.html).
- Dev data is disposable: `docker compose -f docker/dev/compose.yaml down -v`, then `seed_dev`.

## Gunicorn

All options are in `docker/prod/gunicorn.conf.py`. Operator-relevant:

- `graceful_timeout` must stay below `stop_grace_period` (30 s in `docker/prod/compose.yaml`).
- `timeout` is a heartbeat, not a per-request limit; PostgreSQL's statement timeout bounds queries.
- Access log: client from `X-Forwarded-For` (whole chain, forgeable entries included), request id, probes left out. With `DJANGO_LOG_FORMAT=json` (production default) every gunicorn line is JSON (`core.logging.AccessJsonFormatter`); `start.sh`'s `check --deploy` and `migrate` output before startup stays plain text.

## Proxy

Gunicorn must only be reachable through the host proxy: production trusts `X-Forwarded-Proto` and the last `DJANGO_TRUSTED_PROXY_COUNT` `X-Forwarded-For` hops from whoever connects. Compose binds `127.0.0.1` (`DOCKER_PROD_DJANGO_BIND`); **never** `0.0.0.0` or a public address (a direct client could fake HTTPS, spoof its IP past throttles and lockouts, and skip the body limit).

The proxy must send `X-Forwarded-Proto: https` (else a redirect loop) and `X-Forwarded-For` (`DJANGO_TRUSTED_PROXY_COUNT` = number of appending proxies), serve `/media/` from `<DOCKER_PROD_DJANGO_UPLOADS_PATH>/public`, and gate traffic on `/health/` ([Health](#health)). nginx config: [NEXT-STEPS.md#nginx](NEXT-STEPS.md#nginx).

## TLS

TLS ends at the host proxy; the stack speaks plain HTTP on `127.0.0.1:8000`. With OpenSSL ≥ 3.5 the nginx sample negotiates `X25519MLKEM768`; do not pin `ssl_ecdh_curve`. Managed PostgreSQL needs `ssl_groups` on its side ([cookbook/post-quantum.md](cookbook/post-quantum.md#tls-on-the-host)).

## Worker

On by default (a task enqueued with no worker would wait silently). A project without tasks may stop it; periodic tasks need the `beat` profile ([tasks.md](tasks.md)):

```bash
docker compose -f docker/prod/compose.yaml up -d --scale celery_worker=0   # without the worker
docker compose -f docker/prod/compose.yaml --profile beat up -d            # worker and beat
```

## Health

The proxy requests `http://127.0.0.1:8000/health/` (DB + Valkey) and sends traffic only on 200; `/health/live/` is for restart probes. Docker marks the container unhealthy but does not restart Django, which recovers in place. Design: [ARCHITECTURE.md#deployment](ARCHITECTURE.md#deployment).

## Capacity

Size containers from the server's RAM before going live:

- **Django:** `workers × ~90 MB` + `workers × threads × DJANGO_ARGON2_MEMORY_COST_KIB` (login-burst peak). Defaults (3×3, 100 MiB) ≈ 1.2 GB. On a 1–2 GB VPS: `DJANGO_ARGON2_MEMORY_COST_KIB=19456` and `DJANGO_ARGON2_PARALLELISM=1` (OWASP minimum; lower is refused), or fewer threads (`DOCKER_PROD_DJANGO_GUNICORN_THREADS`). Keep `DOCKER_PROD_DJANGO_MEM_LIMIT` (1536m) above the peak; the 256 MB `/tmp` tmpfs counts toward it.
- **Worker:** `CELERY_WORKER_CONCURRENCY × CELERY_WORKER_MAX_MEMORY_PER_CHILD` (2 × ~195 MB) + parent; limit `DOCKER_PROD_CELERY_WORKER_MEM_LIMIT` (768m) ([tasks.md](tasks.md#the-worker-in-production)).
- **Valkey:** 2 × `VALKEY_MAXMEMORY` (AOF rewrite forks); limit `DOCKER_PROD_VALKEY_MEM_LIMIT` (512m). At the cap it evicts cache, keeps the queue; a full queue refuses new tasks (logged).
- **PostgreSQL:** `POSTGRES_SHARED_BUFFERS` (128 MB) + `/dev/shm` (≤ 256 MB) + `POSTGRES_WORK_MEM` per sort/hash; limit `DOCKER_PROD_POSTGRES_MEM_LIMIT` (1g); raise it with shared buffers.
- **Total** ≈ 1.2 + 0.5 + 0.5 GB + PostgreSQL (≤ 1 GB) with defaults.
- **Connections:** `workers × threads × replicas + CELERY_WORKER_CONCURRENCY` + margin < `max_connections` (100). Valkey needs no tuning.
- **Workers/threads:** start at `2 × vCPU + 1` workers (RAM permitting), 2–4 threads. With `--preload`, no module may touch the cache or enqueue at import (the connection would be shared across forks).
- **Host kernel:** `vm.overcommit_memory = 1` in `/etc/sysctl.conf` (`sudo sysctl vm.overcommit_memory=1`), or Valkey's AOF fork can fail.
- Changing Argon2 cost needs a restart; old hashes still verify and are rehashed on next login.
