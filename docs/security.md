# Security

Account threats: [auth/threat-model.md](auth/threat-model.md). Run an OWASP Top 10, ASVS 5.0 and ZAP review for your own endpoints ([OWASP ASVS](https://owasp.org/www-project-application-security-verification-standard/)).

## Production secrets

`config/settings/guards.py` refuses to start on example or weak values, naming the variable, never the value:

- `DJANGO_SECRET_KEY` (and fallbacks): at least 50 characters, no `change-me` or `django-insecure-`. Generate: `python -c "import secrets; print(secrets.token_urlsafe(50))"`.
- `DJANGO_ADMIN_URL`: not `admin/` (any case), no leading `/`, ends with `/`, and no whitespace, `?`, `#` or `..`.
- `POSTGRES_PASSWORD`, `VALKEY_PASSWORD` (32+ characters): set, no placeholder.
- `DJANGO_ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`, `DJANGO_CSRF_TRUSTED_ORIGINS`, `FRONTEND_URL`, `DJANGO_DEFAULT_FROM_EMAIL`: no `*`, example domain or localhost; origins are `https://`.
- Network database and Valkey connections verify TLS ([deploy.md#managed-postgresql-or-valkey](deploy.md#managed-postgresql-or-valkey)).
- Argon2 cost at or above the [OWASP minimum](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html#argon2id).

### Secret files

To keep secrets out of `docker inspect`, set `DJANGO_SECRETS_DIR=/run/secrets` and mount one file per variable ([Compose secrets](https://docs.docker.com/compose/how-tos/use-secrets/)). A variable set in both places stops startup. `POSTGRES_PASSWORD` and `VALKEY_PASSWORD` stay in `.env`.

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

`chown 1000 FILE && chmod 0400 FILE`, then `docker compose -f docker/prod/compose.yaml -f docker/prod/compose.secrets.yaml up -d`.

## Rotating SECRET_KEY

1. Set the new key as `DJANGO_SECRET_KEY` and the old one in `DJANGO_SECRET_KEY_FALLBACKS`.
2. Deploy, and wait at least `SESSION_ABSOLUTE_AGE` (14 days).
3. Remove the fallback and deploy.

After a leak, skip the fallback: everyone is signed out.

## Passwords

- Argon2id (`core/hashers.py`); Django's validators plus a 256-character maximum and `PASSWORD_CONTEXT_WORDS` (add your company and product names).
- Rate limits come from allauth and host sizing ([deploy.md#capacity](deploy.md#capacity)).
- allauth strips spaces around a password, a deviation from ASVS V6.2.8; `apps/users/tests/http/test_password_whitespace.py` fails if that changes.

## Reauthentication

Adding, removing or promoting an email needs the password again within 300 s (`ACCOUNT_REAUTHENTICATION_REQUIRED`), so a stolen token cannot take over the account.

## Session lifetime

Each login is a session that ends after 7 days idle or 14 days total (`core/sessions.py`), on logout, password change or reset, and deactivation. An ended token answers 410 under `/_allauth/` and 401 under `/api/`. Shorten both for money or health data ([NIST SP 800-63B](https://pages.nist.gov/800-63-4/sp800-63b.html)).

### Session list

- Users list and end their own sessions: `GET`/`DELETE /_allauth/{app,browser}/v1/auth/sessions` ([allauth usersessions](https://docs.allauth.org/en/latest/usersessions/index.html)).
- At most `USER_SESSION_LIMIT` (10) live sessions; a new login ends the oldest.
- Admin: "Sign out selected users"; a daily `clear_usersessions` purges ended rows ([NEXT-STEPS.md#expired-sessions](NEXT-STEPS.md#expired-sessions)).

## Error tracking

Sentry is off until `SENTRY_DSN` is set (`core/sentry.py`).

- Never collected from a request, a query or a task: the user, cookies, bodies, query strings, local variables, arguments, SQL parameters and cache keys. Of the request headers, only `SENT_HEADERS` keep their value.
- Filtered: values under a secret name (`password`, `token`, `email`, `code`...) and the credentials of URLs, in log extras, breadcrumbs and messages.
- Sent as written: every other log extra, and exception and log messages. A database error can quote an email address, and Celery logs the whole body of a task it does not know, so never put personal data or secrets in them, and keep Sentry's own [data scrubbing](https://docs.sentry.io/security-legal-pii/scrubbing/) on.

## Exception reports

Django's report filter also hides settings named `BROKER`, `DSN` and `username`, plus cookies and auth headers.

## Valkey access

Valkey holds cached values, which Django unpickles, the rate limits, the admin lockout and the task queue: write access means running code in Django.

- No published port in production; always a password, never inside `VALKEY_URL`.
- Outside the Compose network: `rediss://<host>:<port>?ssl_cert_reqs=required`.
- Pass ids to tasks, never secrets.

## Valkey outages

- Reads and writes fail open (rate limits and the admin lockout stop counting): treat an outage as urgent. `/health/` answers 503.
- Sign-in, sessions and logout keep working: they are in PostgreSQL.
- Deletes do nothing: a value that should be gone is served again, until its TTL ends, once Valkey is back.
- 1 s timeouts, then each process skips Valkey for 5 s and logs one warning.

## HTTPS

Production redirects to HTTPS, uses `__Host-` cookies and trusts `X-Forwarded-Proto` only from the proxy ([deploy.md#proxy](deploy.md#proxy)).

### HSTS

`DJANGO_SECURE_HSTS_SECONDS` starts at 60. Raise it to `31536000` once HTTPS works everywhere; only then turn on `INCLUDE_SUBDOMAINS` and `PRELOAD` ([hstspreload.org](https://hstspreload.org/)).

## Admin lockout

django-axes locks a username and IP for 15 minutes after 5 failed admin logins (`AXES_*`). It ignores the login of the clients, which allauth limits to 5 failures in 5 minutes per address from any IP. A staff account that signs in as a browser client is also signed in to the admin on that host: it is the same session.

- Unlock: `python manage.py axes_reset_ip_username <ip> <email in lower case>`. The other `axes_reset` commands do not work with the cache handler.
- The admin never asks for a second factor, even with [MFA](auth/README.md#mfa) on: allauth's `secure_admin_login` needs the HTML login that `HEADLESS_ONLY` removes. Restrict its path at the proxy ([NEXT-STEPS.md#nginx](NEXT-STEPS.md#nginx)).

### Admin permissions

- Only superusers grant privileges or edit staff accounts.
- Grant `auth.change_group` to superusers only: staff could add permissions to their own group.

## Security events

The `apps.users.security` logger writes one JSON line per event with `security_event`, `user_id` and `request_id`, never the email, IP or token. What staff do to an account in the admin is in its history; `anonymize_user` and `hard_delete_user` record nothing. Alert on bursts of `login_failed`, `login_rate_limited`, `current_password_rejected` and rejected codes, and on any `admin_locked_out`.

## Content Security Policy

`SECURE_CSP` in `base.py` protects the admin and Swagger UI: `default-src 'self'`, nonces for styles, no CDN. Override one view with `csp_override` ([Django: CSP](https://docs.djangoproject.com/en/stable/ref/csp/)).

## Recipe: encrypting sensitive fields

[cookbook/encrypted-fields.md](cookbook/encrypted-fields.md). Post-quantum notes: [cookbook/post-quantum.md](cookbook/post-quantum.md).
