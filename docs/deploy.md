# Deploy

Running the production Compose stack (`docker/prod/compose.yaml`). The topology is in [ARCHITECTURE.md#deployment](ARCHITECTURE.md#deployment); the host checklist is [NEXT-STEPS.md](NEXT-STEPS.md).

## Start

The production stack is Django (Gunicorn and WhiteNoise), a Celery worker, PostgreSQL and Valkey. TLS stays out of it ([TLS](#tls)). First deploy, from the repository root on the host:

```bash
cp docker/prod/.env.example docker/prod/.env   # then fill it (Env)
sudo mkdir -p /srv/project-name/uploads/public && sudo chown -R 1000:1000 /srv/project-name/uploads
APP_RELEASE=$(git rev-parse --short HEAD) docker compose -f docker/prod/compose.yaml up -d --build
docker compose -f docker/prod/compose.yaml exec django python manage.py createsuperuser
```

`docker/prod/start.sh` first exits 1 unless `DJANGO_SETTINGS_MODULE` is `config.settings.production`, then runs `manage.py check --deploy --fail-level ERROR` (importing the settings already refuses example secrets), checks that the upload folders are writable, applies migrations unless told not to ([Migrate](#migrate)), and starts Gunicorn. The level is ERROR so that a deploy warning cannot crash-loop a restarting container. The upload checks run inside `if`, so their message still prints under `set -e`. `docker/prod/start-worker.sh` does the same two checks, runs no migrations, and starts the Celery worker.

## Env

Copy `docker/prod/.env.example` to `docker/prod/.env` and replace every `change-me`, the domain and the SMTP values. Production refuses to start while a secret still has its example value; [security.md#production-secrets](security.md#production-secrets) lists the rules and how to rotate `DJANGO_SECRET_KEY`. Sensitive fields (national IDs, tax IDs, tokens) can be encrypted with dedicated keys: [security.md#recipe-encrypting-sensitive-fields](security.md#recipe-encrypting-sensitive-fields).

`docker/prod/.env` holds every secret, so keep it readable by the deploy user only (`chmod 600 docker/prod/.env`). Compose passes its values to the containers as environment variables, which anyone who can run `docker inspect` on the server reads: root and the members of the `docker` group, who are root-equivalent anyway. Docker recommends [secrets](https://docs.docker.com/compose/how-tos/use-secrets/) (files under `/run/secrets/`) over environment variables for sensitive values; Django reads them from `DJANGO_SECRETS_DIR` ([security.md#secret-files](security.md#secret-files)).

Mail must work before anyone can sign up: production refuses to start until `DJANGO_MAILER_HOST`, `DJANGO_DEFAULT_FROM_EMAIL` and `FRONTEND_URL` are real ([email.md](email.md)). Test it with:

```bash
docker compose -f docker/prod/compose.yaml exec django python manage.py sendtestemail you@example.com
```

## Managed PostgreSQL or Valkey

The stack runs its own `postgres_db` and `valkey`. For a managed service instead, set `DATABASE_URL` or `VALKEY_URL` in `docker/prod/.env` ([environment/production.md](environment/production.md)), and add `docker/prod/compose.override.yaml`, which Compose reads next to `compose.yaml`, so the bundled services never start and nothing waits for them (Docker Compose 2.24 or later reads `!reset` and `!override`):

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

Drop the lines of the service that stays bundled, and its `depends_on` entry comes back. Compose still reads the bundled services' variables, so keep `POSTGRES_DB`, `POSTGRES_USER`, a strong `POSTGRES_PASSWORD` and `VALKEY_PASSWORD` set; Django reads the password of a managed Valkey from `VALKEY_PASSWORD` too. Check the result with `docker compose -f docker/prod/compose.yaml -f docker/prod/compose.override.yaml config --services`.

Over a network, encrypt and verify both connections. For PostgreSQL end `DATABASE_URL` with `?sslmode=verify-full`, and add `&sslrootcert=system` when the provider's certificate comes from a public CA (or point `sslrootcert` at the provider's CA file mounted in the container). Production refuses `sslmode` `allow`, `prefer`, `require` and `verify-ca`: they encrypt without checking that the certificate belongs to the host, so anyone on the path could stand in for the database ([libpq: SSL support](https://www.postgresql.org/docs/current/libpq-ssl.html#LIBPQ-SSL-PROTECTION)). A plain connection (no `sslmode`, which libpq takes as `prefer`, or `disable`) is accepted only on the private network: a host without a dot (a Compose service such as `postgres_db` or `valkey`), `host.docker.internal`, a Unix socket, or an address that is not globally reachable (loopback, private, link-local). Production refuses it for any other host, which may be across the internet (`is_on_a_private_network` in `config/settings/guards.py`; [OWASP ASVS 5.0 12.3.1](https://github.com/OWASP/ASVS/blob/v5.0.0/5.0/en/0x21-V12-Secure-Communication.md), encrypted connections to databases). A managed database whose private name has dots, such as one inside a cloud VPC, needs `verify-full` too. For Valkey use `rediss://` with `ssl_cert_reqs=required` ([security.md#valkey-access](security.md#valkey-access)); production refuses `redis://` to a host off the private network by the same rule.

### PgBouncer

Behind PgBouncer, or another pooler, in transaction mode, a connection is lent for one transaction, and the next one may get another server connection:

- Set `POSTGRES_DISABLE_SERVER_SIDE_CURSORS=True`. A server-side cursor, which `QuerySet.iterator()` opens, lives on the connection that made it, so a later fetch on another connection fails ([Django: transaction pooling and server-side cursors](https://docs.djangoproject.com/en/6.1/ref/databases/#transaction-pooling-and-server-side-cursors)).
- Set the role's timeouts in PostgreSQL instead of in Django. Django sends `statement_timeout`, `lock_timeout` and `idle_in_transaction_session_timeout` in the `options` startup parameter, and PgBouncer refuses a parameter it does not track ([PgBouncer: ignore_startup_parameters](https://www.pgbouncer.org/config.html#ignore_startup_parameters)). Set `POSTGRES_STATEMENT_TIMEOUT_MS`, `POSTGRES_LOCK_TIMEOUT_MS`, `POSTGRES_IDLE_IN_TRANSACTION_TIMEOUT_MS`, `DJANGO_MIGRATE_LOCK_TIMEOUT_MS` and the worker's two `CELERY_POSTGRES_*_TIMEOUT_MS` to `0`, and run once `ALTER ROLE app SET statement_timeout = '30s'; ALTER ROLE app SET idle_in_transaction_session_timeout = '60s';` ([PostgreSQL: ALTER ROLE](https://www.postgresql.org/docs/current/sql-alterrole.html)). The worker and `migrate` then share the request's limits; give them a role of their own for longer ones.
- Keep Django's default of no prepared statements: `OPTIONS["prepare_threshold"]` stays unset ([Django: server-side parameters binding](https://docs.djangoproject.com/en/6.1/ref/databases/#server-side-parameters-binding)).

## Uploads

Uploads live outside the repository, in `DOCKER_PROD_DJANGO_UPLOADS_PATH`, which is required (for example `/srv/project-name/uploads`), with a `public` folder, all owned by uid 1000, the image's user. The `mkdir` and `chown` are in [Start](#start); the host proxy serves `public` ([Proxy](#proxy)), and [NEXT-STEPS.md#the-uploads-folder](NEXT-STEPS.md#the-uploads-folder) has the checklist.

## Image

One image runs the web process and the worker. Its name carries no release tag, so `docker compose run` and `up` find what `build` produced.

- Both stages of `docker/prod/Dockerfile` build on one `FROM ... AS base`, pinned by tag and digest, because Dependabot only updates the first `FROM` ([ci.md#image-pins](ci.md#image-pins)).
- The image installs Debian security updates published since the base image was built and removes pip: nothing installs packages at runtime, and pip's vendored libraries would only add findings to the image scan.
- A build that reuses its layer cache keeps the security updates of the build that first ran that `apt-get upgrade`. CI rebuilds the `runtime` stage on every run ([ci.md#docker-smoke](ci.md#docker-smoke)). On a server, `docker compose -f docker/prod/compose.yaml build --no-cache` picks up the updates published since.
- `collectstatic` runs at build time with throwaway values that never reach the running container; they must still pass the production guards.
- The release metadata (`APP_RELEASE` and the rest of `APP_*`) is declared after `collectstatic`, so a new value on every commit does not invalidate the cached layers above.
- `.dockerignore` denies everything and lists what production runs: `apps/`, `config/`, `core/`, `templates/`, `docker/prod/`, `manage.py`, `pyproject.toml` and `uv.lock`, without tests, the local and test settings or the build files. A new top-level file stays out of the image until it is listed there. The `docker` job of CI fails when `/app` holds anything else ([ci.md#docker-smoke](ci.md#docker-smoke)).

To pull a signed, published image instead of building on the host, see [supply-chain.md#publishing](supply-chain.md#publishing).

Static files are collected when the image is built. `APP_RELEASE` stamps it with the deployed commit ([ARCHITECTURE.md#deployment](ARCHITECTURE.md#deployment)); without it the release is `dev`.

### Image build cache

Docker reuses a layer while it and every layer before it are unchanged ([Optimize cache usage](https://docs.docker.com/build/cache/optimize/)), so `docker/prod/Dockerfile` orders them from what changes least to what changes most:

| A change to | Rebuilds |
| --- | --- |
| `uv.lock` or `pyproject.toml` | the dependency install in the `builder`, then every layer after the copy of the `.venv` |
| `apps/`, `config/`, `core/`, `templates/` or `manage.py` | the code copies and `collectstatic` |
| `docker/prod/` (start scripts, Gunicorn config) | that one copy |
| tests, docs, the release `ARG`s | nothing slow: tests and docs are not in the build context, and the release metadata comes after `collectstatic` |

- The dependencies install in the `builder` stage from the two manifests with `uv sync --locked --no-dev --no-install-project`, before any application file is copied, with `/root/.cache/uv` as a cache mount ([uv in Docker](https://docs.astral.sh/uv/guides/integration/docker/#intermediate-layers)). `UV_COMPILE_BYTECODE=1` and `UV_LINK_MODE=copy` are the values that guide gives for an image.
- The `runtime` stage copies the `.venv`, then the code by folder, then runs `collectstatic`, then copies `docker/prod/`. `COPY . .` would put code and scripts in one layer. `.dockerignore` still decides what is in the context: a new top-level folder has to be listed there and copied in the Dockerfile, and the `docker` job fails when `/app` differs.
- A cache mount is not part of the layer cache that CI exports, so a CI build that changes `uv.lock` downloads the packages again; one that does not change it never runs the install. CI exports only the `builder` stage to the GitHub Actions cache ([ci.md#docker-smoke](ci.md#docker-smoke)): the `runtime` stage is rebuilt on every CI run, so exporting it would upload a new copy each time and would not help the next one.
- `scripts/checks/dockerfile_cache_order.py` fails when this order is lost: a `COPY . .`, application code before the dependency install or before the `.venv`, a `uv sync` without `--no-install-project` or the uv cache mount, `docker/prod/` before `collectstatic`, or release metadata in the builder or before `collectstatic`.

## Migrate

`docker/prod/migrate.sh` applies the migrations. `start.sh` runs it on every start unless `DJANGO_MIGRATE_ON_START=false`. With more than one django replica, set it to `false` and run it once per deploy, so replicas never race to migrate:

```sh
docker compose -f docker/prod/compose.yaml run --rm django sh /app/docker/prod/migrate.sh
```

Migrations may run longer than a request, so they run without the statement timeout, but they still must not wait forever on a lock.

While a migration runs, the previous release still serves requests, so a migration must work with both releases' code and must not hold a table lock for long. Add a column as nullable or with `db_default`, never as plain `NOT NULL`; build indexes on existing tables with `AddIndexConcurrently` in a migration with `atomic = False`; drop or rename a column only in a later release, after no running code reads it. CI checks this with the [migration lint](ci.md#migration-lint).

To migrate once per deploy with the new image:

```bash
APP_RELEASE=$(git rev-parse --short HEAD) docker compose -f docker/prod/compose.yaml build
docker compose -f docker/prod/compose.yaml run --rm django sh /app/docker/prod/migrate.sh
docker compose -f docker/prod/compose.yaml up -d
```

## PostgreSQL major upgrade

A new PostgreSQL major cannot read the previous one's data files. The image keeps each cluster under its major on the volume (`/var/lib/postgresql/18/docker` for 18), and a new major refuses to start while an older cluster is there: `postgres_db` logs "there appears to be PostgreSQL data in" and restarts. Move the data with a dump, and keep the old cluster until the new one has proven itself. With the release that still pins the old major checked out:

```bash
docker compose -f docker/prod/compose.yaml stop django celery_worker celery_beat
umask 077   # the dump holds every password hash and session key
docker compose -f docker/prod/compose.yaml exec -T postgres_db pg_dump -U django -Fc project_db > /var/backups/project_db-before-upgrade.dump
docker compose -f docker/prod/compose.yaml stop postgres_db
```

Then check out the release with the new major, set the old cluster aside on the same volume, and restore into the new one:

```bash
docker compose -f docker/prod/compose.yaml run --rm --no-deps --user root --cap-add DAC_OVERRIDE --cap-add FOWNER --entrypoint mv postgres_db /var/lib/postgresql/18/docker /var/lib/postgresql/18/pre-upgrade
docker compose -f docker/prod/compose.yaml up -d --wait postgres_db
docker compose -f docker/prod/compose.yaml exec -T postgres_db pg_restore -U django -d project_db --exit-on-error < /var/backups/project_db-before-upgrade.dump
APP_RELEASE=$(git rev-parse --short HEAD) docker compose -f docker/prod/compose.yaml build
docker compose -f docker/prod/compose.yaml up -d
```

`18` is the old major, and `django` and `project_db` are `POSTGRES_USER` and `POSTGRES_DB` from `docker/prod/.env`. The new `postgres_db` creates the role and the empty database from those variables, and `--exit-on-error` stops the restore at the first error, so one that finishes is complete. To roll back, stop the stack, check out the previous release, and move the cluster back with `mv /var/lib/postgresql/18/pre-upgrade /var/lib/postgresql/18/docker` in the same `run` form before `up -d`; whatever was written on the new major stays behind in its own directory (remove `/var/lib/postgresql/19` before trying again). Once the new major has run for a while, `docker compose -f docker/prod/compose.yaml run --rm --no-deps --user root --cap-add DAC_OVERRIDE --cap-add FOWNER --entrypoint rm postgres_db -rf /var/lib/postgresql/18` frees the space. Those one-off containers run as root with two capabilities because `postgres_db` itself has none and runs as the postgres user, and a volume first started by an older release has its major's directory owned by root. `pg_upgrade` needs both majors in one container, which the image does not ship; for a database too large to dump and restore within the downtime, see [Upgrading a PostgreSQL Cluster](https://www.postgresql.org/docs/current/upgrading.html).

Unlike the daily dumps ([NEXT-STEPS.md#backups](NEXT-STEPS.md#backups)), this one keeps the session rows, so nobody is signed out by the upgrade, and with them every live sign-in: `umask 077` keeps it readable by its owner only, and once the new major has proven itself delete it (`/var/backups/project_db-before-upgrade.dump`). The daily cleanup there deletes it after 30 days anyway.

The development stack has the same volume layout. Its data is disposable: `docker compose -f docker/dev/compose.yaml down -v` removes the database volume, the next `up` migrates an empty database, and `python manage.py seed_dev` adds the users back.

## Gunicorn

Every option is in `docker/prod/gunicorn.conf.py`:

- The `timeout` restarts a worker that stops heartbeating; with threads it is not a per-request limit. PostgreSQL's statement timeout bounds each query.
- `graceful_timeout` is the time in-flight requests get after SIGTERM. Keep it below `stop_grace_period` in `docker/prod/compose.yaml` (30 s), or Docker kills workers mid-request.
- A worker is recycled after about 1000 requests, jittered so workers do not restart together: it caps slow memory growth.
- The heartbeat file goes to `/dev/shm`, a tmpfs, not the image's disk. The control socket is off: nothing uses it, and it needs a writable `$HOME`.
- The access log shows the client from `X-Forwarded-For` (the whole chain, including entries a client forged), because the peer is always the Docker gateway, plus the response's request id. `forwarded_allow_ips` stays at its default: Django reads `X-Forwarded-Proto` itself.
- The access log leaves out the probes, `GET` or `HEAD` of `/health/` and `/health/live/`, matched on the request line alone: a client that writes a probe's request line in its `User-Agent`, `Referer` or `X-Forwarded-For` stays in the log.
- With `DJANGO_LOG_FORMAT=json` (the production default), `logconfig_dict` makes gunicorn's own lines JSON too, so the container writes one format: the error log through Django's `JsonFormatter`, the access log through `core.logging.AccessJsonFormatter`, one field per part of the request (`method`, `path`, `query`, `status`, `bytes`, `duration_us`, `referer`, `user_agent`, `forwarded_for`) and the response's id as `request_id`. With `text`, gunicorn keeps its own lines and `access_log_format`. Before gunicorn starts, `start.sh` prints the plain-text output of `check --deploy` and `migrate` (the migrations it applied); a log pipeline that parses JSON keeps those lines as raw text.

## Proxy

Gunicorn must only be reachable through the host proxy. Production trusts `X-Forwarded-Proto` (`SECURE_PROXY_SSL_HEADER`) and the last `X-Forwarded-For` hop (`DJANGO_TRUSTED_PROXY_COUNT`, default 1) from whoever connects to Gunicorn, so Compose publishes it on `127.0.0.1` only (`DOCKER_PROD_DJANGO_BIND`).

Never set `DOCKER_PROD_DJANGO_BIND` to `0.0.0.0` or a public address. A client that reaches Gunicorn directly can fake HTTPS, spoof its IP past throttles, rate limits and the admin lockout, and skip the proxy's request body limit.

The host proxy has to:

- Send `X-Forwarded-Proto: https` (without it every request redirects to HTTPS in a loop) and `X-Forwarded-For` (used by allauth rate limits and API throttling). `DJANGO_TRUSTED_PROXY_COUNT` must equal the number of proxies that append to `X-Forwarded-For` (default `1`, for a single nginx).
- Serve `/media/` from `<DOCKER_PROD_DJANGO_UPLOADS_PATH>/public`.
- Check `/health/` before sending traffic ([Health](#health)).

The nginx configuration is in [NEXT-STEPS.md#nginx](NEXT-STEPS.md#nginx).

## TLS

TLS ends at a proxy on the host, in front of `127.0.0.1:8000`; the stack itself serves plain HTTP. [NEXT-STEPS.md#nginx](NEXT-STEPS.md#nginx) has the nginx configuration, which also serves uploads at `/media/` ([files.md](files.md)). With nginx linked to OpenSSL 3.5 or newer the sample negotiates the post-quantum hybrid key exchange `X25519MLKEM768` by default; do not pin `ssl_ecdh_curve` ([cookbook/post-quantum.md#tls-on-the-host](cookbook/post-quantum.md#tls-on-the-host)). A managed PostgreSQL needs `ssl_groups` set on its side for the same ([cookbook/post-quantum.md#postgresql-and-valkey](cookbook/post-quantum.md#postgresql-and-valkey)).

## Worker

The stack starts the Celery worker (`celery_worker`) once Django is healthy. It is on by default, because a task enqueued while the worker is off would wait forever without any error. A project that has no tasks yet may stop it, and periodic tasks need the optional `beat` profile ([tasks.md](tasks.md)):

```bash
docker compose -f docker/prod/compose.yaml up -d --scale celery_worker=0   # without the worker
docker compose -f docker/prod/compose.yaml --profile beat up -d            # worker and beat
```

## Health

The proxy requests `http://127.0.0.1:8000/health/` (readiness: it queries the database and pings Valkey) and stops sending traffic unless the response is 200. `/health/live/` answers without either, for restart-on-failure probes. Docker marks the container unhealthy when that check fails, but it does not close the port or restart Django. PostgreSQL and Valkey restart if their process exits; Django stays up and reports 200 again once both answer. The probe design is in [ARCHITECTURE.md#deployment](ARCHITECTURE.md#deployment).

## Capacity

Size the containers from the server's RAM before going live.

- **RAM** ≈ `workers × ~90 MB` + `workers × threads × DJANGO_ARGON2_MEMORY_COST_KIB` (the peak, when every thread hashes a password at once, as during a login burst) + PostgreSQL. With the defaults (3 workers × 3 threads, 100 MiB per hash) that is about 1.2 GB for Django alone. On a 1–2 GB VPS, lower `DJANGO_ARGON2_MEMORY_COST_KIB` to 19456 and `DJANGO_ARGON2_PARALLELISM` to 1 (the OWASP minimum; production refuses to start below it), or lower the threads (`DOCKER_PROD_DJANGO_GUNICORN_THREADS`). Existing hashes are upgraded on each user's next login.
- **Memory limit:** the container's memory limit must stay above that peak, or a login burst gets the container killed. `docker/prod/compose.yaml` sets it from `DOCKER_PROD_DJANGO_MEM_LIMIT` (1536m by default), and the 256 MB `/tmp` tmpfs counts toward it while large uploads spool there.
- **The worker:** add `CELERY_WORKER_CONCURRENCY × CELERY_WORKER_MAX_MEMORY_PER_CHILD` (2 processes × about 195 MB by default) plus the parent process. Its container limit is `DOCKER_PROD_CELERY_WORKER_MEM_LIMIT` (768m). A project with no tasks yet can stop it ([tasks.md](tasks.md#the-worker-in-production)).
- **Valkey:** add `VALKEY_MAXMEMORY` (256 MB by default) twice. Rewriting the append-only file forks the process, and for a moment both copies exist, which is why `DOCKER_PROD_VALKEY_MEM_LIMIT` is 512m. When it reaches `VALKEY_MAXMEMORY`, Valkey evicts cache entries and keeps the task queue; if the queue alone fills it, new tasks are refused and logged.
- **PostgreSQL:** `POSTGRES_SHARED_BUFFERS` (128 MB by default), what `/dev/shm` holds during parallel queries (up to 256 MB), and `POSTGRES_WORK_MEM` per sort or hash step of each connection. Its container limit is `DOCKER_PROD_POSTGRES_MEM_LIMIT` (1g): raise it whenever you raise `POSTGRES_SHARED_BUFFERS`, or the kernel kills a backend under load and PostgreSQL restarts every connection to recover.
- **Total:** RAM ≈ django + worker + 2 × `VALKEY_MAXMEMORY` + PostgreSQL. With the defaults that is about 1.2 GB + 0.5 GB + 0.5 GB + PostgreSQL (at most 1 GB).
- **Connections:** `workers × threads × replicas + CELERY_WORKER_CONCURRENCY`, plus a margin for migrations and `psql`, must stay below PostgreSQL's `max_connections` (100 by default). With `CONN_MAX_AGE` each thread keeps its connection open, and so does each worker process. Valkey needs no tuning: every thread and worker process holds a connection or two, a few dozen in all, against a limit of 10,000.
- **Workers and threads:** start with `2 × vCPU + 1` workers, capped by RAM, and 2–4 threads for this database-bound API. Gunicorn's `--preload` saves roughly 10–15% memory but complicates reloads; it is optional. With it, no module may call the cache or enqueue a task while it is imported: the connection would be opened before the fork and shared by every worker.
- **Kernel setting for Valkey:** set `vm.overcommit_memory = 1` on the host, in `/etc/sysctl.conf`, and apply it with `sudo sysctl vm.overcommit_memory=1`. Valkey warns about it when it starts: without it, the fork that rewrites the append-only file can fail when memory is short. A container cannot set it; it belongs to the host's kernel.

The Argon2 hasher keeps the algorithm name `argon2`, so existing hashes still verify after a cost change and `must_update()` rehashes them on the next login. The cost is read from settings once, when the process first hashes a password, so a change takes a restart.
