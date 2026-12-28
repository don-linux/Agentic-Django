# Deploy

`docker/prod/compose.yaml`: Django (Gunicorn + WhiteNoise), a Celery worker, PostgreSQL and Valkey. TLS ends at the host proxy. Host checklist: [NEXT-STEPS.md](NEXT-STEPS.md).

## Start

```bash
cp docker/prod/.env.example docker/prod/.env && chmod 600 docker/prod/.env   # fill every change-me
sudo mkdir -p /srv/project-name/uploads/public && sudo chown -R 1000:1000 /srv/project-name/uploads
APP_RELEASE=$(git rev-parse --short HEAD) docker compose -f docker/prod/compose.yaml up -d --build
docker compose -f docker/prod/compose.yaml exec django python manage.py createsuperuser
```

`docker/prod/start.sh` runs `check --deploy`, checks the upload folders, [migrates](#migrate) and starts Gunicorn. Production refuses example secrets ([security.md#production-secrets](security.md#production-secrets)); prefer [secret files](security.md#secret-files) to plain variables. Mail must work before signup ([email.md](email.md)).

## Managed PostgreSQL or Valkey

Set `DATABASE_URL` or `VALKEY_URL`, and keep the bundled services off with `docker/prod/compose.override.yaml`:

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

- Paste the provider's URL, password included. Percent-encode reserved characters in the password, as the provider does.
- Over a public network, PostgreSQL needs `?sslmode=verify-full&sslrootcert=system` ([libpq SSL](https://www.postgresql.org/docs/current/libpq-ssl.html)) and Valkey `rediss://`. For a provider with its own CA, mount the CA file and give its path as `sslrootcert`.
- Plain connections are accepted on a private network: an address that is not public, or a name without a dot or under `.internal`, `.flycast`, `.svc` or `.local`.
- A certificate that cannot be verified: use `?sslmode=require` and silence `core.E002`, which silences it for every connection ([security.md#deploy-checks](security.md#deploy-checks)).
- A server with only database 0, such as Upstash: `VALKEY_CACHE_DB=0` and `VALKEY_BROKER_DB=0`.
- Keep `POSTGRES_PASSWORD` and `VALKEY_PASSWORD` set; Compose still reads them.

### PgBouncer

In transaction mode: `POSTGRES_DISABLE_SERVER_SIDE_CURSORS=True`, set the `*_TIMEOUT_MS` variables to `0` and put the timeouts on the role (`ALTER ROLE app SET statement_timeout = '30s'`) ([Django: transaction pooling](https://docs.djangoproject.com/en/stable/ref/databases/#transaction-pooling-and-server-side-cursors)).

## Image

- One image runs web and worker; `APP_RELEASE` stamps the commit.
- Base image pinned by tag and digest ([ci.md#image-pins](ci.md#image-pins)). Use `build --no-cache` on a server to pick up Debian security updates.
- `.dockerignore` allows only what production runs; a new top-level path goes there and in the Dockerfile. The CI `docker` job fails when `/app` holds anything else.

### Image build cache

Layers go from least to most often changed: dependencies, `.venv`, code, `collectstatic`, `docker/prod/` ([uv in Docker](https://docs.astral.sh/uv/guides/integration/docker/#intermediate-layers)).

## Migrate

Migrations run on every start unless `DJANGO_MIGRATE_ON_START=false`. With several replicas, set it to `false` and migrate once per deploy:

```bash
APP_RELEASE=$(git rev-parse --short HEAD) docker compose -f docker/prod/compose.yaml build
docker compose -f docker/prod/compose.yaml run --rm django sh /app/docker/prod/migrate.sh
docker compose -f docker/prod/compose.yaml up -d
```

The old release keeps serving during a migration: add columns nullable or with `db_default`, build indexes with `AddIndexConcurrently`, drop or rename only in a later release ([ci.md#migration-lint](ci.md#migration-lint)).

## PostgreSQL major upgrade

Dump on the old major, restore on the new one ([PostgreSQL: upgrading](https://www.postgresql.org/docs/current/upgrading.html)):

```bash
docker compose -f docker/prod/compose.yaml stop django celery_worker celery_beat
umask 077
docker compose -f docker/prod/compose.yaml exec -T postgres_db pg_dump -U django -Fc project_db > /var/backups/project_db-before-upgrade.dump
docker compose -f docker/prod/compose.yaml stop postgres_db
# check out the release with the new major, then move the old cluster aside:
docker compose -f docker/prod/compose.yaml run --rm --no-deps --user root --cap-add DAC_OVERRIDE --cap-add FOWNER --entrypoint mv postgres_db /var/lib/postgresql/18/docker /var/lib/postgresql/18/pre-upgrade
docker compose -f docker/prod/compose.yaml up -d --wait postgres_db
docker compose -f docker/prod/compose.yaml exec -T postgres_db pg_restore -U django -d project_db --exit-on-error < /var/backups/project_db-before-upgrade.dump
docker compose -f docker/prod/compose.yaml up -d --build
```

Delete the dump once the new major is proven: it holds password hashes and sessions.

## Gunicorn

Options in `docker/prod/gunicorn.conf.py`. `graceful_timeout` stays below the 30 s `stop_grace_period`; `timeout` is a heartbeat, not a request limit.

## Proxy

- Gunicorn binds `127.0.0.1` (`DOCKER_PROD_DJANGO_BIND`). **Never** `0.0.0.0`: Django trusts `X-Forwarded-Proto` and `X-Forwarded-For` from whoever connects.
- The proxy sends `X-Forwarded-Proto: https` and `X-Forwarded-For`; `DJANGO_TRUSTED_PROXY_COUNT` is the number of proxies.
- It serves `/media/` from the uploads `public` folder and routes only while `/health/` answers 200 (`/health/live/` for restart probes).
- nginx sample: [NEXT-STEPS.md#nginx](NEXT-STEPS.md#nginx).

## Capacity

Size the containers from the server's RAM:

- Django: `workers × 90 MB + workers × threads × DJANGO_ARGON2_MEMORY_COST_KIB`. Defaults (3 × 3, 100 MiB) need about 1.2 GB. On a 1–2 GB VPS set `DJANGO_ARGON2_MEMORY_COST_KIB=19456` and `DJANGO_ARGON2_PARALLELISM=1` ([OWASP password storage](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html#argon2id)).
- Worker: `CELERY_WORKER_CONCURRENCY × 195 MB`. Valkey: twice `VALKEY_MAXMEMORY`. PostgreSQL: shared buffers plus 256 MB.
- Connections: `workers × threads + CELERY_WORKER_CONCURRENCY` stays below `max_connections` (100).
- Host: `vm.overcommit_memory = 1`, or Valkey's background save can fail.
