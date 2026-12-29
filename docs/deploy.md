# Deploy

`docker/prod/compose.yaml` runs Django (Gunicorn and WhiteNoise), a Celery worker, PostgreSQL and Valkey on one server, behind nginx on the host. `scripts/smoke-production.sh` proves it in CI: the stack, nginx, a login, a task, a backup and its restore.

The commands below run from the checkout, with this function in the shell. It stamps the commit on the image and the logs:

```bash
dc() { APP_RELEASE=$(git rev-parse --short HEAD) docker compose -f docker/prod/compose.yaml "$@"; }
```

## Start

```bash
cp docker/prod/.env.example docker/prod/.env && chmod 600 docker/prod/.env   # fill every value marked Required
sudo mkdir -p /srv/project-name/uploads/public && sudo chown -R 1000:1000 /srv/project-name/uploads
dc up -d --build --wait
dc exec django python manage.py createsuperuser
curl http://127.0.0.1:8000/health/
```

`docker/prod/start.sh` runs `check --deploy`, checks the uploads folder, [migrates](#migrate) and starts Gunicorn. Production refuses example secrets ([security.md#production-secrets](security.md#production-secrets)); prefer [secret files](security.md#secret-files) to plain variables. Mail must work before signup ([email.md](email.md)).

## Nginx

```bash
sudo apt install nginx certbot
sudo certbot certonly --webroot -w /var/www/html -d example.com --deploy-hook 'systemctl reload nginx'
sudo cp docker/prod/nginx.conf.example /etc/nginx/sites-available/project-name
sudo nano /etc/nginx/sites-available/project-name   # the values its first lines name; on Ubuntu 24.04, "http2" too
sudo ln -s ../sites-available/project-name /etc/nginx/sites-enabled/
sudo rm /etc/nginx/sites-enabled/default   # the sample has its own default server
sudo nginx -t && sudo systemctl reload nginx
```

- Debian and Ubuntu renew the certificate with `certbot.timer`. If the hook cannot reload nginx (its configuration has an error), certbot still reports success and does not try again: after repairing it, run `sudo systemctl reload nginx`, or nginx keeps the old certificate until it expires.
- For another name on the certificate, first add it to both `server_name` lines and reload nginx; then run the same `certbot` command with every name (`-d example.com -d www.example.com`).
- Gunicorn binds `127.0.0.1` (`DOCKER_PROD_DJANGO_BIND`). **Never** `0.0.0.0`: Django trusts `X-Forwarded-Proto` and `X-Forwarded-For` from whoever connects.
- `DJANGO_TRUSTED_PROXY_COUNT` is the number of proxies that append to `X-Forwarded-For`: 1 for this nginx, 2 with a CDN in front.
- The admin asks for no second factor, so the sample opens it to the addresses you list and to nobody else.
- Two limits per IP: 20 requests a second, and 30 a minute for a `POST` outside `/api/` (passwords, codes, the admin).
- A Next.js frontend on the same server: [clients.md#nextjs-in-production](clients.md#nextjs-in-production).
- Prefer a separate host (`media.example.com`) for uploads you do not trust.
- Raise `DJANGO_SECURE_HSTS_SECONDS` once HTTPS works on every host ([security.md#hsts](security.md#hsts)).

## Backups

`docker/prod/backup.sh` dumps the database and deletes dumps older than 30 days. As the user who runs Compose:

```bash
sudo install -d -m 700 -o "$USER" /var/backups/project-name
crontab -e
```

```text
30 3 * * * <path-to-checkout>/docker/prod/backup.sh /var/backups/project-name
```

- A server without mail drops cron's errors. Append a ping to a monitor that alerts when it does not arrive, such as [Healthchecks.io](https://healthchecks.io/docs/monitoring_cron_jobs/): `&& curl -fsS -m 10 --retry 5 <ping-url>`.
- Copy the dumps and the uploads folder, as root (private files are `0600`), to another machine: a backup on the same disk is lost with it.
- The dump leaves out the tables with session keys, which are sign-ins. Add any table of yours with a `session_key` column; `core/tests/test_backups.py` checks it.
- Thirty days matches the GDPR erasure deadline ([Article 12(3)](https://gdpr-info.eu/art-12-gdpr/)). Keep the public ids of the users you erase; after a restore, run `anonymize_user` again for those erased after the dump ([user-deletion.md#anonymize](user-deletion.md#anonymize)).
- Valkey needs no backup.

### Restore

Into a new database, next to the live one. Do it now and then to test a backup:

```bash
dc exec -T postgres_db sh -c 'createdb -U "$POSTGRES_USER" restored && pg_restore -U "$POSTGRES_USER" -d restored --exit-on-error' < /var/backups/project-name/2026-01-31-033000.dump
dc exec -T postgres_db sh -c 'psql -U "$POSTGRES_USER" -d restored -c "SELECT count(*), max(date_joined) FROM users_user"'
```

After a test, drop it with `dc exec -T postgres_db sh -c 'dropdb -U "$POSTGRES_USER" restored'`. To use it, swap the names; the old database stays as `before_restore` until you drop it the same way:

```bash
dc stop django celery_worker celery_beat
dc exec -T postgres_db sh -c 'psql -1 -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d postgres -c "ALTER DATABASE \"$POSTGRES_DB\" RENAME TO before_restore" -c "ALTER DATABASE restored RENAME TO \"$POSTGRES_DB\""'
dc exec -T valkey sh -c 'VALKEYCLI_AUTH="$VALKEY_PASSWORD" valkey-cli -n 0 FLUSHDB'   # cached values from before
dc up -d --wait
```

Everyone signs in again.

## Migrate

Migrations run on every start unless `DJANGO_MIGRATE_ON_START=false`. With several replicas, set it to `false` and migrate once per release, before its last command:

```bash
dc run --rm django sh /app/docker/prod/migrate.sh
```

The old release then keeps serving during a migration; when the container migrates as it starts, the site answers 503 until it ends. Either way a release meets the schema of another: add columns nullable or with `db_default`, build indexes with `AddIndexConcurrently`, drop or rename only in a later release ([ci.md#migration-lint](ci.md#migration-lint)).

## Release and roll back

```bash
git fetch
git checkout <commit>
dc build
dc run --rm --no-deps django python manage.py check --deploy --fail-level ERROR
docker/prod/backup.sh /var/backups/project-name
dc up -d --wait
```

- Until the last command the old release keeps serving: stop there if the check refuses the configuration, or the new container would restart forever.
- The one Django container restarts, so clients see a few seconds of 503. Avoiding that takes several replicas behind a load balancer.
- Roll back with the same commands and the previous commit. Leave the migrations applied: a release tolerates the next one's schema.

## Monitoring

`/health/` answers 503 when PostgreSQL or Valkey does not answer, and nginx hides it from outside. Ping a monitor from the server while it is well, and let the monitor alert when the pings stop:

```text
*/5 * * * * curl -fsS -m 10 -o /dev/null http://127.0.0.1:8000/health/ && curl -fsS -m 10 --retry 5 -o /dev/null <ping-url>
```

Errors go to Sentry ([security.md#error-tracking](security.md#error-tracking)), an unreachable Valkey among them.

## Managed PostgreSQL or Valkey

In `docker/prod/.env`, set `DATABASE_URL` or `VALKEY_URL`, empty the `POSTGRES_*` values or `VALKEY_PASSWORD`, and take that service out of `COMPOSE_PROFILES`.

- [Backups](#backups), restores and major upgrades of PostgreSQL are then the provider's: the commands of this page need the bundled one. With a managed Valkey, leave its `FLUSHDB` out of a restore and empty that database with the provider's console.
- Paste the provider's URL, password included. Percent-encode reserved characters in the password, as the provider does.
- Over a public network, PostgreSQL needs `?sslmode=verify-full&sslrootcert=system` ([libpq SSL](https://www.postgresql.org/docs/current/libpq-ssl.html)) and Valkey `rediss://`. For a provider with its own CA, mount the CA file and give its path as `sslrootcert`.
- Plain connections are accepted on a private network: an address that is not public, or a name without a dot or under `.internal`, `.flycast`, `.svc` or `.local`.
- A certificate that cannot be verified: use `?sslmode=require` and silence `core.E002`, which silences it for every connection ([security.md#deploy-checks](security.md#deploy-checks)).
- A server with only database 0, such as Upstash: `VALKEY_CACHE_DB=0` and `VALKEY_BROKER_DB=0`.

### PgBouncer

In transaction mode ([Django: transaction pooling](https://docs.djangoproject.com/en/stable/ref/databases/#transaction-pooling-and-server-side-cursors)):

- `POSTGRES_DISABLE_SERVER_SIDE_CURSORS=True`.
- Every `POSTGRES_*_TIMEOUT_MS` and `CELERY_POSTGRES_*_TIMEOUT_MS` variable at `0`: PgBouncer refuses a connection that sends them. Set the timeouts on the role instead: `ALTER ROLE app SET statement_timeout = '30s'`. It then limits tasks too.
- `DJANGO_MIGRATE_ON_START=false`, because `migrate.sh` sends a lock timeout. [Migrate](#migrate) once per release on a direct connection: `dc run --rm -e 'DATABASE_URL=<direct URL>?options=-c%20statement_timeout%3D0' django sh /app/docker/prod/migrate.sh`. The option lifts the role's limit, which would cut a long migration.

## Without this Compose file

On a platform that runs containers, build `docker/prod/Dockerfile` and run the image as each of these, with the variables of `docker/prod/.env.example`:

| Process | Command |
| --- | --- |
| Web, on `$PORT` (8000) | the image's own, with `DJANGO_MIGRATE_ON_START=false` |
| Worker | `sh /app/docker/prod/start-worker.sh` |
| Before each release | `sh /app/docker/prod/migrate.sh` |
| Every day | `sh -c 'python manage.py clearsessions && python manage.py clear_usersessions && python manage.py oidc_cleartokens'` ([expired sessions](#expired-sessions)) |
| One and no more, only with [periodic tasks](tasks.md#periodic-tasks-beat) | `celery --app config beat --schedule /tmp/celerybeat-schedule` |

- Probe `/health/live/` to restart and `/health/` to route.
- Give the worker at least 30 s between TERM and KILL: running tasks get 20 s, then go back to the queue.
- The disk is lost at each deploy: keep uploads in S3 ([files.md](files.md#s3-compatible-storage-optional)).
- Set `DJANGO_TRUSTED_PROXY_COUNT` to the number of the platform's proxies.
- With clients of [another server](clients.md#another-server), rate-limit `/identity/o/api/token` at the platform's edge, as the nginx sample does: Django does not.

## Image

- One image runs web and worker; `APP_RELEASE` stamps the commit.
- Base images are pinned by tag and digest ([ci.md#image-pins](ci.md#image-pins)). Use `dc build --no-cache` on a server to pick up Debian security updates.
- `.dockerignore` allows only what production runs; a new top-level path goes there and in the Dockerfile. The CI `docker` job fails when `/app` holds anything else.

### Image build cache

Layers go from least to most often changed: dependencies, `.venv`, code, `collectstatic`, `docker/prod/` ([uv in Docker](https://docs.astral.sh/uv/guides/integration/docker/#intermediate-layers)).

## Gunicorn

Options in `docker/prod/gunicorn.conf.py`. `graceful_timeout` stays below the 30 s `stop_grace_period`; `timeout` is a heartbeat, not a request limit.

## Capacity

Size the containers from the server's RAM:

- Django: `workers × 90 MB + workers × threads × DJANGO_ARGON2_MEMORY_COST_KIB`. Defaults (3 × 3, 100 MiB) need about 1.2 GB. On a 1–2 GB VPS set `DJANGO_ARGON2_MEMORY_COST_KIB=19456` and `DJANGO_ARGON2_PARALLELISM=1` ([OWASP password storage](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html#argon2id)).
- Worker: `CELERY_WORKER_CONCURRENCY × 195 MB`. Valkey: twice `VALKEY_MAXMEMORY`. PostgreSQL: shared buffers plus 256 MB.
- Connections: `workers × threads + CELERY_WORKER_CONCURRENCY` stays below `max_connections` (100).
- Host: `echo vm.overcommit_memory=1 | sudo tee /etc/sysctl.d/99-valkey.conf && sudo sysctl --system`, or Valkey's background save can fail.

## Slow queries

PostgreSQL logs statements slower than `POSTGRES_LOG_MIN_DURATION_MS` (500 ms), with their parameters: give that log the retention of the others. It also loads `pg_stat_statements`. The top ten by total time, in `dc exec postgres_db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"'`:

```sql
CREATE EXTENSION IF NOT EXISTS pg_stat_statements;
SELECT calls, round(total_exec_time) AS total_ms, round(mean_exec_time::numeric, 1) AS mean_ms, left(query, 120) AS query
FROM pg_stat_statements ORDER BY total_exec_time DESC LIMIT 10;
```

## Expired sessions

Nothing deletes expired sessions and client tokens by itself. Daily, from the same crontab:

```text
15 4 * * * cd <path-to-checkout> && docker compose -f docker/prod/compose.yaml exec -T django sh -c 'python manage.py clearsessions && python manage.py clear_usersessions && python manage.py oidc_cleartokens'
```

## PostgreSQL major upgrade

Dump on the old major, restore on the new one ([PostgreSQL: upgrading](https://www.postgresql.org/docs/current/upgrading.html)):

```bash
dc stop django celery_worker celery_beat
(umask 077; dc exec -T postgres_db sh -c 'pg_dump -U "$POSTGRES_USER" -Fc "$POSTGRES_DB"' > /var/backups/project-name/before-upgrade.dump)
dc exec -T postgres_db pg_restore --list < /var/backups/project-name/before-upgrade.dump > /dev/null
```

Go on only if both commands succeed. Check out the release with the new major and move the old cluster aside (19: the old major):

```bash
dc stop postgres_db
dc run --rm --no-deps --user root --cap-add DAC_OVERRIDE --cap-add FOWNER --entrypoint mv postgres_db /var/lib/postgresql/19/docker /var/lib/postgresql/19/pre-upgrade
dc up -d --wait postgres_db
dc exec -T postgres_db sh -c 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --exit-on-error' < /var/backups/project-name/before-upgrade.dump
dc up -d --build --wait
```

To go back, `dc stop`, check out the previous release, move `pre-upgrade` back to `docker` with the same `dc run`, and `dc up -d --build --wait`. Delete that dump and `pre-upgrade` once the new major is proven: they hold sessions.
