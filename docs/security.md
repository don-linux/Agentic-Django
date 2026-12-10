# Security

How each OWASP Top 10 and API Security Top 10 item is covered: [owasp.md](owasp.md).

Threats to signup, login, codes, sessions and email changes, with their mitigations and residual risks: [auth/threat-model.md](auth/threat-model.md).

## Production secrets

The production container refuses to start while a secret still has an example or weak value (`config/settings/guards.py`, called at the end of `config/settings/production.py`):

- `DJANGO_SECRET_KEY` and every `DJANGO_SECRET_KEY_FALLBACKS` entry need at least 50 characters, 5 different characters, no `change-me`, and no `django-insecure-` prefix (that prefix marks the development and test keys in `local.py` and `test.py`).
- `DJANGO_ADMIN_URL` must not contain `change-me`, must not be `admin/`, must end with `/`, and must not start with a path the app serves (`api/`, `_allauth/`, `static/`, `media/`, `health/`): `config/urls.py` mounts the admin first, so it would hide those routes.
- `POSTGRES_PASSWORD` must not be empty or contain `change-me` (placeholders are matched in any case). A `DATABASE_URL` may carry the password instead, or none at all for peer authentication.
- `VALKEY_URL` and `VALKEY_PASSWORD` are both required. The URL starts with `redis://` or `rediss://` and carries no credentials; a `rediss://` URL must end with `?ssl_cert_reqs=required`. The password has at least 32 characters, no `change-me`, and no quote, backslash or line break (Compose writes it into `valkey.conf`). `VALKEY_CACHE_DB` and `VALKEY_BROKER_DB` must differ.
- A `DATABASE_URL` with an `sslmode` must verify the server: `verify-full`, or `disable` on a private network; `allow`, `prefer`, `require` and `verify-ca` are refused ([deploy.md#managed-postgresql-or-valkey](deploy.md#managed-postgresql-or-valkey)).
- Celery must reach a real worker: eager mode off, and a broker on `redis://` or `rediss://`. A `rediss://` broker must verify the certificate (`ssl_cert_reqs=required`), also when `CELERY_BROKER_URL` is set by hand.
- `DJANGO_ALLOWED_HOSTS` must be set, and no entry may contain `*` or be an example domain (`example.com`, `example.org`, `example.net` or a subdomain of one) or `localhost`. Reserved test names (`.invalid`, `.test`) are accepted, for CI and tests.
- Each `DJANGO_CSRF_TRUSTED_ORIGINS` and `CORS_ALLOWED_ORIGINS` entry is an `https://` origin with no path, not an example domain or `localhost`. `CORS_ALLOWED_ORIGINS` is the browser frontend's origin, like `FRONTEND_URL`. `DJANGO_CSRF_TRUSTED_ORIGINS` names only the origin of a staff tool that writes with the session cookie: the API takes the cookie from staff and superusers only, and every other client sends `X-Session-Token`, which CSRF does not apply to. Both may stay empty.
- `DJANGO_DEFAULT_FROM_EMAIL` and `FRONTEND_URL` must be real: not empty, not an example domain, and `FRONTEND_URL` uses `https://` ([email.md](email.md#how-it-works)).
- HSTS must stay valid as it ramps ([HSTS](#hsts)).
- The Argon2 cost must meet one of the [OWASP Password Storage](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html#argon2id) minimums for Argon2id (19456 KiB with `DJANGO_ARGON2_TIME_COST` 2, 47104 KiB with 1, down to 7168 KiB with 5), with at least 8 KiB per lane (`DJANGO_ARGON2_PARALLELISM`), so a typo in `DJANGO_ARGON2_MEMORY_COST_KIB` cannot leave the hashes cheap to crack ([deploy.md#capacity](deploy.md#capacity)).

The error names the variable and never prints its value. Generate a key with:

```bash
python -c "import secrets; print(secrets.token_urlsafe(50))"
```

The guards in `config/settings/guards.py` import without any production variable, so tests can call them directly, and their messages name the variable without ever printing its value.

### Secret files

A secret in an environment variable can be read by anything that inspects the container (`docker inspect`, `/proc/<pid>/environ`) and is inherited by every child process. Django can read its secrets from files instead ([decisions/0024](decisions/0024-secrets-may-come-from-files.md)):

- Set `DJANGO_SECRETS_DIR` to a directory, for example `/run/secrets`, where Docker Compose mounts its secrets ([Docker: secrets in Compose](https://docs.docker.com/compose/how-tos/use-secrets/)).
- Name each file exactly like its variable: `DJANGO_SECRET_KEY`, `DJANGO_MAILER_PASSWORD`. Whitespace around the value, a final newline included, is removed. The same guards apply.
- Set each variable in one place only. Remove it from `docker/prod/.env` when its file is added: a variable set both ways stops startup and names the variable.
- Keep `POSTGRES_PASSWORD` and `VALKEY_PASSWORD` in `.env`: the PostgreSQL and Valkey services of `docker/prod/compose.yaml` read them from there too. `DJANGO_SECRET_KEY`, `DJANGO_SECRET_KEY_FALLBACKS`, `DJANGO_MAILER_PASSWORD`, `SENTRY_DSN` and the S3 keys are read only by Django and can move.

A Compose override for django, the worker and beat, beside `docker/prod/compose.yaml`:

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

Compose bind-mounts the host file as it is, so it must be readable by the image's `django` user (`DOCKER_PROD_USER_UID`, 1000 by default): `chown 1000 DJANGO_SECRET_KEY && chmod 0400 DJANGO_SECRET_KEY`, in a folder outside the checkout. Start with both files: `docker compose -f docker/prod/compose.yaml -f docker/prod/compose.secrets.yaml up -d`.

## Rotating SECRET_KEY

`SECRET_KEY` signs the data of every session (allauth's `X-Session-Token` is a session key, so its data lives in a signed session), keys the hash that ties each signed-in session to its user's password, and signs every other value signed with `django.core.signing`. Replacing it outright signs everyone out and discards the pending email verification and password reset codes, which are random codes kept in the pending flow's session. To rotate it without that, for example after a leak:

1. Generate a new key.
2. Set it as `DJANGO_SECRET_KEY` and move the old one to `DJANGO_SECRET_KEY_FALLBACKS` (comma separated if there are several).
3. Deploy. New values are signed with the new key; values signed with the old key are still accepted. A session used now is re-signed with the new key, and keeps its key: an app's `X-Session-Token` does not change (`core.sessions.rekey_password_hash`; Django alone would move the session to a new key that no API response returns). While a fallback is set, each app request costs one more query.
4. Wait at least `SESSION_ABSOLUTE_AGE` (two weeks by default, [session lifetime](#session-lifetime)): a session not used by then has ended anyway. Wait longer if your project keeps other values signed with `django.core.signing`.
5. Remove the old key from `DJANGO_SECRET_KEY_FALLBACKS` and deploy again.

After a leak, a fallback also keeps whatever the attacker signed valid until it is removed. If that risk is higher than signing everyone out, skip the fallback.

## Passwords

Passwords are hashed with Argon2id (`core/hashers.py`), which quantum computers do not threaten beyond a generic speedup ([post-quantum](#post-quantum-cryptography)), and every new password goes through Django's validators (the similarity validator compares it with the user's `email` and `name`; allauth's headless signup does not pass it a user, so the check applies to a password change and a reset, not to the first password) plus `core.password_validation.MaximumLengthValidator`, which refuses more than 256 characters (`password_too_long`). The cap applies when a password is set, not inside the hasher, so a login attempt of any length is still hashed; `DATA_UPLOAD_MAX_MEMORY_SIZE` bounds the body. The cap only stops absurd inputs: the cost of a hash comes from `DJANGO_ARGON2_MEMORY_COST_KIB`, whatever the length, and a login for an unknown email still runs one full hash. What limits password guessing and hashing load is allauth's login rate limits and the host sizing in [deploy.md#capacity](deploy.md#capacity).

Two more checks apply to every new password, the first one included:

- **Breached passwords.** Django's `CommonPasswordValidator` refuses the 20,000 most common passwords of the [Have I Been Pwned Pwned Passwords](https://haveibeenpwned.com/Passwords) corpus (v6, [Royce Williams' list](https://gist.github.com/roycewilliams/226886fd01572964e1431ac8afc999ce)). The full corpus is not checked: it needs a call to an outside service on every signup, and beyond the top tens of thousands it mostly refuses passwords nobody guesses first.
- **The service's own names.** `core.password_validation.ContextWordsValidator` refuses a password that contains a word of `PASSWORD_CONTEXT_WORDS` (`config/settings/base.py`): by default the product name, `DJANGO_EMAIL_SIGNATURE_NAME`. Case, separators and common swaps (`0` for `o`, `@` for `a`, `$` for `s`) are ignored, so `Pr0ject-2026!` contains `Project`; words shorter than 4 characters are skipped. Add the product's other names, the company's and the domain's to the tuple.

## Reauthentication

`ACCOUNT_REAUTHENTICATION_REQUIRED` is on: adding, removing or promoting an email answers 401 with a pending `reauthenticate` flow until the client sends the password to `POST /_allauth/app/v1/auth/reauthenticate`, or an MFA code once the user has an authenticator. Reauthentication by an emailed code is off (`ACCOUNT_REAUTHENTICATION_METHODS`): the template ships no login-code email. A fresh login does not count; only an explicit reauthentication does, for `ACCOUNT_REAUTHENTICATION_TIMEOUT` (300 seconds). Without it, a stolen `X-Session-Token` could add an attacker's address, verify it, make it primary and then reset the password.

## Session lifetime

Each login is its own session: an `X-Session-Token` for an app, the session cookie for staff in the admin (and in Swagger UI outside production). An account may hold any number of them at once, one per device or client. `core/sessions.py` ends a signed-in session at whichever limit comes first:

- **Idle timeout:** `SESSION_COOKIE_AGE`, 7 days without a request.
- **Absolute lifetime:** `SESSION_ABSOLUTE_AGE`, 14 days after the login, however active the session is. A reauthentication does not extend it; only a new login starts a new session.

A session records its login time and the time it was last used. A request saves the last use at most once an hour (`SEEN_RESOLUTION`), so the idle timeout can end a session up to an hour early, and an active session costs one write an hour instead of one per request. An ended token answers 410 under `/_allauth/` (allauth's answer for an expired session) and 401 under `/api/`, and its row is deleted; an ended staff session is flushed before Django signs the request in.

A token or session cookie that Django could not have issued (a character outside lowercase letters and digits, or longer than the `session_key` column) is treated as unknown before the cache or the database sees it (`core.session_store`): 401 under `/api/`, no session on a page. Django checks only the length, so a space or a control character used to reach the cache (a `CacheKeyWarning` per request) and a NUL reached PostgreSQL ([Django #37478](https://code.djangoproject.com/ticket/37478)).

To end a user's sessions without deactivating the account, a staff member with `change` permission on users runs "Sign out selected users" in the admin (`user_sign_out` in `apps/users/services.py`); only a superuser may do it for staff accounts. To end everyone's sessions at once, rotate `SECRET_KEY` without keeping the old one in `DJANGO_SECRET_KEY_FALLBACKS` ([Rotating SECRET_KEY](#rotating-secret_key)). Changing a password ends the user's other sessions (Django's session auth hash).

Why these values: a phone app should not ask for the password every day, while a stolen token must stop working on its own. Two weeks is Django's default cookie age, so no session lives longer than it did before the limits; a week without use is enough to say a device was put away. Both are within NIST SP 800-63B-4 for a password alone (AAL1: reauthenticate at least every 30 days, no inactivity limit). With MFA on, NIST's AAL2 asks for 24 hours overall and 1 hour of inactivity ([NIST: reauthentication](https://pages.nist.gov/800-63-4/sp800-63b/aal/)), and shorter limits suit an app that handles money or health data; change both settings in `config/settings/base.py`. The other ways a session ends: logout, a password change or reset (every session of the account), deactivation ([user-deletion/](user-deletion/README.md)), and rotating `SECRET_KEY` without a fallback (every session of every account).

### Session list

`allauth.usersessions` keeps one row per signed-in session, with the user, the IP address and the user agent of the login ([allauth: user sessions](https://docs.allauth.org/en/latest/usersessions/index.html)):

- **A user lists and ends their own sessions:** `GET /_allauth/app/v1/auth/sessions`, and `DELETE` with the ids of the sessions to end. allauth asks for no reauthentication before ending one, which ASVS 7.5.2 wants ([asvs.md](asvs.md#decisions-and-deviations)).
- **A session's id is opaque.** allauth would name it by the primary key of its `UserSession` row, an integer that counts every login of every account ([ADR 0003](decisions/0003-public-uuidv7-ids.md)). `apps.users.views.SessionsView` replaces allauth's view on that path and lists the same payload with `id` a keyed hash of the session key (`apps/users/session_ids.py`: 32 hex characters, the same for a session on every request). `DELETE` takes those ids and answers allauth's 400 `invalid_choice` for any other, an integer row key and another user's id included. The session key itself, which is the `X-Session-Token`, is never listed. Rotating `SECRET_KEY` changes the ids, as it ends every session that has no fallback key.
- **Signing a user out reads only that user's sessions.** `user_deactivate`, `user_sign_out` and `user_reactivate` end each session the rows name through allauth's adapter and the session engine, which drops the cached copy too, again after the commit (`core/session_store.py`): until then a request with the ended token still reads the row and would cache it again, and a cached copy alone signs the token in. They do not decode every unexpired session of every user, which took 2.6 s for one sign-out with 50,000 sessions.
- **Every session has its row.** allauth records each login it performs, which covers every app token. The admin logs in through Django, and Django gives a session a new key when its user changes the password there, so `core.sessions.SessionRecordMiddleware` records a signed-in cookie session once per key, from the response of the request that made it.
- **No write per request.** `USERSESSIONS_TRACK_ACTIVITY` keeps allauth's default, off: it would update the row on every authenticated request. The IP address and user agent shown are those of the login, and "last seen" is the login time; when the session was really last used is in the session itself ([Session lifetime](#session-lifetime)).
- **Rows of ended sessions** are removed when the list is read, at the user's next login, and daily by `clear_usersessions` ([NEXT-STEPS.md#expired-sessions](NEXT-STEPS.md#expired-sessions)).
- **At most `USER_SESSION_LIMIT` (10) live sessions per account.** An allauth login past it ends the oldest sessions, by login time, through `sessions_end` (`apps/users/session_limit.py`); ended sessions do not count. The reason is a cost allauth leaves unbounded: at every allauth login and every read of the session list, `allauth.usersessions` checks each of the user's rows, one query per session (`UserSession.objects.purge_and_list`, allauth 65.23.0 and its main branch; no setting or adapter method bounds it). Measured before the limit: a login was 21 queries with no other session and 61 with 40. Without a limit, any account holder could log in every few seconds and make each login, and the list, cost one more query per login of the last two weeks ([API4:2023](https://owasp.org/API-Security/editions/2023/en/0xa4-unrestricted-resource-consumption/)). No standard sets the number: ASVS 5.0 7.1.2 asks that it and the behavior at the maximum be documented, the [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html#simultaneous-session-logons) leaves it to the application and names ending the previous session as one way, and [NIST SP 800-63B-4](https://pages.nist.gov/800-63-4/sp800-63b/session/) sets no limit. Ten covers a person's phones, tablets and browsers, and keeps every login bounded: 22 queries plus one per live session, and 6 more when it ends the oldest, 38 at the limit (measured). Ending the oldest, rather than refusing the login, never locks the owner out; change the value in `config/settings/base.py`.
- **In the admin** the list is read-only and searched by the start of the user's email or a whole IP address. Deleting a row there ends its session through `apps.users.services.sessions_end`, and only a superuser may: allauth's own admin deleted the row alone, which left the session working and out of reach of every sign-out, and its search asked for a `username` this user model does not have.
- The template does not add `django.contrib.humanize`, which allauth's install guide lists: only allauth's HTML pages use it, and `HEADLESS_ONLY` serves none.

The IP address and user agent are personal data, kept while the session lives ([asvs.md#data-classification](asvs.md#data-classification)); anonymizing a user ends their sessions and deletes the rows.

## Error tracking

Sentry is off unless `SENTRY_DSN` is set (`config/settings/production.py` calls `core.sentry.init_sentry`). When it is on:

- PII off: `data_collection` sets `user_info` off, cookies off, and a denylist of the headers and query parameters that tell who or where a client is (`Forwarded`, `X-Real-IP`, `Via`). The SDK's defaults collect user identity, cookies, request bodies and task arguments, so every category is spelled out in `core/sentry.py`: the bodies of the requests and responses the app makes, database query data, GraphQL, AI and MCP data are off too.
- Credential headers are replaced with `[Filtered]`: allauth headless's `X-Session-Token`, `X-Email-Verification-Key`, and `X-Password-Reset-Key`, plus `Authorization`, `Cookie`, and `X-CSRFToken`. The SDK filters most of them by name (`token`, `key`, `auth`, `session`, `csrf`); `scrub_event` filters the list in `SENSITIVE_HEADERS` whatever the SDK knows.
- Body fields such as `password`, `code`, `key`, and `token` are filtered at any depth, and cookies are dropped.
- Headers, query strings and bodies are filtered in every shape the Sentry protocol allows them: a dict, a list of `[name, value]` pairs, or a raw string. A raw JSON object or list, or a form (`a=b&password=...`), is filtered by name and sent unchanged when nothing was filtered. Any other raw string is sent as `[Filtered]`: nothing shows that it holds no secret.
- In every part of an event (local variables, exception and log messages, breadcrumbs, task data), a value whose name contains `password`, `token` or `secret` is filtered (`api_token`, `DB_PASSWORD`), and so is a value with one of the names in `SENSITIVE_NAMES`, matched whole (`api_key`, `credentials`, `sessionid`, `remote_addr`, the credential headers and body fields). The credentials of every URL are masked: `redis://:<password>@host` is sent as `redis://[Filtered]@host`. The Celery broker URL carries the Valkey password, so this covers it under any variable name.
- A local variable that holds the request is sent as its text form, `<WSGIRequest: GET '/path/?a=b'>`, which carries the query string past `data_collection`. `scrub_event` replaces that query string with `[Filtered]` in every such text, also when the SDK cut the value short, and keeps the method and path.
- Task arguments are never sent: `data_collection` has `queues` off, so a task's event carries its name and nothing else.
- Log records reach Sentry only as breadcrumbs (from INFO) and as events (from ERROR). The SDK can also send them as Sentry logs, a channel that `before_send` does not see, so `LoggingIntegration(level=None)` turns it off.
- What the filter cannot see: a secret under a name without those words and outside a URL, or inside the text form of an object. Do not hold secrets in such variables in code that can raise.
- Events carry the request id (`X-Request-ID`), a task's events included, so a Sentry event matches its log lines.

Every new custom authentication or secret header must be added to `core.sentry.SENSITIVE_HEADERS`.

How the filter works in detail:

- URL credentials (`redis://:<password>@host`, `https://user:password@host`) are stripped up to the last `@` before the path, so an email inside a path stays.
- `_meta` and `modules` are not scrubbed (`pytokens` is a package name, not a token).
- `CeleryIntegration` is listed explicitly and its beat monitors stay off. Never set `data_collection["queues"]` to `True`: it would send task arguments.
- Tracing is off until `SENTRY_TRACES_SAMPLE_RATE` is above `0.0`. Spans go through `scrub_span` (`before_send_span`), which filters their name and attributes the same way; a span cannot be dropped there. `DjangoIntegration(cache_spans=False)`: cache spans are on by default, and a cache span carries the cache key.

Set `SENTRY_DSN` (and optionally `SENTRY_ENVIRONMENT` and `SENTRY_TRACES_SAMPLE_RATE`) in `docker/prod/.env`; with an empty DSN nothing is sent.

## Valkey access

Valkey holds the sessions, which are credentials, and values that Django reads back with pickle. Whoever can write to it can sign in as any user and run code in the django container, so it is protected like the database:

- **No published port.** In `docker/prod/compose.yaml` only the services of the compose project reach it, and `core/tests/test_compose.py` fails if a port is added. Development publishes it on `127.0.0.1` only.
- **A password, always.** Production refuses to start without `VALKEY_PASSWORD` (32 characters or more). It never goes inside `VALKEY_URL`: settings add it in memory, and error reports and Celery print it masked. Compose writes it to a config file on a tmpfs, so it does not show in `ps`.
- **TLS outside the compose network.** For a managed Valkey, or one on another host, use `rediss://<host>:<port>?ssl_cert_reqs=required`. `rediss://` turns TLS on. `ssl_cert_reqs=required` makes the Celery broker verify the server's certificate: without it the broker would connect without verifying and only log a warning, so production refuses to start. The check covers `VALKEY_URL` and a `CELERY_BROKER_URL` set by hand, and accepts only the lowercase value `required`, the one both clients understand. A URL that turns the host name check off (`ssl_check_hostname=false`, or `0`, `f`, `n`, `no`, which the cache reads the same way) is refused too: a certificate would pass whatever server it was issued for. The cache always verifies. Production refuses `redis://` to a host outside the private network ([deploy.md#managed-postgresql-or-valkey](deploy.md#managed-postgresql-or-valkey)).
- **Not in Sentry.** The SDK's Redis integration and the Django cache spans stay disabled: they would send cache keys, and the cache key of a session contains the session token.
- **Task arguments are stored there** until a worker takes them, and they are written to the append-only file. Pass ids, never secrets ([tasks.md](tasks.md#writing-a-task)).

Why those rules hold:

- sentry-sdk enables `RedisIntegration` by itself once redis-py is installed, and it reports cache keys even with PII off, so `core/sentry.py` disables it explicitly. `DjangoIntegration` has the same leak through its cache spans, which are on by default, so `core/sentry.py` sets `cache_spans=False`.
- redis-py and Celery speak only `redis://` and `rediss://`; production refuses `valkey://`.
- A parameter repeated in the URL is judged by all its values: the cache reads the first one and the broker the last.
- The Valkey image drops root only when its command is `valkey-server`. The production command is a shell that writes the config first, so the service runs as uid 999 itself.

## Valkey outages

Valkey holds the API throttles, the allauth rate limits and the django-axes counters. `core.cache_backend.ValkeyCache` decides what happens while it is unreachable:

- **Reads and writes fail open.** The cache behaves as if it were empty, so a throttle or a rate limit stops counting instead of answering 500 on every request. Until Valkey is back, brute force is slowed only by Argon2, where each guess costs a full hash. Treat an outage as urgent.
- **It is loud.** Each process logs a WARNING on the `core.cache` logger, at most one every 30 seconds, and Sentry keeps it as a breadcrumb.
- **Readiness shows it.** `GET /health/` answers 503 `cache unavailable` while Valkey does not answer, so the container is unhealthy and a proxy that checks it stops sending traffic. `/health/live/` keeps answering 200.
- **Deletes raise.** A value that could not be removed must not look removed, so `delete`, `delete_many` and `clear` propagate the error. Deactivating a user deletes that user's sessions inside its transaction, so the whole deactivation rolls back.
- **Logout fails, and changes nothing.** During an outage `DELETE /_allauth/app/v1/auth/session` answers 500, because the cached copy of the session cannot be removed, and so does ending a session from the session list. The session engine, `core.session_store`, removes the cached copy before it empties the session or deletes its row: when that fails, the row and the copy still agree and the session keeps working, during the outage and after it. Django's own `cached_db` deletes the row first, so the token would stop working during the outage and come back from the cached copy once Valkey answers. Clients must retry a failed logout. A password change fails the same way, because keeping the session signed in replaces its key; it runs in a transaction, so the old password stays (`apps/users/views.py`).
- **One exception.** allauth and django-axes delete their own rate-limit keys on every login (the `allauth:rl:` and `axes-` prefixes). Those deletes fail open: otherwise every login would be a 500 during an outage. Losing one only leaves a limit stricter until the key expires. The exception covers `delete` only: `ValkeyCache` does not override `delete_many` or `clear`, so both always raise during an outage.

A connection gives up after 1 second (`VALKEY_CONNECT_TIMEOUT`, `VALKEY_SOCKET_TIMEOUT`), and the name lookup of a stopped container can take longer. After a call fails, each process stops calling Valkey for 5 seconds (`RETRY_AFTER`, `core.cache_backend.Breaker`): the calls fail at once, as above, and then one call tries again. A request waits on a stalled Valkey once, not once per cache call (a login makes about 30); without it, a stalled Valkey held every gunicorn thread. Logouts still answer 500 in the seconds after Valkey is back, until a call has reached it.

On an outage `add` returns `True`, as on an empty cache; `False` would make allauth answer 429 to every login.

## HTTPS

Production redirects HTTP to HTTPS (`DJANGO_SECURE_SSL_REDIRECT`, default true), names the cookies `__Host-sessionid` and `__Host-csrftoken` and marks them `Secure`, and trusts `X-Forwarded-Proto` from the host proxy (`SECURE_PROXY_SSL_HEADER`). That header is only safe while Gunicorn is reachable through the proxy alone ([deploy.md#proxy](deploy.md#proxy)). The `__Host-` prefix makes a browser refuse the cookie unless it is `Secure`, has `Path=/` and no `Domain`, so a sibling subdomain cannot set or overwrite it ([RFC 6265bis, cookie name prefixes](https://datatracker.ietf.org/doc/html/draft-ietf-httpbis-rfc6265bis#name-cookie-name-prefixes)). Keep `SESSION_COOKIE_DOMAIN`, `CSRF_COOKIE_DOMAIN`, `SESSION_COOKIE_PATH` and `CSRF_COOKIE_PATH` at Django's defaults, or browsers drop the cookies.

### HSTS

`DJANGO_SECURE_HSTS_SECONDS` starts at 60 seconds. Raise it to `31536000` once HTTPS works on every page, and only then turn on `DJANGO_SECURE_HSTS_INCLUDE_SUBDOMAINS` and `DJANGO_SECURE_HSTS_PRELOAD`. Browsers remember the policy for the whole period, and the preload list is hard to leave.

Production enforces that order: it refuses a max-age of 0 or less, either flag below one year, and preload without includeSubDomains. Django's own checks only ask for the flags (`security.W005`, `security.W021`), so production silences each one while its flag is still off, and `check --deploy --fail-level WARNING` passes at every step of the ramp.

## Exception reports

Django's `SafeExceptionReporterFilter` already hides settings whose names contain `PASS`, `KEY`, `SECRET` or `TOKEN`, so every `VALKEY_*` value is covered. The template adds `BROKER`, because a broker URL embeds the Valkey password, `DSN`, because `SENTRY_DSN` embeds the project's Sentry key, and an entry named exactly `username`, because the SMTP login in `MAILERS` is the server token for some providers (Postmark uses it as both username and password, [email.md](email.md#choosing-a-provider)); the name must match whole, so a setting such as `AXES_USERNAME_FORM_FIELD` stays readable. The request's cookies and headers (`X-Session-Token`, `Authorization`, the session cookie) are hidden by the same filter; `core/tests/test_error_report_email.py` sends a failing request through the error-report email and looks for them.

## Admin lockout

django-axes guards only the Django admin login: 5 failures for one username and IP lock that pair for 15 minutes (`AXES_*` in `config/settings/base.py`). allauth's headless logins have their own rate limits.

- `axes.backends.AxesStandaloneBackend` is first in `AUTHENTICATION_BACKENDS`, so a locked-out admin login is refused before the password is checked, and `AxesMiddleware` is last in `MIDDLEWARE`, where it turns a lockout into a 429.
- `AXES_WHITELIST_CALLABLE = core.admin_lockout.is_outside_admin` keeps axes to the admin: it ignores every login attempt outside it. Without it, allauth's JSON login could get a plain-text 429, and failed API logins could lock the admin.
- The admin login form posts the field `username`, even though it holds the email.

### Admin permissions

The API's session cookie (`core.api.auth.cookieAuth`, Ninja's `SessionAuthIsStaff`) and the API docs take a staff member or a superuser; the session of anyone else is no credential, a 401. A superuser without `is_staff` can therefore use the API and its docs from a browser, but not the admin, which wants `is_staff` (`AdminSite.has_permission`).

Only a superuser grants or removes privileges. For staff without `is_superuser`, the user admin shows `is_staff`, `is_superuser`, groups and permissions read-only, refuses to change any staff or superuser account (their own included), a superuser without `is_staff` too, or to set its password, and its "Deactivate selected users", "Reactivate selected users" and "Sign out selected users" actions skip them. One gap remains in Django's group admin: a staff user who may change groups (`auth.change_group`) can add permissions to a group they belong to. Grant that permission only to superusers.

allauth's email addresses are read-only in the admin: a user's address changes on the user's page, which keeps `User.email` the primary address (`user_primary_email_sync`). allauth's own admin edited the primary address without `User.email` and deleted it outright. "Mark selected addresses as verified" takes `account.change_emailaddress` and sends allauth's `email_confirmed`, so the unused accounts that only claimed the address are anonymized ([auth/threat-model.md#squatted-addresses](auth/threat-model.md#squatted-addresses)). It reports how many it verified and names each address it could not, because another account verified it first, as allauth's own action does.

## Security events

Account events go to the `apps.users.security` logger, one line each (`apps/users/signals.py`): `login`, `logout`, `signup`, `password_changed`, `password_set`, `password_reset`, `email_added`, `email_confirmed`, `email_changed` and `email_removed` at INFO; `reauthenticated` at INFO as well; `unverified_account_anonymized` at INFO, for an unused account that signed up with an address its owner then verified ([auth/threat-model.md#squatted-addresses](auth/threat-model.md#squatted-addresses)); `login_failed`, `login_rate_limited`, `admin_locked_out`, `permission_denied`, `email_verification_code_rejected`, `password_reset_code_rejected` and `current_password_rejected` at WARNING, the level an alert watches. A JSON line carries `security_event` and `user_id` next to the usual `request_id`:

```json
{"level": "WARNING", "logger": "apps.users.security", "message": "Security event login_failed for user 0196f0c8-5b8e-7c1a-9d2e-3f4a5b6c7d8e", "security_event": "login_failed", "user_id": "0196f0c8-5b8e-7c1a-9d2e-3f4a5b6c7d8e", "request_id": "..."}
```

- The account is named by its public id, never by the email address, the password, the IP address or the token: whoever reads the logs can follow an attack on one account without learning whose it is. A failed login for an address no account has logs `user_id` `-`.
- Only the event name and a UUID reach the line, so nothing a client sends can forge a log line (CWE-117).
- Django's `user_login_failed` covers API logins, reauthentication and the admin. allauth refuses a rate-limited login before any backend runs, so `AccountAdapter.pre_authenticate` logs `login_rate_limited` itself. `admin_locked_out` comes from django-axes' `user_locked_out`, once when the lock starts and again for each attempt it refuses.
- `permission_denied` is any request answered 403: a user refused the staff-only API docs, a Ninja permission check, a failed CSRF check, Django's `PermissionDenied`. `core.access_denied.AccessDeniedMiddleware` watches the final status and sends `core.access_denied.access_denied`, so a 403 added later is logged too; the line names the signed-in account or `-`, and its `request_id` matches the access log line with the method and path. A 404 for an object the caller may not see is not logged: it reads the same as a missing one, on purpose.
- A wrong email verification or password reset code is logged from allauth's `email_verification_code_rejected` and `password_reset_code_rejected` signals, for the account the code belongs to; a reset requested for an address with no account has no code and logs nothing. allauth allows three attempts per code (`ACCOUNT_EMAIL_VERIFICATION_BY_CODE_MAX_ATTEMPTS`, `ACCOUNT_PASSWORD_RESET_BY_CODE_MAX_ATTEMPTS`). A reauthentication by password is `reauthenticated`; a wrong password there is a `login_failed`.
- A password change with a wrong current password is `current_password_rejected`, for the signed-in account: whoever holds its token is guessing the password. allauth sends no signal for it, so `apps.users.views.PasswordChangeView`, mounted on `account/password/change` before allauth's include, logs it. allauth allows five changes a minute per user (`change_password`), then answers 429, which is not logged again.
- Alerting is the log pipeline's job: alert on a burst of `login_failed`, `login_rate_limited`, `current_password_rejected` or rejected codes, on one `user_id` or across many, and on any `admin_locked_out`.

## Post-quantum cryptography

A quantum computer breaks public-key key exchange and signatures (RSA, Diffie-Hellman, elliptic curves) and only weakens symmetric ciphers, MACs and hashes by a generic quadratic speedup. What the template uses falls on the safe side or is already hybrid:

- Passwords: Argon2id, and PBKDF2-HMAC-SHA256 only to verify old hashes. Safe.
- Signed session data, the session auth hash and `django.core.signing`: HMAC-SHA256 under `SECRET_KEY`, which production requires to be at least 50 characters. Safe.
- Sessions, CSRF tokens and emailed codes are random values, not signatures. Safe.
- TLS to browsers ends at the host's nginx, which negotiates the hybrid `X25519MLKEM768` group when it links OpenSSL 3.5 or newer ([cookbook/post-quantum.md#tls-on-the-host](cookbook/post-quantum.md#tls-on-the-host)).
- No JWT or other public-key signature is issued or verified.

For anything a project adds: encrypt at rest with AES-256-GCM ([cookbook/encrypted-fields.md](cookbook/encrypted-fields.md)), encrypt for another party's public key with HPKE and ML-KEM, sign for a third party with ML-DSA, and keep HMAC for tokens the same server issues and reads. The reasoning, the sources and the tested snippets are in [cookbook/post-quantum.md](cookbook/post-quantum.md).

## Recipe: encrypting sensitive fields

National IDs, tax IDs, TOTP secrets or third-party tokens, encrypted at rest with AES-256-GCM and a search hash for lookups: [cookbook/encrypted-fields.md](cookbook/encrypted-fields.md).

## Content Security Policy

Django's built-in CSP (`django.middleware.csp.ContentSecurityPolicyMiddleware` and `SECURE_CSP` in `config/settings/base.py`) protects the HTML pages that run with staff sessions: the admin, and Swagger UI at `/api/v1/docs/` outside production. JSON responses carry the header too, where it is harmless.

- Scripts load only from the site (`script-src 'self'`), with no plugins (`object-src 'none'`), no `<base>` tag, forms posting only to the site, and no framing (`frame-ancestors 'none'`). Anything without its own directive (fonts, `fetch`, frames) comes only from the site too (`default-src 'self'`); images may also be `data:` URIs, which Swagger UI's stylesheet uses for its icons (`img-src 'self' data:`).
- Swagger UI at `/api/v1/docs/` is served outside production only ([ADR 0023](decisions/0023-no-swagger-ui-in-production.md)). It is Ninja's own view, staff-only through `NinjaAPI(docs_decorator=staff_docs_required)` ([Ninja: protecting the docs](https://django-ninja.dev/guide/openapi/#protecting-the-docs)). Ninja's template keeps its settings in a `<script type="application/json">` data block, which the browser does not run, and loads the bundled Swagger files and its init code from `/static/ninja/`, so it has no inline script and `script-src 'self'` holds. Do not load Swagger assets from a CDN.
- Styles load only from the site or with the response's nonce (`style-src 'self' 'nonce-…'`), never `'unsafe-inline'`. Since Django 6.1 the admin templates put the nonce on their stylesheet `<link>` and `<style>` tags when the `django.template.context_processors.csp` context processor is on ([Django 6.1 release notes](https://docs.djangoproject.com/en/6.1/releases/6.1/#csp)), and the admin's markup has no `style` attribute, which the policy refuses. Django runs its own admin browser tests under `style-src 'self'` and fails them on any CSP violation. The same held in headless Chromium during the ZAP audit ([zap.md#csp-in-a-browser](zap.md#csp-in-a-browser)). The middleware adds the nonce to the header only on a page that rendered it, so JSON responses keep `style-src 'self'`. The docs page has no inline `<style>`.
- A view that needs another policy uses `django.views.decorators.csp.csp_override({...})`, which replaces the whole policy for that view. To allow one inline script instead, add `CSP.NONCE` to `script-src`, the `django.template.context_processors.csp` context processor, and `nonce="{{ csp_nonce }}"` on the tag.
- `core/tests/http/test_csp.py` fails if the admin login's policy loses or loosens any of these directives, if the admin or the docs page gains an inline script, if `style-src` of an admin page is anything but `'self'` and that response's nonce, or if an admin page has a stylesheet without the nonce or a `style` attribute. `core/tests/ninja/test_csp.py` pins the docs page to `frame-ancestors 'none'`, `object-src 'none'` and `script-src 'self'`, and fails if the page gains an inline script or `<style>`, loads Swagger from a CDN, or `script-src` allows `'unsafe-inline'`.

WhiteNoise serves the static files without `Access-Control-Allow-Origin` (`WHITENOISE_ALLOW_ALL_ORIGINS = False`; its default is `*`): only the admin (and Swagger UI outside production) loads them, from this origin, and `CORS_ALLOWED_ORIGINS` stays the one list of origins that may read this host. `core/tests/http/test_cors.py` fails if a static file answers an `Origin` with the header.

nginx sets its own, stricter policy for `/media/` ([NEXT-STEPS.md](NEXT-STEPS.md)).
