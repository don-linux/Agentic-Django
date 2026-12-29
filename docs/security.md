# Security

Account threats: [auth/threat-model.md](auth/threat-model.md). Run an OWASP Top 10, ASVS 5.0 and ZAP review for your own endpoints ([OWASP ASVS](https://owasp.org/www-project-application-security-verification-standard/)).

## Production secrets

Two layers stop a bad deployment. Both name the variable, never the value.

The settings do not load (`config/settings/env.py`) with:

- a `change-me` in `DJANGO_SECRET_KEY`, `DJANGO_ADMIN_URL`, `POSTGRES_PASSWORD`, `DATABASE_URL`, `VALKEY_URL` or `CELERY_BROKER_URL`;
- a `DJANGO_SECRET_KEY`, or a fallback, that is short, repetitive or `django-insecure-`. Generate: `python -c "import secrets; print(secrets.token_urlsafe(50))"`;
- `admin/` as `DJANGO_ADMIN_URL`.

### Deploy checks

`docker/prod/start.sh` and `start-worker.sh` run Django's `check --deploy` first ([Django: deployment checks](https://docs.djangoproject.com/en/stable/howto/deployment/checklist/)). `core/checks.py` adds:

| Id | Refuses |
| --- | --- |
| `core.E001` | An example domain, `localhost` or `*` in `DJANGO_ALLOWED_HOSTS`, `FRONTEND_URL`, `DJANGO_DEFAULT_FROM_EMAIL`, `DJANGO_MAILER_HOST` or `DJANGO_AWS_S3_CUSTOM_DOMAIN` |
| `core.E002` | A database, Valkey, broker, SMTP or S3 connection over a public network without verified TLS; an `http://` `FRONTEND_URL` |
| `core.E003` | A `VALKEY_URL` without a password |

- A platform that starts Gunicorn itself must run `python manage.py check --deploy --fail-level ERROR` before it.
- A provider that cannot meet one, such as a Valkey without a password on a private network: add its id to `SILENCED_SYSTEM_CHECKS` in `config/settings/production.py`.

### Secret files

To keep secrets out of `docker inspect`, set `DJANGO_SECRETS_DIR=/run/secrets` and mount one file per variable ([Compose secrets](https://docs.docker.com/compose/how-tos/use-secrets/)). A variable set in both places stops startup: empty its line in `.env`. `POSTGRES_PASSWORD`, `VALKEY_PASSWORD` and `VALKEY_URL` stay in `.env`, because Compose itself reads them.

```yaml
# docker/prod/compose.secrets.yaml
x-secrets: &secrets
  environment:
    DJANGO_SECRETS_DIR: /run/secrets
  secrets:
    - DJANGO_SECRET_KEY
services:
  django: *secrets
  celery_worker: *secrets
  celery_beat: *secrets
secrets:
  DJANGO_SECRET_KEY:
    file: /srv/project-name/secrets/DJANGO_SECRET_KEY
```

`chown 1000 FILE && chmod 0400 FILE`, then name both files in the `dc` function of [deploy.md](deploy.md), because an `up` without the second one starts Django without its secrets:

```bash
dc() { APP_RELEASE=$(git rev-parse --short HEAD) docker compose -f docker/prod/compose.yaml -f docker/prod/compose.secrets.yaml "$@"; }
```

## Rotating SECRET_KEY

1. Set the new key as `DJANGO_SECRET_KEY` and the old one in `DJANGO_SECRET_KEY_FALLBACKS`.
2. Deploy, and wait at least `SESSION_APP_ABSOLUTE_AGE` (30 days).
3. Remove the fallback and deploy.

After a leak, skip the fallback: everyone is signed out.

## Passwords

- Argon2id (`core/hashers.py`); Django's validators plus a 256-character maximum and `PASSWORD_CONTEXT_WORDS` (add your company and product names).
- Rate limits come from allauth and host sizing ([deploy.md#capacity](deploy.md#capacity)).
- allauth strips spaces around a password, a deviation from ASVS V6.2.8; `apps/users/tests/http/test_password_whitespace.py` fails if that changes.

## Reauthentication

Adding, removing or promoting an email needs the password again within 300 s (`ACCOUNT_REAUTHENTICATION_REQUIRED`), so a stolen token cannot take over the account.

## Session lifetime

Each login is a session that ends on logout, on a password change or reset, on deactivation, and at two limits (`core/sessions.py`):

| Client | Without use | In total | Settings |
| --- | --- | --- | --- |
| Browser and admin (cookie) | 7 days | 14 days | `SESSION_COOKIE_AGE`, `SESSION_ABSOLUTE_AGE` |
| App (token) | 14 days | 30 days | `SESSION_APP_IDLE_AGE`, `SESSION_APP_ABSOLUTE_AGE` |

An ended token answers 410 under `/_allauth/` and 401 under `/api/`. 30 days is the most [NIST](https://pages.nist.gov/800-63-4/sp800-63b/aal/) recommends for a password alone. Shorten them for money or health data.

### Session list

- Users list and end their own sessions: `GET`/`DELETE /_allauth/{app,browser}/v1/auth/sessions` ([allauth usersessions](https://docs.allauth.org/en/latest/usersessions/index.html)).
- At most `USER_SESSION_LIMIT` (10) live sessions; a new login ends the oldest.
- Admin: "Sign out selected users"; a daily `clear_usersessions` purges ended rows ([deploy.md#expired-sessions](deploy.md#expired-sessions)).

## Error tracking

Sentry is off until `SENTRY_DSN` is set (`core/sentry.py`).

- Never collected from a request, a query or a task: the user, cookies, bodies, query strings, local variables, arguments, SQL parameters and cache keys. Of the request headers, only `SENT_HEADERS` keep their value.
- Filtered: values under a secret name (`password`, `token`, `email`, `code`...) and the credentials of URLs, in log extras, breadcrumbs and messages.
- Sent as written: every other log extra, and exception and log messages. A database error can quote an email address, and Celery logs the whole body of a task it does not know, so never put personal data or secrets in them, and keep Sentry's own [data scrubbing](https://docs.sentry.io/security-legal-pii/scrubbing/) on.

## Exception reports

Django's report filter also hides the Valkey and broker URLs, `SENTRY_DSN` and `username`, plus cookies and auth headers.

## Valkey access

Valkey holds cached values, which Django unpickles, the rate limits, the admin lockout and the task queue: write access means running code in Django.

- No published port in production, and always a password.
- Over a public network: `rediss://`. The cache and Celery then verify the server.
- Pass ids to tasks, never secrets.

## Valkey outages

- Reads and writes fail open: throttles, allauth's rate limits and the admin lockout stop counting, and only nginx still limits sign-in ([deploy.md#nginx](deploy.md#nginx)). Treat an outage as urgent: `/health/` answers 503 and Sentry gets an error.
- Sign-in, sessions and logout keep working: they are in PostgreSQL.
- Deletes do nothing: a value that should be gone is served again, until its TTL ends, once Valkey is back.
- 1 s timeouts, then each process skips Valkey for 5 s and logs one error.

## HTTPS

Production redirects to HTTPS, uses `__Host-` cookies and trusts `X-Forwarded-Proto` only from the proxy ([deploy.md#nginx](deploy.md#nginx)).

### HSTS

`DJANGO_SECURE_HSTS_SECONDS` starts at 60. Raise it to `31536000` once HTTPS works everywhere; only then turn on `INCLUDE_SUBDOMAINS` and `PRELOAD` ([hstspreload.org](https://hstspreload.org/)).

## Admin lockout

django-axes locks a username and IP for 15 minutes after 5 failed admin logins (`AXES_*`). It ignores the login of the clients, which allauth limits to 5 failures in 5 minutes per address from any IP. A staff account that signs in as a browser client is also signed in to the admin on that host: it is the same session.

- Unlock: `python manage.py axes_reset_ip_username <ip> <email in lower case>`. The other `axes_reset` commands do not work with the cache handler.
- The admin never asks for a second factor, even with [MFA](auth/README.md#mfa) on: allauth's `secure_admin_login` needs the HTML login that `HEADLESS_ONLY` removes. Restrict its path at the proxy ([deploy.md#nginx](deploy.md#nginx)).

### Admin permissions

- Only superusers grant privileges or edit staff accounts.
- Grant `auth.change_group` to superusers only: staff could add permissions to their own group.

## Security events

The `apps.users.security` logger writes one JSON line per event with `security_event`, `user_id` and `request_id`, never the email, IP or token. What staff do to an account in the admin is in its history. `anonymize_user`, `hard_delete_user` and a user who ends their other sessions record nothing. Alert on bursts of `login_failed`, `login_rate_limited`, `current_password_rejected` and rejected codes, and on any `admin_locked_out`.

## Requests to other servers

- Give every call a timeout, and make it outside a transaction.
- A URL that a user chose can point at your own network, such as the metadata address of a cloud. Accept only hosts on a list and follow no redirects. If any host must do, send the request through a proxy that refuses private addresses ([OWASP: SSRF](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html)).

## Content Security Policy

`SECURE_CSP` in `base.py` protects the admin and Swagger UI: `default-src 'self'`, nonces for styles, no CDN. Override one view with `csp_override` ([Django: CSP](https://docs.djangoproject.com/en/stable/ref/csp/)).

## Recipe: encrypting sensitive fields

[cookbook/encrypted-fields.md](cookbook/encrypted-fields.md).
