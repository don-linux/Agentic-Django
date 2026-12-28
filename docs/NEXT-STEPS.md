# Next steps

The checklist after you copy this template, in order.

## After the copy

1. **Create the repository.** On GitHub, *Use this template*; a plain folder copy needs `git init -b main` first.
2. **Personalize the placeholders**: run the `personalize-django-template` skill (`project`, `Project`, `project-name`, `example.com`, `project_db`).
3. **Fill in [CONTRIBUTING.md](../CONTRIBUTING.md)**: replace every `<placeholder>` with your workflow. The personalize skill fills [SECURITY.md](../SECURITY.md).
4. **Start the stack** ([development.md](development.md#start)). On Linux, set `HOST_UID` and `HOST_GID` in `docker/dev/.env` to `id -u` and `id -g` first.
5. **Install the Git hooks** ([development.md#pre-commit](development.md#pre-commit)).
6. **Try the account flow** with the [Bruno collection](../bruno/README.md), top to bottom.
7. **Write your domain invariants** in `AGENTS.md` before creating domain apps.

## GitHub

1. **Push and let CI run** ([ci.md](ci.md)). It needs no secrets. Never commit `docker/prod/.env`.
2. **Protect `main`** with the required checks ([ci.md#required-checks](ci.md#required-checks)).
3. **Turn on Dependabot alerts and security updates** (Settings → Code security), so new advisories reach you between pushes ([GitHub: Dependabot alerts](https://docs.github.com/en/code-security/dependabot/dependabot-alerts/configuring-dependabot-alerts)).
4. **Turn on private vulnerability reporting** (Settings → Code security), the channel `SECURITY.md` points to ([GitHub: private vulnerability reporting](https://docs.github.com/en/code-security/security-advisories/working-with-repository-security-advisories/configuring-private-vulnerability-reporting-for-a-repository)).

## Before the first production `up`

1. **Fill `docker/prod/.env`** ([Production secrets](#production-secrets)).
2. **Create the uploads folder** ([The uploads folder](#the-uploads-folder)).
3. **Size the host** and set `vm.overcommit_memory = 1` ([Capacity](#capacity)).
4. **Synchronize the clock** ([Server clock](#server-clock)).
5. **Restrict `/admin/`** to your network if you can ([Nginx](#nginx)).

## First production `up`

1. **Start the stack and create a superuser** ([deploy.md#start](deploy.md#start)).
2. **Put nginx in front** of `127.0.0.1:8000` ([Nginx](#nginx)).
3. **Prove email works** ([email.md#provider-checklist](email.md#provider-checklist)).
4. **Ramp HSTS** once HTTPS works everywhere ([security.md#hsts](security.md#hsts)). Raise the four nginx `Strict-Transport-Security "max-age=60" always;` directives with `DJANGO_SECURE_HSTS_SECONDS`.
5. **Schedule session cleanup and backups** ([Expired sessions](#expired-sessions), [Backups](#backups)).
6. **Watch slow queries** ([Slow queries](#slow-queries)).
7. **With several replicas**, migrate once per deploy ([deploy.md#migrate](deploy.md#migrate)).

---

## Nginx

Replace `example.com`, the certificate paths and the `alias` path. TLS settings follow [Mozilla's intermediate profile](https://ssl-config.mozilla.org/); certificates from [Let's Encrypt](https://certbot.eff.org/).

```nginx
# http context (a file in sites-enabled/ is included there).
limit_req_zone $binary_remote_addr zone=api_per_ip:10m rate=20r/s;
ssl_session_cache shared:MozSSL:10m;
ssl_session_timeout 1d;
ssl_session_tickets off;

# Any other host name: close the connection before Django sees it.
server {
    listen 80 default_server;
    listen 443 ssl default_server;
    ssl_reject_handshake on;
    server_tokens off;
    return 444;
}

server {
    listen 80;
    server_name example.com;
    server_tokens off;

    # API clients are refused on plain HTTP, never redirected with their token.
    location ~ ^/(api|_allauth)/ {
        default_type application/json;
        add_header X-Content-Type-Options "nosniff" always;
        return 403 '{"code":"permission_denied","detail":"HTTPS is required."}';
    }

    location / {
        return 301 https://$host$request_uri;
    }
}

server {
    listen 443 ssl;
    server_name example.com;

    ssl_certificate     /etc/letsencrypt/live/example.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/example.com/privkey.pem;
    server_tokens off;

    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers ECDHE-ECDSA-AES128-GCM-SHA256:ECDHE-RSA-AES128-GCM-SHA256:ECDHE-ECDSA-AES256-GCM-SHA384:ECDHE-RSA-AES256-GCM-SHA384:ECDHE-ECDSA-CHACHA20-POLY1305:ECDHE-RSA-CHACHA20-POLY1305;
    ssl_prefer_server_ciphers off;
    # No ssl_ecdh_curve: cookbook/post-quantum.md.

    # Keep it >= the largest per-field upload limit.
    client_max_body_size 20m;
    error_page 413 = @request_too_large;
    location @request_too_large {
        default_type application/json;
        add_header X-Content-Type-Options "nosniff" always;
        add_header Strict-Transport-Security "max-age=60" always;
        return 413 '{"code":"request_too_large","detail":"Request body is larger than the server accepts."}';
    }

    limit_req_status 429;
    error_page 429 = @throttled;
    location @throttled {
        default_type application/json;
        add_header X-Content-Type-Options "nosniff" always;
        add_header Retry-After 1 always;
        add_header Strict-Transport-Security "max-age=60" always;
        return 429 '{"code":"throttled","detail":"Too many requests."}';
    }

    location /media/ {
        alias /srv/project-name/uploads/public/;
        add_header X-Content-Type-Options "nosniff" always;
        add_header Content-Security-Policy "default-src 'none'; img-src 'self'; sandbox" always;
        add_header X-Frame-Options "DENY" always;
        add_header Strict-Transport-Security "max-age=60" always;
        # Safe because stored names are generated (docs/files.md#names).
        add_header Cache-Control "public, max-age=2592000, immutable" always;

        # Files a browser could run are only downloaded.
        location ~* \.(html?|xhtml|svg|xml|m?js)$ {
            add_header Content-Disposition "attachment" always;
            add_header X-Content-Type-Options "nosniff" always;
            add_header Content-Security-Policy "default-src 'none'; sandbox" always;
            add_header X-Frame-Options "DENY" always;
            add_header Strict-Transport-Security "max-age=60" always;
            add_header Cache-Control "public, max-age=2592000, immutable" always;
        }
    }

    location ^~ /health/ {
        allow 127.0.0.1;
        deny all;
        proxy_pass http://127.0.0.1:8000;
    }

    location /api/ {
        limit_req zone=api_per_ip burst=40 nodelay;
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Request-ID $request_id;
        proxy_connect_timeout 5s;
        proxy_read_timeout 35s;
        gzip on;
        gzip_types application/json;
        gzip_min_length 1024;
        gzip_proxied any;
        gzip_comp_level 5;
        gzip_vary on;
    }

    location / {
        limit_req zone=api_per_ip burst=40 nodelay;
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Request-ID $request_id;
        proxy_connect_timeout 5s;
        # Just above PostgreSQL's 30 s statement timeout.
        proxy_read_timeout 35s;
    }
}
```

- `X-Forwarded-Proto` must be `https`, or Django redirects in a loop. `DJANGO_TRUSTED_PROXY_COUNT` is the number of proxies that append to `X-Forwarded-For` (1 for this nginx).
- `limit_req` counts requests before Django, including failed logins that Ninja's throttles never see. Clients behind one NAT share it.
- `/_allauth/` is not gzipped: its bodies carry the session token ([BREACH](https://www.breachattack.com/)).
- Prefer a separate media host (`media.example.com`) for untrusted public uploads.
- To hide the admin, add above `location /` (use your `DJANGO_ADMIN_URL` and ranges):

```nginx
    location /staff-path/ {
        allow 203.0.113.0/24;
        deny all;
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Request-ID $request_id;
        proxy_connect_timeout 5s;
        proxy_read_timeout 35s;
    }
```

## The uploads folder

Outside the repo, owned by the container user (UID and GID 1000):

```bash
sudo mkdir -p /srv/project-name/uploads/public
sudo chown -R 1000:1000 /srv/project-name/uploads
```

Set `DOCKER_PROD_DJANGO_UPLOADS_PATH` to it. nginx serves `public/` at `/media/` ([files.md](files.md#permissions)).

## Production secrets

Copy `docker/prod/.env.example` to `docker/prod/.env` (`chmod 600`) and replace:

- [ ] `DJANGO_SECRET_KEY`: `python -c "import secrets; print(secrets.token_urlsafe(50))"`
- [ ] `DJANGO_ADMIN_URL`: a hard-to-guess path with a trailing slash
- [ ] `POSTGRES_PASSWORD`, `VALKEY_PASSWORD`: `python -c "import secrets; print(secrets.token_urlsafe(32))"`
- [ ] `DJANGO_MAILER_*`, `DJANGO_DEFAULT_FROM_EMAIL` ([email.md](email.md))
- [ ] `FRONTEND_URL`, `DJANGO_ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`, `DJANGO_CSRF_TRUSTED_ORIGINS` ([clients.md](clients.md))
- [ ] `DJANGO_TRUSTED_PROXY_COUNT` if more than one proxy appends `X-Forwarded-For`

Rotation later: [security.md#rotating-secret_key](security.md#rotating-secret_key).

## Capacity

Size the containers from the server's RAM ([deploy.md#capacity](deploy.md#capacity)) and run `sudo sysctl vm.overcommit_memory=1` (persist it in `/etc/sysctl.conf`).

## Slow queries

PostgreSQL logs statements slower than `POSTGRES_LOG_MIN_DURATION_MS` (500 ms) and loads `pg_stat_statements`. The top ten by total time:

```bash
docker compose -f docker/prod/compose.yaml exec postgres_db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
```

```sql
CREATE EXTENSION IF NOT EXISTS pg_stat_statements;
SELECT calls, round(total_exec_time) AS total_ms, round(mean_exec_time::numeric, 1) AS mean_ms, left(query, 120) AS query
FROM pg_stat_statements ORDER BY total_exec_time DESC LIMIT 10;
```

The slow-query log holds SQL parameters: give it the same retention as other logs.

## Server clock

```bash
timedatectl status              # "System clock synchronized: yes"
sudo timedatectl set-ntp true
```

## Backups

Dump the database daily, keep dumps off the VPS, and delete them after 30 days. One crontab line each:

```bash
30 3 * * * cd <path-to-checkout> && umask 077 && f=/var/backups/project_db-$(date +\%F).dump && docker compose -f docker/prod/compose.yaml exec -T postgres_db pg_dump -U django -Fc --exclude-table-data=django_session --exclude-table-data=usersessions_usersession project_db > "$f.tmp" && mv "$f.tmp" "$f"
45 3 * * * find /var/backups -name 'project_db-*.dump' -mtime +29 -delete
```

- The excluded tables hold session keys, which are sign-ins. Add any table of yours with a `session_key` column.
- Thirty days matches the GDPR erasure deadline ([Article 12(3)](https://gdpr-info.eu/art-12-gdpr/)). Keep the public ids of users you anonymize; after a restore, run `anonymize_user` again for those erased after the dump ([user-deletion.md#anonymize](user-deletion.md#anonymize)).
- Restore, and test a restore now and then:

```bash
docker compose -f docker/prod/compose.yaml stop django celery_worker celery_beat
docker compose -f docker/prod/compose.yaml exec -T valkey sh -c 'VALKEYCLI_AUTH="$VALKEY_PASSWORD" valkey-cli -n 0 FLUSHDB'
docker compose -f docker/prod/compose.yaml exec -T postgres_db dropdb -U django --force project_db
docker compose -f docker/prod/compose.yaml exec -T postgres_db createdb -U django project_db
docker compose -f docker/prod/compose.yaml exec -T postgres_db pg_restore -U django -d project_db --exit-on-error < /var/backups/project_db-2026-01-31.dump
docker compose -f docker/prod/compose.yaml up -d
```

`FLUSHDB` on database 0 drops cached sessions from before the restore. Valkey itself needs no backup.

## Expired sessions

Django never deletes expired session rows. Daily, from the host's crontab:

```text
15 4 * * * cd <path-to-checkout> && docker compose -f docker/prod/compose.yaml exec -T django python manage.py clearsessions
30 4 * * * cd <path-to-checkout> && docker compose -f docker/prod/compose.yaml exec -T django python manage.py clear_usersessions
45 4 * * * cd <path-to-checkout> && docker compose -f docker/prod/compose.yaml exec -T django python manage.py oidc_cleartokens
```
