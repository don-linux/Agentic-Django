# Security

OWASP Top 10 coverage: [owasp.md](owasp.md). Account threats and residual risks: [auth/threat-model.md](auth/threat-model.md).

## Production secrets

`config/settings/guards.py` (called at the end of `production.py`) refuses to start on example or weak values; the error names the variable, never the value. The guards import without production variables, so tests call them directly.

- `DJANGO_SECRET_KEY` and each `DJANGO_SECRET_KEY_FALLBACKS` entry: ≥50 characters, ≥5 distinct, no `change-me`, no `django-insecure-` prefix (marks the dev/test keys).
- `DJANGO_ADMIN_URL`: no `change-me`, not `admin/`, ends with `/`, does not start with a served path (`api/`, `_allauth/`, `static/`, `media/`, `health/`) because the admin is mounted first.
- `POSTGRES_PASSWORD`: non-empty, no placeholder (a `DATABASE_URL` may carry it, or none for peer auth). A `DATABASE_URL` `sslmode` must be `verify-full` (or `disable` on a private network) ([deploy.md#managed-postgresql-or-valkey](deploy.md#managed-postgresql-or-valkey)).
- `VALKEY_URL` + `VALKEY_PASSWORD` required: URL `redis://` or `rediss://` without credentials (`rediss://` needs `?ssl_cert_reqs=required`); password ≥32 characters, no quote, backslash or newline (Compose writes it into `valkey.conf`). `VALKEY_CACHE_DB` ≠ `VALKEY_BROKER_DB`.
- Celery: eager mode off, broker `redis://`/`rediss://`, a `rediss://` broker verifies (`ssl_cert_reqs=required`), hand-set `CELERY_BROKER_URL` included.
- `DJANGO_ALLOWED_HOSTS`: set; no `*`, example domain or `localhost` (`.invalid`/`.test` allowed for CI).
- `DJANGO_CSRF_TRUSTED_ORIGINS`, `CORS_ALLOWED_ORIGINS`: `https://` origins, no path, no example/localhost; may be empty. CORS = the browser frontend's origin; CSRF = only a staff tool writing with the session cookie (other clients use `X-Session-Token`, which CSRF does not cover).
- `DJANGO_DEFAULT_FROM_EMAIL`, `FRONTEND_URL`: real, non-example; `FRONTEND_URL` is `https://` ([email.md](email.md#how-it-works)).
- HSTS ramp stays valid ([HSTS](#hsts)).
- Argon2 cost meets an [OWASP Argon2id minimum](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html#argon2id) for its time cost, ≥8 KiB per lane ([deploy.md#capacity](deploy.md#capacity)).

Generate a key: `python -c "import secrets; print(secrets.token_urlsafe(50))"`.

### Secret files

Environment variables leak through `docker inspect`, `/proc/<pid>/environ` and child processes, so settings can read secrets from files ([ADR 0024](decisions/0024-secrets-may-come-from-files.md), [Compose secrets](https://docs.docker.com/compose/how-tos/use-secrets/)):

- `DJANGO_SECRETS_DIR=/run/secrets`; one file per variable, named exactly like it; surrounding whitespace is stripped; the same guards apply.
- A variable set both as a file and in `.env` stops startup: set each in one place.
- `POSTGRES_PASSWORD` and `VALKEY_PASSWORD` stay in `.env` (the PostgreSQL and Valkey services read them). Django-only secrets can move: `DJANGO_SECRET_KEY`, `DJANGO_SECRET_KEY_FALLBACKS`, `DJANGO_MAILER_PASSWORD`, `SENTRY_DSN`, S3 keys.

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

The host file must be readable by the image's `django` user (`DOCKER_PROD_USER_UID`, default 1000): `chown 1000 FILE && chmod 0400 FILE`, outside the checkout. Start with `docker compose -f docker/prod/compose.yaml -f docker/prod/compose.secrets.yaml up -d`.

## Rotating SECRET_KEY

`SECRET_KEY` signs session data (an `X-Session-Token` is a session key), keys the session auth hash, and signs everything via `django.core.signing`. Replacing it outright signs everyone out and discards pending verification and reset codes. To rotate without that:

1. Set the new key as `DJANGO_SECRET_KEY`; move the old one to `DJANGO_SECRET_KEY_FALLBACKS` (comma separated).
2. Deploy. A used session is re-signed and keeps its key, so app tokens do not change (`core.sessions.rekey_password_hash`). Each app request costs one more query while a fallback is set.
3. Wait at least `SESSION_ABSOLUTE_AGE` ([session lifetime](#session-lifetime)), longer if the project signs other long-lived values.
4. Remove the fallback and deploy.

After a leak, a fallback keeps whatever the attacker signed valid; skip it if that risk outweighs signing everyone out.

## Passwords

- Argon2id (`core/hashers.py`); PBKDF2 only verifies old hashes.
- Validators: Django's (similarity against `email` and `name`, which allauth's headless signup cannot apply to the first password), `core.password_validation.MaximumLengthValidator` (256, `password_too_long`; enforced when set, not in the hasher, so any login attempt is hashed and the body size bounds it).
- `CommonPasswordValidator` refuses the 20,000 most common [Pwned Passwords](https://haveibeenpwned.com/Passwords); the full corpus is not checked (an outside call per signup for little gain).
- `ContextWordsValidator` refuses a password containing a word of `PASSWORD_CONTEXT_WORDS` (`config/settings/base.py`, default the product name), ignoring case, separators and common swaps; words under 4 characters are skipped. Add company, domain and product names.
- Guessing and hashing load are limited by allauth's rate limits and host sizing ([deploy.md#capacity](deploy.md#capacity)), not by the length cap.

## Reauthentication

`ACCOUNT_REAUTHENTICATION_REQUIRED`: adding, removing or promoting an email answers 401 with a pending `reauthenticate` flow until `POST /_allauth/app/v1/auth/reauthenticate` (password, or an MFA code once the user has one) within `ACCOUNT_REAUTHENTICATION_TIMEOUT` (300 s). A fresh login does not count. Code reauthentication is off (no login-code email ships). Without this, a stolen token could take over the account through an email change and reset.

## Session lifetime

Each login is its own session (app token, or staff cookie). `core/sessions.py` ends it at whichever comes first:

- **Idle:** `SESSION_COOKIE_AGE`, 7 days. Last use is saved at most hourly (`SEEN_RESOLUTION`), so it may end up to an hour early.
- **Absolute:** `SESSION_ABSOLUTE_AGE`, 14 days from login; reauthentication does not extend it.

- An ended token is 410 under `/_allauth/`, 401 under `/api/`, and its row is deleted; an ended staff session is flushed before sign-in.
- A key Django could not have issued (non-`[a-z0-9]` or too long) is unknown before the cache or DB sees it (`core.session_store`; [Django #37478](https://code.djangoproject.com/ticket/37478)).
- End one user's sessions: admin "Sign out selected users" (`user_sign_out`; staff accounts only by a superuser). End everyone's: rotate `SECRET_KEY` without fallback. Password change/reset, logout and deactivation ([user-deletion/](user-deletion/README.md)) also end sessions.
- Values are within [NIST SP 800-63B-4](https://pages.nist.gov/800-63-4/sp800-63b/aal/) AAL1 (password only). With MFA, AAL2 asks 24 h overall and 1 h idle; money or health apps should shorten both in `config/settings/base.py`.

### Session list

`allauth.usersessions` keeps one row per session ([docs](https://docs.allauth.org/en/latest/usersessions/index.html)):

- Users list and end their own sessions: `GET`/`DELETE /_allauth/app/v1/auth/sessions`. No reauthentication before ending one (ASVS 7.5.2 [deviation](asvs.md#decisions-and-deviations)).
- Session ids are opaque: `apps.users.views.SessionsView` replaces allauth's view and uses a keyed hash of the session key (`apps/users/session_ids.py`) instead of the integer row pk ([ADR 0003](decisions/0003-public-uuidv7-ids.md)). Other ids get allauth's 400 `invalid_choice`. Rotating `SECRET_KEY` changes the ids.
- `user_deactivate`, `user_sign_out`, `user_reactivate` end each session named by the user's rows through allauth's adapter and the session engine, which deletes the cached copy before and again after the commit (`core/session_store.py`): a concurrent request could otherwise re-cache the row, and a cached copy alone authenticates. Never decode all sessions.
- Every session has a row: allauth records its logins; `core.sessions.SessionRecordMiddleware` records admin cookie sessions once per key.
- `USERSESSIONS_TRACK_ACTIVITY` stays off (a write per request); IP, user agent and "last seen" are the login's.
- Ended rows are purged on list read, next login, and daily `clear_usersessions` ([NEXT-STEPS.md#expired-sessions](NEXT-STEPS.md#expired-sessions)).
- `USER_SESSION_LIMIT` (10) live sessions per account; a login past it ends the oldest via `sessions_end` (`apps/users/session_limit.py`). Reason: allauth checks every row on each login and list read, one query each, unbounded ([API4:2023](https://owasp.org/API-Security/editions/2023/en/0xa4-unrestricted-resource-consumption/)). Ending the oldest never locks the owner out. ASVS 7.1.2 asks for this to be documented; no standard sets the number.
- Admin: read-only list, searched by email prefix or whole IP; deleting a row ends its session via `sessions_end`, superuser only.
- No `django.contrib.humanize`: only allauth's HTML pages use it.
- IP and user agent are personal data ([asvs.md#data-classification](asvs.md#data-classification)); anonymizing a user deletes the rows.

## Error tracking

Sentry is off unless `SENTRY_DSN` is set (`core.sentry.init_sentry`, from `production.py`; also `SENTRY_ENVIRONMENT`, `SENTRY_TRACES_SAMPLE_RATE` in `docker/prod/.env`). `core/sentry.py` spells out every `data_collection` category because the SDK defaults collect identity, cookies, bodies and task arguments.

- PII off: no user info, no cookies, client-location headers denied (`Forwarded`, `X-Real-IP`, `Via`); outgoing bodies, DB query data, GraphQL, AI and MCP data off.
- `scrub_event` replaces `SENSITIVE_HEADERS` (allauth's `X-Session-Token`, `X-Email-Verification-Key`, `X-Password-Reset-Key`, plus `Authorization`, `Cookie`, `X-CSRFToken`) with `[Filtered]`. **Add every new auth or secret header there.**
- Filtered at any depth and in every protocol shape (dict, pairs, raw string): body fields like `password`, `code`, `key`, `token`; any name containing `password`/`token`/`secret` or matching `SENSITIVE_NAMES` whole; URL credentials (up to the last `@` before the path), which covers the broker URL. A raw string that is neither JSON nor a form is sent as `[Filtered]`.
- A request's text form (`<WSGIRequest: GET '/path/?a=b'>`) has its query string filtered.
- `queues` stays off in `data_collection` (task arguments). `CeleryIntegration` is explicit, beat monitors off. `LoggingIntegration(level=None)`: Sentry logs bypass `before_send`.
- `RedisIntegration` disabled and `DjangoIntegration(cache_spans=False)`: both report cache keys, and a session's key contains its token.
- Spans (when `SENTRY_TRACES_SAMPLE_RATE` > 0) go through `scrub_span`.
- Blind spot: a secret under an innocuous name outside a URL, or inside an object's text form. Do not hold secrets in such variables in code that can raise.
- `_meta` and `modules` are not scrubbed. Events carry `X-Request-ID`.

## Valkey access

Valkey holds sessions (credentials) and pickled values: write access means signing in as anyone and code execution. Protect it like the database:

- No published port in `docker/prod/compose.yaml` (`core/tests/test_compose.py`); dev binds `127.0.0.1`.
- Always a password, never inside `VALKEY_URL` (settings add it in memory; Compose writes it to a tmpfs config file, not `ps`).
- Outside the compose network: `rediss://<host>:<port>?ssl_cert_reqs=required` (lowercase `required`, the value both clients read). Host-name checks cannot be turned off. Plain `redis://` to a host outside the private network is refused ([deploy.md#managed-postgresql-or-valkey](deploy.md#managed-postgresql-or-valkey)). A repeated URL parameter is judged by all values (the cache reads the first, the broker the last). `valkey://` is refused (redis-py and Celery don't speak it).
- Not in Sentry ([Error tracking](#error-tracking)).
- Task arguments are stored there and in the AOF: pass ids, never secrets ([tasks.md](tasks.md#writing-a-task)).
- The production command is a shell that writes the config, so the service sets uid 999 itself (the image only drops root for `valkey-server`).

## Valkey outages

`core.cache_backend.ValkeyCache` decides behaviour while Valkey (throttles, allauth limits, axes counters, sessions) is unreachable:

- **Reads and writes fail open** (empty cache): limits stop counting; only Argon2 slows brute force. Treat an outage as urgent. `add` returns `True`, else allauth would 429 every login.
- **Loud:** one WARNING per process per 30 s on `core.cache` (Sentry breadcrumb). `GET /health/` is 503 `cache unavailable`; `/health/live/` stays 200.
- **Deletes raise** (`delete`, `delete_many`, `clear`): a value that could not be removed must not look removed. Deactivation rolls back. Logout and ending a session answer 500 and change nothing: `core.session_store` removes the cached copy before the row (Django's `cached_db` does the reverse, so the token would come back after the outage). Clients retry. A password change fails the same way inside a transaction, keeping the old password (`apps/users/views.py`).
- **Exception:** `delete` of allauth's `allauth:rl:` and axes' `axes-` keys fails open, or every login would 500.
- **Timeouts:** 1 s connect and socket (`VALKEY_CONNECT_TIMEOUT`, `VALKEY_SOCKET_TIMEOUT`). After a failure each process skips Valkey for 5 s (`core.cache_backend.Breaker`, `RETRY_AFTER`), then one call retries, so a request waits once rather than per cache call. Logouts may 500 for those seconds after recovery.

## HTTPS

- Production redirects to HTTPS (`DJANGO_SECURE_SSL_REDIRECT`), names cookies `__Host-sessionid`/`__Host-csrftoken` (`Secure`), and trusts `X-Forwarded-Proto` (`SECURE_PROXY_SSL_HEADER`), safe only while Gunicorn is reachable through the proxy alone ([deploy.md#proxy](deploy.md#proxy)).
- [`__Host-`](https://datatracker.ietf.org/doc/html/draft-ietf-httpbis-rfc6265bis#name-cookie-name-prefixes) requires `Path=/` and no `Domain`: keep `SESSION_COOKIE_DOMAIN`/`PATH` and `CSRF_COOKIE_DOMAIN`/`PATH` at Django's defaults.

### HSTS

- `DJANGO_SECURE_HSTS_SECONDS` starts at 60. Raise to `31536000` once HTTPS works everywhere; only then `DJANGO_SECURE_HSTS_INCLUDE_SUBDOMAINS` and `DJANGO_SECURE_HSTS_PRELOAD` (preload is hard to leave).
- Production refuses max-age ≤ 0, either flag below a year, preload without includeSubDomains. It silences `security.W005`/`W021` while each flag is off, so `check --deploy --fail-level WARNING` passes at every step.

## Exception reports

`SafeExceptionReporterFilter` hides settings containing `PASS`, `KEY`, `SECRET`, `TOKEN`; the template adds `BROKER` (broker URL embeds the Valkey password), `DSN` (Sentry key) and an entry named exactly `username` (some SMTP providers use the token as username, [email.md](email.md#choosing-a-provider)). Request cookies and auth headers are hidden too (`core/tests/test_error_report_email.py`).

## Admin lockout

django-axes guards only the admin login: 5 failures per username + IP lock that pair for 15 minutes (`AXES_*` in `base.py`).

- `AxesStandaloneBackend` is first in `AUTHENTICATION_BACKENDS` (refuses before the password check); `AxesMiddleware` is last (lockout → 429).
- `AXES_WHITELIST_CALLABLE = core.admin_lockout.is_outside_admin`: otherwise allauth's JSON login could get a plain-text 429 and API failures could lock the admin.
- The admin form posts `username`, holding the email.

### Admin permissions

- The API session cookie and docs accept staff or superusers (a superuser without `is_staff` can use them, not the admin).
- Only superusers grant or remove privileges. For non-superuser staff the user admin shows privilege fields read-only, refuses to edit any staff/superuser account or set its password, and its bulk actions skip them.
- Gap in Django's group admin: `auth.change_group` lets staff add permissions to their own group. Grant it to superusers only.
- allauth email addresses are read-only in the admin (change them on the user page, which keeps `User.email` primary via `user_primary_email_sync`). "Mark selected addresses as verified" needs `account.change_emailaddress`, sends `email_confirmed` (anonymizing squatter accounts, [auth/threat-model.md#squatted-addresses](auth/threat-model.md#squatted-addresses)) and names addresses it could not verify.

## Security events

The `apps.users.security` logger (`apps/users/signals.py`), one JSON line each with `security_event`, `user_id` (public id, or `-`) and `request_id`:

- INFO: `login`, `logout`, `signup`, `password_changed`, `password_set`, `password_reset`, `email_added`, `email_confirmed`, `email_changed`, `email_removed`, `reauthenticated`, `unverified_account_anonymized`.
- WARNING (alert level): `login_failed`, `login_rate_limited`, `admin_locked_out`, `permission_denied`, `email_verification_code_rejected`, `password_reset_code_rejected`, `current_password_rejected`.

```json
{"level": "WARNING", "logger": "apps.users.security", "message": "Security event login_failed for user 0196f0c8-5b8e-7c1a-9d2e-3f4a5b6c7d8e", "security_event": "login_failed", "user_id": "0196f0c8-5b8e-7c1a-9d2e-3f4a5b6c7d8e", "request_id": "..."}
```

- Never the email, password, IP or token; only the event name and a UUID, so client input cannot forge a line (CWE-117).
- `user_login_failed` covers API logins, reauthentication and admin. `AccountAdapter.pre_authenticate` logs `login_rate_limited` (allauth refuses before any backend). `admin_locked_out` comes from axes' `user_locked_out`.
- `permission_denied` is any 403, via `core.access_denied.AccessDeniedMiddleware` watching the final status. Hidden-object 404s are not logged, on purpose.
- Rejected codes come from allauth's signals (3 attempts per code). `current_password_rejected` is logged by `apps.users.views.PasswordChangeView` (allauth sends no signal).
- Alerting is the log pipeline's job: bursts of `login_failed`, `login_rate_limited`, `current_password_rejected` or rejected codes, per `user_id` or across many, and any `admin_locked_out`.

## Post-quantum cryptography

- Argon2id, HMAC-SHA256 under a ≥50-character `SECRET_KEY` (sessions, auth hash, signing) and random tokens/codes are quantum-safe. No JWT or public-key signature is used.
- Browser TLS ends at the host's nginx, hybrid `X25519MLKEM768` with OpenSSL ≥ 3.5 ([cookbook/post-quantum.md#tls-on-the-host](cookbook/post-quantum.md#tls-on-the-host)).
- For additions: AES-256-GCM at rest, HPKE + ML-KEM to encrypt for others, ML-DSA to sign for third parties, HMAC for self-issued tokens ([cookbook/post-quantum.md](cookbook/post-quantum.md)).

## Recipe: encrypting sensitive fields

AES-256-GCM at rest plus a search hash: [cookbook/encrypted-fields.md](cookbook/encrypted-fields.md).

## Content Security Policy

Django's built-in CSP (`SECURE_CSP` in `base.py`) protects the staff HTML pages: the admin and, outside production, Swagger UI.

- `default-src 'self'`, `script-src 'self'`, `object-src 'none'`, no `<base>`, forms to self, `frame-ancestors 'none'`, `img-src 'self' data:` (Swagger icons).
- `style-src 'self' 'nonce-…'`, never `'unsafe-inline'`: Django 6.1's admin puts the nonce on its tags when `django.template.context_processors.csp` is on ([release notes](https://docs.djangoproject.com/en/6.1/releases/6.1/#csp)); verified in a browser ([zap.md#csp-in-a-browser](zap.md#csp-in-a-browser)).
- Swagger: Ninja's view keeps settings in a JSON data block and loads assets from `/static/ninja/`; never from a CDN ([ADR 0023](decisions/0023-no-swagger-ui-in-production.md)).
- Another policy for one view: `csp_override({...})` (replaces the whole policy); one inline script: `CSP.NONCE` in `script-src` + `nonce="{{ csp_nonce }}"`.
- `core/tests/http/test_csp.py` and `core/tests/ninja/test_csp.py` pin the policies.
- `WHITENOISE_ALLOW_ALL_ORIGINS = False`: static files send no `Access-Control-Allow-Origin` (`core/tests/http/test_cors.py`).
- nginx sets a stricter policy for `/media/` ([NEXT-STEPS.md](NEXT-STEPS.md)).
