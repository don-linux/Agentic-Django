# OWASP ASVS 5.0, Level 2

The template audited against the [OWASP Application Security Verification Standard 5.0.0](https://github.com/OWASP/ASVS/releases/tag/v5.0.0_release) (released 2025-05-30), every requirement of Level 1 and Level 2: 253 of its 345 (70 at L1, 183 at L2) in 17 chapters ([chapter files](https://github.com/OWASP/ASVS/tree/v5.0.0_release/5.0/en), [official CSV](https://github.com/OWASP/ASVS/releases/download/v5.0.0_release/OWASP_Application_Security_Verification_Standard_5.0.0_en.csv)). The Top 10 and API Top 10 mapping is in [owasp.md](owasp.md). Audited in December 2026 against Django 6.1, Django Ninja 1.8, django-allauth 65.23 and django-axes 9.1, by running the code and not only reading it.

## Result

| Verdict | Count | Meaning |
| --- | ---: | --- |
| Met | 127 | The template ships the control, with its test or its doc. |
| Fixed | 13 | The audit found a gap and fixed it in code, with a test; the commit is named. |
| Deployer | 17 | The control belongs to the host or the operator (TLS, proxy, logs, secrets store, egress); this page says what to do. |
| Deviation | 3 | The requirement is not fully met and the cause is upstream (allauth); the risk and the pin are stated. |
| Decision | 1 | A product choice the template does not make for you. |
| N/A | 92 | The feature does not exist in the template (no uploads, no OAuth, no WebRTC), or it is off by default. |
| **Total** | **253** | L1: 70, L2: 183 |

Evidence points to files and symbols, not line numbers, which drift; every test named runs in CI. Probes (a throwaway test run against the running code) are marked as such where no committed test exists.

### By chapter

| Chapter | Met | Fixed | Deployer | Deviation | Decision | N/A |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| V1 Encoding and Sanitization | 15 | 0 | 0 | 0 | 0 | 12 |
| V2 Validation and Business Logic | 10 | 0 | 0 | 0 | 0 | 1 |
| V3 Web Frontend Security | 14 | 2 | 1 | 0 | 0 | 2 |
| V4 API and Web Service | 1 | 2 | 1 | 0 | 0 | 6 |
| V5 File Handling | 0 | 0 | 0 | 0 | 0 | 9 |
| V6 Authentication | 21 | 3 | 1 | 1 | 1 | 8 |
| V7 Session Management | 8 | 4 | 0 | 2 | 0 | 4 |
| V8 Authorization | 6 | 0 | 0 | 0 | 0 | 1 |
| V9 Self-contained Tokens | 0 | 0 | 0 | 0 | 0 | 7 |
| V10 OAuth and OIDC | 0 | 0 | 0 | 0 | 0 | 29 |
| V11 Cryptography | 13 | 0 | 0 | 0 | 0 | 1 |
| V12 Secure Communication | 1 | 0 | 7 | 0 | 0 | 1 |
| V13 Configuration | 8 | 0 | 5 | 0 | 0 | 0 |
| V14 Data Protection | 7 | 0 | 0 | 0 | 0 | 2 |
| V15 Secure Coding and Architecture | 11 | 0 | 0 | 0 | 0 | 2 |
| V16 Security Logging and Error Handling | 12 | 2 | 2 | 0 | 0 | 0 |
| V17 WebRTC | 0 | 0 | 0 | 0 | 0 | 7 |

## Gaps fixed by this audit

| Commit | Requirements | Change |
| --- | --- | --- |
| `4a59f16` | V3.3.3 | Production cookies renamed to `__Host-sessionid` and `__Host-csrftoken`. |
| `fe08c84` | V7.1.1, V7.3.1, V7.3.2 | Idle (7 days) and absolute (14 days) session timeouts for tokens and staff cookies. |
| `67512b9` | V6.1.2, V6.2.11 | `ContextWordsValidator` and the documented `PASSWORD_CONTEXT_WORDS`. |
| `eb28d37` | V6.5.5 | Email verification code lifetime from 15 to 10 minutes. |
| `399e5e1` | V16.3.2 | Every 403 is a `permission_denied` security event. |
| `d29d4da` | V4.1.2 | The nginx sample no longer redirects the API from port 80. |
| `e692059` | V3.4.4, V4.1.1 | `nosniff` and a charset on the health probes and on nginx's own JSON errors. |
| `3856754`, `eec1b77` | V16.3.1 | Wrong verification or reset codes (found by the [threat model](auth/threat-model.md) too) and reauthentications are logged. |
| `1946cfd` | V7.4.5 | Admin action "Sign out selected users". |

## Decisions and deviations

- **V6.2.8, password whitespace (deviation).** allauth trims spaces around passwords. Nothing breaks, since signup and login trim alike, but a password's edge spaces do not count. Upstream change needed; the test in `apps/users/tests/http/test_password_whitespace.py` fails when it happens.
- **V7.2.4, token on reauthentication (deviation).** allauth keeps the token on reauthentication.
- **V6.3.3, multi-factor (decision).** Off by default; [auth/mfa.md](auth/mfa.md) turns it on. An L2 deployment that must offer a second factor should.
- **V7.5.2, own sessions list (deviation).** `allauth.usersessions` lists and ends sessions ([security.md#session-list](security.md#session-list)), but allauth asks for no reauthentication before ending one. Upstream change needed; the headless view has no public hook for it.
- **V3.4.1, HSTS.** The default ramp starts at 60 s on purpose; the deployer raises it ([security.md#hsts](security.md#hsts)).

## Requirements

Level in the second column; the requirement text is in the [official list](https://github.com/OWASP/ASVS/tree/v5.0.0_release/5.0/en).

### V1.1 Encoding and Sanitization Architecture

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V1.1.1 | L2 | Met | Django decodes the URL and Ninja parses the JSON body once, before any validation; no code decodes again afterwards. |
| V1.1.2 | L2 | Met | Output is encoded by its interpreter: the ORM binds parameters, Django templates autoescape (email and admin only), Ninja serializes JSON. |

### V1.2 Injection Prevention

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V1.2.1 | L1 | Met | JSON responses by Ninja and `core.errors`; HTML only in the admin and Swagger, autoescaped, under `SECURE_CSP`. `core/tests/http/test_csp.py`. |
| V1.2.2 | L1 | Met | No code builds URLs from user input; links are `FRONTEND_URL` (https, guarded in `config/settings/guards.py`) plus allauth's own encoding. |
| V1.2.3 | L1 | Met | JSON is produced by serializers (`core.logging.JsonFormatter`, Ninja); no JavaScript is generated; Swagger's settings sit in an inert `application/json` block. |
| V1.2.4 | L1 | Met | ORM only, no raw SQL or `extra()`; admin search uses prefix lookups. [owasp.md](owasp.md) A05. |
| V1.2.5 | L1 | Met | No `subprocess`, `os.system` or shell call in `apps/`, `core/` or `config/`. |
| V1.2.6 | L2 | N/A | No LDAP, XML/XPath or LaTeX processing. |
| V1.2.7 | L2 | N/A | No LDAP, XML/XPath or LaTeX processing. |
| V1.2.8 | L2 | N/A | No LDAP, XML/XPath or LaTeX processing. |
| V1.2.9 | L2 | Met | Every regular expression in the code is a constant; none is built from user input. |

### V1.3 Sanitization

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V1.3.1 | L1 | N/A | No HTML or WYSIWYG input. |
| V1.3.2 | L1 | Met | No `eval`, `exec` or dynamic code in application code. |
| V1.3.3 | L2 | Met | Text fields refuse NUL and over-long values before they reach the database: `core.api.schemas` storable text, `core/tests/ninja/test_storable_text.py`. |
| V1.3.4 | L2 | N/A | No user-supplied SVG, Markdown, CSS, XSL or template content ([files.md](files.md) refuses SVG and HTML). |
| V1.3.5 | L2 | N/A | No user-supplied SVG, Markdown, CSS, XSL or template content ([files.md](files.md) refuses SVG and HTML). |
| V1.3.6 | L2 | N/A | No outbound request is built from untrusted data; the only ones go to the configured SMTP, PostgreSQL, Valkey and Sentry hosts. |
| V1.3.7 | L2 | Met | The only templates are the static email templates under `templates/`; none is built from input. |
| V1.3.8 | L2 | N/A | No JNDI. |
| V1.3.9 | L2 | Met | Cache keys pass Django's key validation (no spaces or control characters) and values are Django's own serialization. |
| V1.3.10 | L2 | Met | Log calls pass user data as arguments, never as the format string. |
| V1.3.11 | L2 | Met | Email addresses come only from the validated email field; Django refuses header newlines. Probed: a newline address answers 400 and sends nothing. |

### V1.4 Memory, String, and Unmanaged Code

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V1.4.1 | L2 | N/A | Python is memory-safe; there is no unmanaged code. |
| V1.4.2 | L2 | N/A | Python integers do not overflow; the database ranges are bounded by the schemas (`core.api.pagination`). |
| V1.4.3 | L2 | N/A | Python is memory-safe; there is no unmanaged code. |

### V1.5 Safe Deserialization

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V1.5.1 | L1 | N/A | No XML parser. |
| V1.5.2 | L2 | Met | Sessions and Celery use JSON. Django's cache pickles values, so Valkey must stay private and authenticated, which production enforces (`config/settings/guards.py`). Request bodies are JSON only (`core.api.parsers`). |

### V2.1 Validation and Business Logic Documentation

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V2.1.1 | L1 | Met | [Validation rules](#validation-rules) below, [api.md](api.md) and the committed schema `docs/openapi.json`. |
| V2.1.2 | L2 | Met | [Validation rules](#validation-rules): combined-data rules. |
| V2.1.3 | L2 | Met | [Business limits](#business-limits) below. |

### V2.2 Input Validation

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V2.2.1 | L1 | Met | Closed, strictly typed request schemas ([ADR 0013](decisions/0013-the-api-accepts-exactly-what-its-contract-declares.md), [0017](decisions/0017-request-fields-validate-strictly.md)). An email address longer than 254 characters is refused, not saved cut short by allauth ([api.md](api.md#out-of-scope-_allauth)). `core/tests/ninja/test_closed_request_bodies.py`, `test_validation_shape.py`, `apps/users/tests/http/test_email_length.py`. |
| V2.2.2 | L1 | Met | All validation runs in the server's services and schemas; the template ships no client. |
| V2.2.3 | L2 | Met | Email uniqueness is case-insensitive and kept in step with allauth's primary address (`user_primary_email_sync`); an empty `PATCH` is refused (`minProperties`). `apps/users/tests/test_forms.py`. |

### V2.3 Business Logic Security

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V2.3.1 | L1 | Met | allauth's flow state machine: login, email verification, reset and reauthentication are pending flows bound to the session. `apps/users/tests/http/test_account_journey.py`. |
| V2.3.2 | L2 | Met | Limits are the ones in [Business limits](#business-limits), enforced by throttles, rate limits and validators. |
| V2.3.3 | L2 | Met | Services run in `transaction.atomic`; an error rolls the request back. `core/tests/ninja/test_error_rollback.py`. |
| V2.3.4 | L2 | N/A | No limited-quantity resource. |

### V2.4 Anti-automation

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V2.4.1 | L2 | Met | Per-IP and per-user API throttles ([api.md](api.md#throttling)), allauth rate limits, django-axes on the admin, nginx `limit_req`; Argon2 makes each guess expensive. `core/tests/ninja/test_throttling.py`, `apps/users/tests/http/test_rate_limits.py`. |

### V3.2 Unintended Content Interpretation

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V3.2.1 | L1 | Met | `Content-Type` on every body, `nosniff` everywhere (fixed in `e692059` for the health probes and nginx's own errors), a CSP; `/media/` has a sandbox CSP and forced download. |
| V3.2.2 | L1 | N/A | The template ships no browser client. |

### V3.3 Cookie Setup

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V3.3.1 | L1 | Met | Production cookies are `Secure` with the `__Host-` prefix (`config/settings/production.py`). `core/tests/http/test_host_prefix_cookies.py`. |
| V3.3.2 | L2 | Met | `SameSite=Lax` on the session and CSRF cookies, set explicitly in `config/settings/base.py`; app clients use a header, not a cookie. |
| V3.3.3 | L2 | Fixed | `4a59f16`: the cookies were `__Secure-`; they are now `__Host-sessionid` and `__Host-csrftoken`. |
| V3.3.4 | L2 | Met | `SESSION_COOKIE_HTTPONLY` and `CSRF_COOKIE_HTTPONLY`; the session token of an app is a header, held by the client. |

### V3.4 Browser Security Mechanism Headers

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V3.4.1 | L1 | Deployer | Django sends HSTS on every response and production enforces a valid ramp from 60 s ([security.md#hsts](security.md#hsts)); the one-year, `includeSubDomains` step is the deployer's, after HTTPS works on every subdomain. |
| V3.4.2 | L1 | Met | A fixed list of origins, no credentials, no regex, only `/api/` and `/_allauth/`. `core/tests/http/test_cors.py`. |
| V3.4.3 | L2 | Met | `SECURE_CSP` on every Django response. `core/tests/http/test_csp.py`, `core/tests/ninja/test_csp.py`. |
| V3.4.4 | L2 | Fixed | `e692059`: `/health/` answered without `nosniff` and the sample nginx's 413, 429 and port-80 JSON bodies had none. |
| V3.4.5 | L2 | Met | `Referrer-Policy: same-origin` (Django's default), probed. |
| V3.4.6 | L2 | Met | CSP `frame-ancestors 'none'` and `X-Frame-Options: DENY`; nginx repeats both on `/media/`. |

### V3.5 Browser Origin Separation

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V3.5.1 | L1 | Met | An app authenticates with a header, never ambient cookies; the session cookie works for staff only and with CSRF. `core/tests/http/test_csrf_and_credentials.py`. |
| V3.5.2 | L1 | Met | Bodies are JSON only (a multipart or form body is 415) and the session header forces a preflight. `core/tests/http/test_parsers.py`. |
| V3.5.3 | L1 | Met | Safe methods never change state; writes are POST, PUT, PATCH, DELETE. `core/tests/http/test_rest_conventions.py`. |
| V3.5.4 | L2 | Met | The browser frontend is its own origin (`FRONTEND_URL`, `CORS_ALLOWED_ORIGINS`); the API's HTML is the staff admin and docs only. |
| V3.5.5 | L2 | N/A | No `postMessage` code. |

### V3.7 Other Browser Security Considerations

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V3.7.1 | L2 | Met | No client-side plugin technology; Swagger UI is bundled, not loaded from a CDN. |
| V3.7.2 | L2 | Met | No endpoint redirects to a user-supplied host; the only redirect is HTTP to HTTPS on the same host. |

### V4.1 Generic Web Service Security

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V4.1.1 | L1 | Fixed | `e692059`: health probes answered `text/plain` with no charset. `application/json` needs none (RFC 8259) and counts as correct. |
| V4.1.2 | L2 | Fixed | `d29d4da`: the nginx sample redirected `/api/` and `/_allauth/` from port 80 to HTTPS; it now refuses them with a JSON error and redirects only browser pages. |
| V4.1.3 | L2 | Met | Client IP and scheme come from the proxy under `TRUSTED_PROXY_COUNT`; nginx sets `X-Forwarded-For` and `X-Forwarded-Proto` itself. `core/tests/test_net.py`. |

### V4.2 HTTP Message Structure Validation

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V4.2.1 | L2 | Deployer | Message framing is nginx's and Gunicorn's: keep both patched, and keep Gunicorn reachable only through nginx ([deploy.md](deploy.md#proxy)). |

### V4.3 GraphQL

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V4.3.1 | L2 | N/A | No GraphQL. |
| V4.3.2 | L2 | N/A | No GraphQL. |

### V4.4 WebSocket

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V4.4.1 | L1 | N/A | No WebSocket. |
| V4.4.2 | L2 | N/A | No WebSocket. |
| V4.4.3 | L2 | N/A | No WebSocket. |
| V4.4.4 | L2 | N/A | No WebSocket. |

### V5.1 File Handling Documentation

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V5.1.1 | L2 | N/A | The template has no file field or upload endpoint; the convention for the first one is [files.md](files.md) (allow-listed extensions, generated names, size limits, nginx `/media/` hardening). |

### V5.2 File Upload and Content

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V5.2.1 | L1 | N/A | The template has no file field or upload endpoint; the convention for the first one is [files.md](files.md) (allow-listed extensions, generated names, size limits, nginx `/media/` hardening). |
| V5.2.2 | L1 | N/A | The template has no file field or upload endpoint; the convention for the first one is [files.md](files.md) (allow-listed extensions, generated names, size limits, nginx `/media/` hardening). |
| V5.2.3 | L2 | N/A | The template has no file field or upload endpoint; the convention for the first one is [files.md](files.md) (allow-listed extensions, generated names, size limits, nginx `/media/` hardening). |

### V5.3 File Storage

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V5.3.1 | L1 | N/A | The template has no file field or upload endpoint; the convention for the first one is [files.md](files.md) (allow-listed extensions, generated names, size limits, nginx `/media/` hardening). |
| V5.3.2 | L1 | N/A | The template has no file field or upload endpoint; the convention for the first one is [files.md](files.md) (allow-listed extensions, generated names, size limits, nginx `/media/` hardening). |

### V5.4 File Download

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V5.4.1 | L2 | N/A | The template has no file field or upload endpoint; the convention for the first one is [files.md](files.md) (allow-listed extensions, generated names, size limits, nginx `/media/` hardening). |
| V5.4.2 | L2 | N/A | The template has no file field or upload endpoint; the convention for the first one is [files.md](files.md) (allow-listed extensions, generated names, size limits, nginx `/media/` hardening). |
| V5.4.3 | L2 | N/A | The template has no file field or upload endpoint; the convention for the first one is [files.md](files.md) (allow-listed extensions, generated names, size limits, nginx `/media/` hardening). |

### V6.1 Authentication Documentation

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V6.1.1 | L1 | Met | [Authentication controls](#authentication-controls) below. |
| V6.1.2 | L2 | Fixed | `67512b9`: a documented, enforced list: `PASSWORD_CONTEXT_WORDS` ([security.md](security.md#passwords)). |
| V6.1.3 | L2 | Met | [Authentication pathways](#authentication-pathways) below. |

### V6.2 Password Security

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V6.2.1 | L1 | Met | Django's `MinimumLengthValidator` (8). A project may raise it to 15 in `AUTH_PASSWORD_VALIDATORS`. |
| V6.2.2 | L1 | Met | `POST /_allauth/app/v1/account/password/change`. `apps/users/tests/http/test_headless_auth.py`. |
| V6.2.3 | L1 | Met | allauth asks for `current_password` and `new_password`. `apps/users/tests/http/test_security_events.py`. |
| V6.2.4 | L1 | Met | `CommonPasswordValidator` checks the 20,000 most common passwords of the Pwned Passwords corpus. |
| V6.2.5 | L1 | Met | No composition rule. The only shape refused is an all-digit password (`NumericPasswordValidator`), which is also a common-password check. |
| V6.2.6 | L1 | N/A | The template ships no password field; the API takes any password in a JSON string. |
| V6.2.7 | L1 | N/A | The template ships no password field; the API takes any password in a JSON string. |
| V6.2.8 | L1 | Deviation | allauth's headless inputs are Django `CharField` with `strip=True`, so spaces around a password are dropped on signup, login, change and reset (consistently, so nobody is locked out). allauth has no setting for it; the fix is upstream. `apps/users/tests/http/test_password_whitespace.py` pins it. |
| V6.2.9 | L2 | Met | Passwords up to 256 characters are accepted (`MaximumLengthValidator`). |
| V6.2.10 | L2 | Met | No periodic change, no composition resets. |
| V6.2.11 | L2 | Fixed | `67512b9`: `ContextWordsValidator` enforces the documented list; before it, the product's own name passed. |
| V6.2.12 | L2 | Met | The top 20,000 of the Pwned Passwords corpus ([security.md](security.md#passwords)); the full corpus needs an outside call per signup. |

### V6.3 General Authentication Security

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V6.3.1 | L1 | Met | allauth login, signup and code rate limits, django-axes lockout on the admin, Argon2id cost per guess. `apps/users/tests/http/test_rate_limits.py`, `test_admin_lockout.py`. |
| V6.3.2 | L1 | Met | No default account; `seed_dev` refuses to run with `DEBUG` off, and with `--allow-non-debug` it refuses its published default password. |
| V6.3.3 | L2 | Decision | Password is the only factor unless a project turns on `allauth.mfa` (installed, inert: [auth/mfa.md](auth/mfa.md)). |
| V6.3.4 | L2 | Met | [Authentication pathways](#authentication-pathways) lists every pathway; there is no other. |

### V6.4 Authentication Factor Lifecycle and Recovery

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V6.4.1 | L1 | Met | No system-generated password; activation and reset codes are random, 10 and 3 minutes. |
| V6.4.2 | L1 | Met | No hints or security questions. |
| V6.4.3 | L2 | Met | Reset is an emailed code bound to the reset request, 3 attempts, 3 minutes, and it does not log the user in. `apps/users/tests/http/test_account_journey.py`. |
| V6.4.4 | L2 | Deployer | Only relevant once MFA is on: the recovery policy is the project's ([auth/mfa.md](auth/mfa.md)). |

### V6.5 General Multi-factor authentication requirements

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V6.5.1 | L2 | Met | A code is consumed with its flow; a second use answers 410/409. Probed for email verification and reset. |
| V6.5.2 | L2 | N/A | Lookup secrets exist only with MFA recovery codes, which are not enabled. |
| V6.5.3 | L2 | Met | allauth generates codes with Django's `get_random_string` (the `secrets` module). |
| V6.5.4 | L2 | Met | Codes are 8 letters from a 20-letter alphabet, about 34 bits. |
| V6.5.5 | L2 | Fixed | `eb28d37`: the email verification code lived 15 minutes; it is now 10 (`ACCOUNT_EMAIL_VERIFICATION_BY_CODE_TIMEOUT`). Reset is 3 minutes. `apps/users/tests/http/test_verification_code_lifetime.py`. |

### V6.6 Out-of-Band authentication mechanisms

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V6.6.1 | L2 | N/A | No SMS or phone OTP ([auth/phone.md](auth/phone.md), off). |
| V6.6.2 | L2 | Met | The code sits in the pending flow of one session and is useless for any other. |
| V6.6.3 | L2 | Met | 3 attempts per code, then the flow is dropped; `confirm_email` and `reset_password` rate limits (`ACCOUNT_RATE_LIMITS`). |

### V6.8 Authentication with an Identity Provider

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V6.8.1 | L2 | N/A | No identity provider: OAuth and OIDC are off ([auth/oauth.md](auth/oauth.md)). |
| V6.8.2 | L2 | N/A | No identity provider: OAuth and OIDC are off ([auth/oauth.md](auth/oauth.md)). |
| V6.8.3 | L2 | N/A | No identity provider: OAuth and OIDC are off ([auth/oauth.md](auth/oauth.md)). |
| V6.8.4 | L2 | N/A | No identity provider: OAuth and OIDC are off ([auth/oauth.md](auth/oauth.md)). |

### V7.1 Session Management Documentation

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V7.1.1 | L2 | Fixed | `fe08c84`: there was no idle or absolute limit. Documented in [security.md#session-lifetime](security.md#session-lifetime): 7 days idle, 14 absolute. |
| V7.1.2 | L2 | Met | [Concurrent sessions](#concurrent-sessions) below. |
| V7.1.3 | L2 | N/A | No federated sessions. |

### V7.2 Fundamental Session Management Security

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V7.2.1 | L1 | Met | Every token is looked up server side in the session store (`core/sessions.py`, `cached_db`). |
| V7.2.2 | L1 | Met | Tokens are generated per login, never static. |
| V7.2.3 | L1 | Met | 32 characters of a 36-letter alphabet from Django's CSPRNG, about 165 bits. |
| V7.2.4 | L1 | Deviation | Login, email verification and password change issue a new token and end the old one (`apps/users/tests/http/test_session_fixation.py`, `apps/users/tests/http/test_account_journey.py`). A reauthentication keeps the token (allauth has no hook). Fixation is not possible, since an app can only hold a token the server gave it, and a reauthentication adds no privilege. |

### V7.3 Session Timeout

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V7.3.1 | L2 | Fixed | `fe08c84`: idle 7 days, absolute 14 days, enforced for tokens and staff cookies. `core/tests/http/test_session_lifetime.py`. |
| V7.3.2 | L2 | Fixed | `fe08c84`: idle 7 days, absolute 14 days, enforced for tokens and staff cookies. `core/tests/http/test_session_lifetime.py`. |

### V7.4 Session Termination

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V7.4.1 | L1 | Met | Logout and expiry delete the session from PostgreSQL and Valkey; the token then answers 401 or 410. `core/tests/http/test_session_lifetime.py`. |
| V7.4.2 | L1 | Met | `user_deactivate` deletes the user's sessions in the same transaction, and a token of an inactive user is refused. `apps/users/tests/services/test_user_deactivate.py`. |
| V7.4.3 | L2 | Met | A password change or reset ends every other session (Django's session auth hash). `apps/users/tests/http/test_account_journey.py`, `apps/users/tests/http/test_account_recovery.py`. |
| V7.4.4 | L2 | N/A | The template ships no UI; `DELETE /_allauth/app/v1/auth/session` is the logout. |
| V7.4.5 | L2 | Fixed | `1946cfd`: the admin could only deactivate an account. "Sign out selected users" ends the sessions and keeps the account; rotating `SECRET_KEY` ends everyone's. |

### V7.5 Defenses Against Session Abuse

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V7.5.1 | L2 | Met | Changing email needs a fresh reauthentication; changing the password needs the current one. `apps/users/tests/http/test_reauthentication.py`. |
| V7.5.2 | L2 | Deviation | `allauth.usersessions`: `GET` and `DELETE /_allauth/app/v1/auth/sessions` list and end the user's own sessions (`apps/users/tests/http/test_session_list.py`). allauth ends a session without asking for reauthentication; the requirement asks for it. |

### V7.6 Federated Re-authentication

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V7.6.1 | L2 | N/A | No federated reauthentication. |
| V7.6.2 | L2 | N/A | No federated reauthentication. |

### V8.1 Authorization Documentation

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V8.1.1 | L1 | Met | [Authorization rules](#authorization-rules) below. |
| V8.1.2 | L2 | Met | [Authorization rules](#authorization-rules): field-level. |

### V8.2 General Authorization Design

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V8.2.1 | L1 | Met | Every operation needs authentication unless it sets `auth=None`; docs and schema are staff only. `core/tests/http/test_negative_paths.py`. |
| V8.2.2 | L1 | Met | Selectors scope every object to the requester; another user's id is a 404. `apps/users/tests/selectors/test_user_visible.py`, `apps/users/tests/http/test_views.py`. |
| V8.2.3 | L2 | Met | Closed input schemas and explicit output schemas; the admin makes privilege fields read-only for non-superusers. `apps/users/tests/http/test_admin.py`. |

### V8.3 Operation Level Authorization

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V8.3.1 | L1 | Met | Rules live in services and selectors, never in the client ([ARCHITECTURE.md](ARCHITECTURE.md#services-and-selectors)). |

### V8.4 Other Authorization Considerations

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V8.4.1 | L2 | N/A | Single tenant. |

### V9.1 Token source and integrity

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V9.1.1 | L1 | N/A | No JWT or other self-contained token. Sessions are reference tokens; signed values (`django.core.signing`) are HMAC-SHA256 under `SECRET_KEY` with an expiry. |
| V9.1.2 | L1 | N/A | No JWT or other self-contained token. Sessions are reference tokens; signed values (`django.core.signing`) are HMAC-SHA256 under `SECRET_KEY` with an expiry. |
| V9.1.3 | L1 | N/A | No JWT or other self-contained token. Sessions are reference tokens; signed values (`django.core.signing`) are HMAC-SHA256 under `SECRET_KEY` with an expiry. |

### V9.2 Token content

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V9.2.1 | L1 | N/A | No JWT or other self-contained token. Sessions are reference tokens; signed values (`django.core.signing`) are HMAC-SHA256 under `SECRET_KEY` with an expiry. |
| V9.2.2 | L2 | N/A | No JWT or other self-contained token. Sessions are reference tokens; signed values (`django.core.signing`) are HMAC-SHA256 under `SECRET_KEY` with an expiry. |
| V9.2.3 | L2 | N/A | No JWT or other self-contained token. Sessions are reference tokens; signed values (`django.core.signing`) are HMAC-SHA256 under `SECRET_KEY` with an expiry. |
| V9.2.4 | L2 | N/A | No JWT or other self-contained token. Sessions are reference tokens; signed values (`django.core.signing`) are HMAC-SHA256 under `SECRET_KEY` with an expiry. |

### V10.1 Generic OAuth and OIDC Security

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V10.1.1 | L2 | N/A | The template is neither an OAuth client nor a server: social login is off ([auth/oauth.md](auth/oauth.md)); it becomes the project's to audit when turned on. |
| V10.1.2 | L2 | N/A | The template is neither an OAuth client nor a server: social login is off ([auth/oauth.md](auth/oauth.md)); it becomes the project's to audit when turned on. |

### V10.2 OAuth Client

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V10.2.1 | L2 | N/A | The template is neither an OAuth client nor a server: social login is off ([auth/oauth.md](auth/oauth.md)); it becomes the project's to audit when turned on. |
| V10.2.2 | L2 | N/A | The template is neither an OAuth client nor a server: social login is off ([auth/oauth.md](auth/oauth.md)); it becomes the project's to audit when turned on. |

### V10.3 OAuth Resource Server

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V10.3.1 | L2 | N/A | The template is neither an OAuth client nor a server: social login is off ([auth/oauth.md](auth/oauth.md)); it becomes the project's to audit when turned on. |
| V10.3.2 | L2 | N/A | The template is neither an OAuth client nor a server: social login is off ([auth/oauth.md](auth/oauth.md)); it becomes the project's to audit when turned on. |
| V10.3.3 | L2 | N/A | The template is neither an OAuth client nor a server: social login is off ([auth/oauth.md](auth/oauth.md)); it becomes the project's to audit when turned on. |
| V10.3.4 | L2 | N/A | The template is neither an OAuth client nor a server: social login is off ([auth/oauth.md](auth/oauth.md)); it becomes the project's to audit when turned on. |

### V10.4 OAuth Authorization Server

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V10.4.1 | L1 | N/A | The template is neither an OAuth client nor a server: social login is off ([auth/oauth.md](auth/oauth.md)); it becomes the project's to audit when turned on. |
| V10.4.2 | L1 | N/A | The template is neither an OAuth client nor a server: social login is off ([auth/oauth.md](auth/oauth.md)); it becomes the project's to audit when turned on. |
| V10.4.3 | L1 | N/A | The template is neither an OAuth client nor a server: social login is off ([auth/oauth.md](auth/oauth.md)); it becomes the project's to audit when turned on. |
| V10.4.4 | L1 | N/A | The template is neither an OAuth client nor a server: social login is off ([auth/oauth.md](auth/oauth.md)); it becomes the project's to audit when turned on. |
| V10.4.5 | L1 | N/A | The template is neither an OAuth client nor a server: social login is off ([auth/oauth.md](auth/oauth.md)); it becomes the project's to audit when turned on. |
| V10.4.6 | L2 | N/A | The template is neither an OAuth client nor a server: social login is off ([auth/oauth.md](auth/oauth.md)); it becomes the project's to audit when turned on. |
| V10.4.7 | L2 | N/A | The template is neither an OAuth client nor a server: social login is off ([auth/oauth.md](auth/oauth.md)); it becomes the project's to audit when turned on. |
| V10.4.8 | L2 | N/A | The template is neither an OAuth client nor a server: social login is off ([auth/oauth.md](auth/oauth.md)); it becomes the project's to audit when turned on. |
| V10.4.9 | L2 | N/A | The template is neither an OAuth client nor a server: social login is off ([auth/oauth.md](auth/oauth.md)); it becomes the project's to audit when turned on. |
| V10.4.10 | L2 | N/A | The template is neither an OAuth client nor a server: social login is off ([auth/oauth.md](auth/oauth.md)); it becomes the project's to audit when turned on. |
| V10.4.11 | L2 | N/A | The template is neither an OAuth client nor a server: social login is off ([auth/oauth.md](auth/oauth.md)); it becomes the project's to audit when turned on. |

### V10.5 OIDC Client

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V10.5.1 | L2 | N/A | The template is neither an OAuth client nor a server: social login is off ([auth/oauth.md](auth/oauth.md)); it becomes the project's to audit when turned on. |
| V10.5.2 | L2 | N/A | The template is neither an OAuth client nor a server: social login is off ([auth/oauth.md](auth/oauth.md)); it becomes the project's to audit when turned on. |
| V10.5.3 | L2 | N/A | The template is neither an OAuth client nor a server: social login is off ([auth/oauth.md](auth/oauth.md)); it becomes the project's to audit when turned on. |
| V10.5.4 | L2 | N/A | The template is neither an OAuth client nor a server: social login is off ([auth/oauth.md](auth/oauth.md)); it becomes the project's to audit when turned on. |
| V10.5.5 | L2 | N/A | The template is neither an OAuth client nor a server: social login is off ([auth/oauth.md](auth/oauth.md)); it becomes the project's to audit when turned on. |

### V10.6 OpenID Provider

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V10.6.1 | L2 | N/A | The template is neither an OAuth client nor a server: social login is off ([auth/oauth.md](auth/oauth.md)); it becomes the project's to audit when turned on. |
| V10.6.2 | L2 | N/A | The template is neither an OAuth client nor a server: social login is off ([auth/oauth.md](auth/oauth.md)); it becomes the project's to audit when turned on. |

### V10.7 Consent Management

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V10.7.1 | L2 | N/A | The template is neither an OAuth client nor a server: social login is off ([auth/oauth.md](auth/oauth.md)); it becomes the project's to audit when turned on. |
| V10.7.2 | L2 | N/A | The template is neither an OAuth client nor a server: social login is off ([auth/oauth.md](auth/oauth.md)); it becomes the project's to audit when turned on. |
| V10.7.3 | L2 | N/A | The template is neither an OAuth client nor a server: social login is off ([auth/oauth.md](auth/oauth.md)); it becomes the project's to audit when turned on. |

### V11.1 Cryptographic Inventory and Documentation

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V11.1.1 | L2 | Met | [Cryptographic inventory](#cryptographic-inventory): keys, owners and lifecycle; `SECRET_KEY` rotation in [security.md](security.md#rotating-secret_key). |
| V11.1.2 | L2 | Met | [Cryptographic inventory](#cryptographic-inventory). |

### V11.2 Secure Cryptography Implementation

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V11.2.1 | L2 | Met | Django, argon2-cffi, `cryptography` and the OpenSSL behind Python's `ssl`; nothing is home-made. |
| V11.2.2 | L2 | Met | The hasher list, `SECRET_KEY_FALLBACKS` and the cost settings change without code; old hashes upgrade on login ([security.md](security.md#post-quantum-cryptography)). |
| V11.2.3 | L2 | Met | Argon2id, HMAC-SHA256, 128-bit-plus random values; TLS strength is nginx's. |

### V11.3 Encryption Algorithms

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V11.3.1 | L1 | Met | The template encrypts nothing itself; the recipe it ships uses AES-256-GCM ([cookbook/encrypted-fields.md](cookbook/encrypted-fields.md)). |
| V11.3.2 | L1 | Met | The template encrypts nothing itself; the recipe it ships uses AES-256-GCM ([cookbook/encrypted-fields.md](cookbook/encrypted-fields.md)). |
| V11.3.3 | L2 | Met | The template encrypts nothing itself; the recipe it ships uses AES-256-GCM ([cookbook/encrypted-fields.md](cookbook/encrypted-fields.md)). |

### V11.4 Hashing and Hash-based Functions

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V11.4.1 | L1 | Met | SHA-256 and HMAC-SHA256 only. |
| V11.4.2 | L2 | Met | Argon2id, cost from `DJANGO_ARGON2_*` (`core/hashers.py`). |
| V11.4.3 | L2 | Met | SHA-256 for integrity; Argon2id is the only password-based key derivation. |
| V11.4.4 | L2 | Met | SHA-256 for integrity; Argon2id is the only password-based key derivation. |

### V11.5 Random Values

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V11.5.1 | L2 | Met | Tokens, codes and keys use `secrets` or `get_random_string`. UUIDv7 ids are identifiers, never secrets. |

### V11.6 Public Key Cryptography

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V11.6.1 | L2 | N/A | No public-key operation (no JWT, no signatures issued). |

### V12.1 General TLS Security Guidance

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V12.1.1 | L1 | Deployer | TLS ends at the host's nginx; the sample sets Mozilla's intermediate configuration: TLS 1.2 and 1.3 only, enforced by `scripts/checks/nginx_sample.py`. Keep nginx and OpenSSL current ([NEXT-STEPS.md](NEXT-STEPS.md#nginx)). |
| V12.1.2 | L2 | Deployer | TLS ends at the host's nginx; the sample allows only forward-secret AEAD ciphers on TLS 1.2 (Mozilla's intermediate list) and OpenSSL's TLS 1.3 suites, and lets the client pick among them, as Mozilla recommends when every suite is strong. Keep nginx and OpenSSL current ([NEXT-STEPS.md](NEXT-STEPS.md#nginx)). |
| V12.1.3 | L2 | N/A | No client-certificate authentication. |

### V12.2 HTTPS Communication with External Facing Services

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V12.2.1 | L1 | Deployer | The application redirects to HTTPS and sends HSTS; the listener on 443 is nginx's. |
| V12.2.2 | L1 | Deployer | A publicly trusted certificate for the host ([deploy.md](deploy.md#tls)). |

### V12.3 General Service to Service Communication Security

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V12.3.1 | L2 | Deployer | Sentry and the SMTP provider are reached over TLS, and production refuses plain SMTP (`assert_production_email`); between containers on the Compose network PostgreSQL and Valkey are plain by default (`rediss://` is supported and guarded), and production refuses a plain connection to either outside the private network ([deploy.md#managed-postgresql-or-valkey](deploy.md#managed-postgresql-or-valkey)). |
| V12.3.2 | L2 | Met | Django 6.1's SMTP backend verifies the certificate and host name on TLS (`ssl.create_default_context()`); production accepts only it, and `core/tests/test_mail.py` proves both checks against a real STARTTLS server. A `rediss://` Valkey must set `ssl_cert_reqs=required` (guard). |
| V12.3.3 | L2 | Deployer | nginx to Gunicorn is plain HTTP on the same host (`127.0.0.1`), by design; split hosts need TLS between them. |
| V12.3.4 | L2 | Deployer | nginx to Gunicorn is plain HTTP on the same host (`127.0.0.1`), by design; split hosts need TLS between them. |

### V13.1 Configuration Documentation

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V13.1.1 | L2 | Met | [Communications inventory](#communications-inventory) below. |

### V13.2 Backend Communication Configuration

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V13.2.1 | L2 | Met | PostgreSQL, Valkey and the Celery broker all need a password; no anonymous backend. |
| V13.2.2 | L2 | Deployer | The app connects as the database owner, which migrations need; a separate runtime role is a deployment choice. |
| V13.2.3 | L2 | Met | Production refuses example, empty and `change-me` credentials ([security.md](security.md#production-secrets)). |
| V13.2.4 | L2 | Deployer | The application only talks to the hosts in the inventory; restricting egress is the host firewall's job. |
| V13.2.5 | L2 | Deployer | The application only talks to the hosts in the inventory; restricting egress is the host firewall's job. |

### V13.3 Secret Management

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V13.3.1 | L2 | Deployer | Secrets come from environment variables and `.env` files, never the image or Git (gitleaks); a vault, if any, is the deployer's. |
| V13.3.2 | L2 | Deployer | Secrets come from environment variables and `.env` files, never the image or Git (gitleaks); a vault, if any, is the deployer's. |

### V13.4 Unintended Information Leakage

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V13.4.1 | L1 | Met | `.dockerignore` is deny-by-default: no `.git`, tests or docs in the image. |
| V13.4.2 | L2 | Met | `DEBUG = False` in production, asserted by `check --deploy`. |
| V13.4.3 | L2 | Met | The nginx sample has no `autoindex`; Django serves no directory listing. |
| V13.4.4 | L2 | Met | `TRACE` answers 405 on every route, probed. |
| V13.4.5 | L2 | Met | The schema is staff only, and production serves no Swagger UI page ([ADR 0023](decisions/0023-no-swagger-ui-in-production.md)); `/health/` reveals only up or down; no metrics endpoint. |

### V14.1 Data Protection Documentation

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V14.1.1 | L2 | Met | [Data classification](#data-classification) below. |
| V14.1.2 | L2 | Met | [Data classification](#data-classification) below. |

### V14.2 General Data Protection

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V14.2.1 | L1 | Met | Passwords, codes and tokens travel in the body or a header, never the URL. |
| V14.2.2 | L2 | Met | `Cache-Control: no-store` on `/api/` and `/_allauth/`; the proxy caches only `/media/`. |
| V14.2.3 | L2 | Met | No trackers; Sentry is configured without PII and scrubbed (`core/sentry.py`). |
| V14.2.4 | L2 | Met | [Data classification](#data-classification) below. |

### V14.3 Client-side Data Protection

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V14.3.1 | L1 | N/A | The template ships no browser client; what the client stores is the project's. |
| V14.3.2 | L2 | Met | `Cache-Control: no-store` on authenticated responses, probed. |
| V14.3.3 | L2 | N/A | The template ships no browser client; what the client stores is the project's. |

### V15.1 Secure Coding and Architecture Documentation

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V15.1.1 | L1 | Met | [Remediation timeframes](#remediation-timeframes) below. |
| V15.1.2 | L2 | Met | `uv.lock` lists every third-party package with hashes and `pip-audit` reads it; CI keeps CycloneDX SBOMs of the locked dependencies and of the production image ([supply-chain.md#sboms](supply-chain.md#sboms)). |
| V15.1.3 | L2 | Met | [Resource-intensive functions](#resource-intensive-functions) below. |

### V15.2 Security Architecture and Dependencies

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V15.2.1 | L1 | Met | `pip-audit --strict` is a required check and runs weekly ([ci.md](ci.md#audit)); Dependabot security updates ignore the cooldown. |
| V15.2.2 | L2 | Met | Throttles, Argon2 sizing, body limits, Gunicorn and Celery time limits, nginx `limit_req` ([Resource-intensive functions](#resource-intensive-functions)). |
| V15.2.3 | L2 | Met | Headless only (no HTML pages), only the apps the API needs, optional features off. |

### V15.3 Defensive Coding

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V15.3.1 | L1 | Met | Output schemas list their fields. `core/tests/ninja/test_openapi_contract.py`. |
| V15.3.2 | L2 | N/A | The backend makes no outbound HTTP call. |
| V15.3.3 | L2 | Met | Request schemas forbid unknown fields; admin forms list their fields. `core/tests/ninja/test_closed_request_bodies.py`. |
| V15.3.4 | L2 | Met | `core.net.get_client_ip` reads `X-Forwarded-For` from the right under `TRUSTED_PROXY_COUNT`. `core/tests/test_net.py`. |
| V15.3.5 | L2 | Met | Strict Pydantic types ([ADR 0017](decisions/0017-request-fields-validate-strictly.md)) and three type checkers in CI. |
| V15.3.6 | L2 | N/A | No JavaScript of its own. |
| V15.3.7 | L2 | Met | A repeated query parameter takes its last value and is validated as such. `core/tests/http/test_parameter_pollution.py`. |

### V16.1 Security Logging Documentation

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V16.1.1 | L2 | Met | [Log inventory](#log-inventory) below. |

### V16.2 General Logging

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V16.2.1 | L2 | Met | Each line has time, level, logger, request id and, for security events, the account (`core/logging.py`). |
| V16.2.2 | L2 | Met | JSON lines carry a UTC timestamp; the host clock is covered in [NEXT-STEPS.md](NEXT-STEPS.md#server-clock). `core/tests/test_logging.py`. |
| V16.2.3 | L2 | Met | Logs go to stdout and, for errors, Sentry; nothing else. |
| V16.2.4 | L2 | Met | One JSON object per line in production (`DJANGO_LOG_FORMAT`). |
| V16.2.5 | L2 | Met | Passwords, tokens and codes are never logged; security events carry only the event name and a UUID. |

### V16.3 Security Events

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V16.3.1 | L2 | Fixed | `3856754` and `eec1b77`: wrong verification or reset codes and reauthentications were not logged; logins, failures and rate limits already were. The closing [OWASP pass](owasp.md#closing-probe) added a wrong current password at a password change (`current_password_rejected`). `apps/users/tests/http/test_security_events.py`. |
| V16.3.2 | L2 | Fixed | `399e5e1`: a 403 left no trace. `AccessDeniedMiddleware` logs `permission_denied` for every one. `apps/users/tests/http/test_access_denied_events.py`. |
| V16.3.3 | L2 | Met | Refused access, lockouts, rate-limited logins, wrong passwords and wrong codes are security events. Rejected input (400) and throttling (429) are in the Gunicorn access line, with status, path and request id. |
| V16.3.4 | L2 | Met | Unhandled errors are `django.request` ERROR and a Sentry event; a cache outage logs a WARNING; an SMTP certificate failure now raises and is logged. |

### V16.4 Log Protection

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V16.4.1 | L2 | Met | JSON encoding in production escapes control characters; security events carry no client text. |
| V16.4.2 | L2 | Deployer | Stdout goes to Docker's log driver. Protecting it, shipping it off the host and alerting are the deployer's ([security.md](security.md#security-events)). |
| V16.4.3 | L2 | Deployer | Stdout goes to Docker's log driver. Protecting it, shipping it off the host and alerting are the deployer's ([security.md](security.md#security-events)). |

### V16.5 Error Handling

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V16.5.1 | L2 | Met | Any unhandled error is a generic 500 body with a request id. `core/tests/http/test_error_views.py`. |
| V16.5.2 | L2 | Met | A Valkey outage degrades instead of failing ([security.md](security.md#valkey-outages)); an SMTP failure does not fail signup. |
| V16.5.3 | L2 | Met | Errors roll back and answer 5xx. The one deliberate fail-open is the throttles during a Valkey outage, documented with its alert. |

### V17.1 TURN Server

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V17.1.1 | L2 | N/A | No WebRTC (TURN, media or signaling server). |

### V17.2 Media

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V17.2.1 | L2 | N/A | No WebRTC (TURN, media or signaling server). |
| V17.2.2 | L2 | N/A | No WebRTC (TURN, media or signaling server). |
| V17.2.3 | L2 | N/A | No WebRTC (TURN, media or signaling server). |
| V17.2.4 | L2 | N/A | No WebRTC (TURN, media or signaling server). |

### V17.3 Signaling

| Req | L | Verdict | Where or why |
| --- | --- | --- | --- |
| V17.3.1 | L2 | N/A | No WebRTC (TURN, media or signaling server). |
| V17.3.2 | L2 | N/A | No WebRTC (TURN, media or signaling server). |

## Documentation ASVS asks for

ASVS requires some documents to exist. They are short, and they live here so a project can edit them in one place.

### Validation rules

- Every request body is a closed schema: an unknown field is a 400 `unknown_field`, a wrong type is a 400 (no coercion), and `null` is refused where a value is optional ([ADR 0013](decisions/0013-the-api-accepts-exactly-what-its-contract-declares.md), [0017](decisions/0017-request-fields-validate-strictly.md)). The schema of each operation is in [openapi.json](openapi.json).
- Text: at most 255 characters (`name`), kept as sent, with no NUL byte and no lone surrogate (`core.api.schemas`).
- Email: a valid address, unique without regard to case; the primary allauth address and `User.email` always agree.
- Identifiers in a path are UUIDs (`PublicIdPath`); a list takes `page` (1 to `MAX_PAGE`) and `page_size`, and a repeated parameter takes its last value.
- Passwords: see [Authentication controls](#authentication-controls).
- Combined data: a `PATCH` must carry at least one field (`minProperties: 1`); a user can read and change only their own record, so an id in the path is checked against the requester; changing the email needs a fresh reauthentication.

### Business limits

| Limit | Value | Where |
| --- | --- | --- |
| API requests, anonymous | 60 per minute per IP | `DJANGO_THROTTLE_ANON_RATE` |
| API requests, signed in | 600 per minute per user | `DJANGO_THROTTLE_USER_RATE` |
| Requests per client IP at the proxy | 20 per second, burst 40 | nginx sample |
| Failed logins | 10 per minute per IP, plus per account | allauth `login_failed` |
| Signups | 20 per minute per IP | allauth `signup` |
| Verification code resend | 1 per 10 seconds, 10 per hour per address | `ACCOUNT_RATE_LIMITS` |
| Password reset requests | 20 per minute per IP, 5 per minute and 20 per hour per address | `ACCOUNT_RATE_LIMITS` |
| Attempts per code | 3 | allauth `*_MAX_ATTEMPTS` |
| Admin login | 5 failures per username and IP, 15 minutes locked | django-axes |
| Request body | 2.5 MB of JSON (`DATA_UPLOAD_MAX_MEMORY_SIZE`), 20 MB at the proxy | settings, nginx |
| Password length | 8 to 256 characters | validators |

A project adds its own per-user and global limits next to these, with a scoped throttle ([api.md#throttling](api.md#throttling)).

### Authentication controls

- **Rate limiting and anti-automation:** the table above; Valkey holds the counters and they stop counting while it is down ([security.md#valkey-outages](security.md#valkey-outages)), where only Argon2's cost slows a guesser.
- **Passwords:** 8 to 256 characters, any characters, not in the 20,000 most common, not all digits, not similar to the email or name, not containing a word of `PASSWORD_CONTEXT_WORDS` ([security.md#passwords](security.md#passwords)); stored with Argon2id.
- **Context words:** `PASSWORD_CONTEXT_WORDS` in `config/settings/base.py`, by default the product name; add the company, domain and product names.
- **Adaptive response:** a login that is rate limited answers 429 and is logged as `login_rate_limited`; the admin locks for 15 minutes. Alerting on a burst is the log pipeline's job.
- **Second factor:** off by default ([auth/mfa.md](auth/mfa.md)).

### Authentication pathways

| Pathway | Who | Controls |
| --- | --- | --- |
| Signup, then email code (`/_allauth/app/v1/auth/signup`, `.../email/verify`) | Anyone, if `DJANGO_SIGNUP_OPEN` | Password policy, rate limits, code of 10 minutes and 3 attempts, no login before verification; a taken address costs a password hash like a new one, so timing does not tell them apart ([auth/threat-model.md#signup](auth/threat-model.md#signup)). |
| Login by email and password (`.../auth/login`) | Verified users | Rate limits, Argon2id, no enumeration (same answer for an unknown address), the `login*` security events. |
| Password reset by code (`.../auth/password/request`, `.../password/reset`) | Anyone with the mailbox | Code of 3 minutes and 3 attempts, rate limits, does not sign in, ends the other sessions. |
| Reauthentication (`.../auth/reauthenticate`) | A signed-in user, before changing an email | Password, 5 minutes; the primary address is told of every added, promoted or removed address and of every password change or reset ([auth/threat-model.md#email-change](auth/threat-model.md#email-change)). |
| Admin login (`/<ADMIN_URL>login/`) | Staff | Session cookie with CSRF, django-axes lockout. |
| OAuth, phone, MFA | Nobody until a project turns them on | [auth/](auth/README.md). |

There is no other way in: no basic auth, no API keys, no login link, no remember-me cookie.

### Concurrent sessions

An account may hold up to `USER_SESSION_LIMIT` (10) live sessions at once, one per device or client; a login past it ends the oldest, so the new login always succeeds ([security.md#session-list](security.md#session-list)). Each has an idle limit of 7 days and an absolute limit of 14 days ([security.md#session-lifetime](security.md#session-lifetime)). A password change or reset ends the other sessions; a deactivation ends all of them; a staff member can sign a user out from the admin; logging out ends one. No session is ever extended past its absolute lifetime.

### Authorization rules

- **Function level:** an API operation needs a signed-in user (`X-Session-Token`, or the session cookie for staff) unless it declares `auth=None`; the template has no such operation besides the allauth flows. The API docs and schema are staff only. The admin needs `is_staff` and the model permission; only a superuser changes privileges or touches staff accounts ([security.md#admin-permissions](security.md#admin-permissions)).
- **Data level:** a selector (`apps/users/selectors.py`) returns only what the requester may see: a user sees and changes only their own record, and another user's id is a 404, staff included.
- **Field level:** a user may write `name` only; `email` changes through allauth with reauthentication; `is_staff`, `is_superuser`, `is_active`, groups and permissions are not in any API schema, and the admin shows them read-only to non-superusers. Output schemas list `id`, `name` and `url`.
- **Enforcement:** in services and selectors on the server, never in a client ([ARCHITECTURE.md](ARCHITECTURE.md#services-and-selectors)).

### Cryptographic inventory

| What | Algorithm | Key and lifecycle |
| --- | --- | --- |
| Password hashes | Argon2id (`core/hashers.py`), PBKDF2-SHA256 only to verify old hashes | No key; cost in `DJANGO_ARGON2_*`; a hash is upgraded at the next login. |
| Signed values (reset links if enabled, session auth hash, signed cookies, CSRF secret mixing) | HMAC-SHA256 under `SECRET_KEY` | At least 50 characters, rotated with `SECRET_KEY_FALLBACKS` ([security.md#rotating-secret_key](security.md#rotating-secret_key)); generated by the deployer, stored in the environment, never in Git. |
| Session tokens, CSRF tokens, emailed codes | `secrets` / `get_random_string` | One per session or code; expire as described above. |
| TLS to browsers | nginx, TLS 1.2 and 1.3 | The deployer's certificate, renewed by the host. |
| TLS to SMTP, Sentry | Python's `ssl` with certificate verification | The provider's certificate, checked against the system store. |
| TLS to Valkey, PostgreSQL | Optional `rediss://`, `sslmode` | Off on the Compose network; production requires it, verified, for a host outside the private network. |
| Credentials | `POSTGRES_PASSWORD`, `VALKEY_PASSWORD`, `DJANGO_MAILER_PASSWORD`, Sentry DSN | Environment files with mode 600; rotate by editing the file and restarting. |
| Field encryption | AES-256-GCM, only in the recipe ([cookbook/encrypted-fields.md](cookbook/encrypted-fields.md)) | A project's own key policy. |

No public-key signature is issued or verified ([security.md#post-quantum-cryptography](security.md#post-quantum-cryptography)).

### Communications inventory

| From | To | Protocol and protection |
| --- | --- | --- |
| Browser or app | nginx | HTTPS; HSTS; port 80 redirects pages and refuses the API. |
| nginx | Gunicorn | HTTP on `127.0.0.1`. |
| Django, Celery | PostgreSQL | Password; plain on the Compose network. |
| Django, Celery | Valkey | Password; plain on the Compose network, or `rediss://` with verification. |
| Django | SMTP provider | STARTTLS or TLS with certificate verification (Django's SMTP backend); credentials from the environment. |
| Django, Celery | Sentry (optional) | HTTPS; no PII. |
| Operators | Admin | HTTPS, staff session, lockout. |

Nothing else is contacted: the backend makes no outbound HTTP call.

### Data classification

| Data | Class | Protection |
| --- | --- | --- |
| Password | Secret | Never stored or logged; Argon2id hash; not in any response. |
| Session token, emailed codes | Secret | Server-side session; header or body only; never logged; short lived. |
| IP address and user agent of a login | Personal | `allauth.usersessions` row, shown to the user and to staff; deleted when the session ends or is anonymized ([security.md#session-list](security.md#session-list)). |
| Email address | Personal | In the database and in mail; in logs never (accounts are logged by UUID); erasable by [anonymizing](user-deletion/anonymize.md). |
| Name | Personal | Same as email. |
| Public id, `date_joined`, `last_login` | Internal | Logged by UUID only. |
| Staff flags and permissions | Internal | Admin only, superusers write. |

Retention: a user row is kept until anonymized or deleted by an operator ([user-deletion/](user-deletion/README.md)); sessions and their `allauth.usersessions` rows are deleted when they end, and `clearsessions` and `clear_usersessions` remove expired ones ([NEXT-STEPS.md](NEXT-STEPS.md#expired-sessions)); logs follow the log pipeline's retention. Backups hold the same classes, need the same access control, and are deleted after 30 days ([NEXT-STEPS.md](NEXT-STEPS.md#backups)). A project adding sensitive data adds its row here and uses [encrypted fields](cookbook/encrypted-fields.md).

### Remediation timeframes

The deadlines follow CISA's [BOD 26-04](https://www.cisa.gov/news-events/directives/bod-26-04-prioritizing-security-updates-based-risk) (June 2026), which replaced the CVSS tiers of BOD 19-02 (critical in 15 days, high in 30) and the fixed dates of BOD 22-01. It binds US federal agencies only; the template adopts its table as a public, current baseline. A deadline depends on four facts: whether the component is reachable from the internet, whether the CVE is in CISA's [Known Exploited Vulnerabilities catalog](https://www.cisa.gov/known-exploited-vulnerabilities-catalog) (KEV), and two values CISA adds to the CVE record (the "CISA ADP Vulnrichment" container): whether exploitation is automatable, and whether its technical impact is partial or total. A CVE without those values counts as automatable with total impact, the template's conservative choice. The table below is BOD 26-04's Table 1.

Days are calendar days, counted from the first of: an alert or a red check that shows the vulnerability in a deployed version, or its addition to KEV. The deadline is the latest date for a release that removes the vulnerability (an upgrade, or a change that takes the component out of reach); sooner is better.

| Component | KEV | Automatable, total | Automatable, partial | Not automatable, total | Not automatable, partial |
| --- | --- | --- | --- | --- | --- |
| Reachable from the internet: the Django image (the worker runs it too), nginx, anything a client's request reaches | Yes | 3 days, and check for compromise | 3 days | 3 days, and check for compromise | 14 days |
| Reachable from the internet | No | 3 days | 14 days | 14 days | 60 days |
| Internal: PostgreSQL, Valkey, and code that only the worker or CI runs | Yes | 3 days, and check for compromise | 14 days | 14 days | 14 days |
| Internal | No | 60 days | 60 days | next scheduled upgrade | next scheduled upgrade |

"Check for compromise" is BOD 26-04's forensic triage: after the fix, look in the logs and the data for signs that the vulnerability was used before it. A finding without a CVE (a bug in the project's own code, a ZAP alert) takes the row of its component, with automatable and impact judged by whoever triages it.

How findings reach the team:

- `pip-audit --strict` runs on every pull request and on `main`, so a known vulnerability in a locked package blocks a merge at once; it also runs every Monday ([ci.md#audit](ci.md#audit)).
- Dependabot opens weekly updates; security updates ignore the 7-day cooldown ([ci.md#dependabot](ci.md#dependabot)).
- Base images are scanned with Trivy ([ci.md#image-pins](ci.md#image-pins)), and the running stack with ZAP every week ([zap.md](zap.md)).
- An advisory that does not apply is ignored by ID with a reason and an expiry date, never by turning the check off.

### Resource-intensive functions

| Function | Why it is heavy | How it is limited |
| --- | --- | --- |
| Login, signup, change and reset password | Argon2id uses 100 MiB per hash by default | Password length cap, rate limits, `workers × threads` sizing and container memory limit ([deploy.md#capacity](deploy.md#capacity)). |
| Lists | `COUNT(*)` and `OFFSET` | `page` capped at `MAX_PAGE`, `page_size` capped, throttles. |
| Deactivating a user | Ends each of the user's sessions, found by their `allauth.usersessions` rows | Operator action, in one transaction ([security.md#valkey-outages](security.md#valkey-outages)). |
| Admin search | Table scans | Prefix lookups only, no total count. |
| Background tasks | CPU and memory | `CELERY_TASK_SOFT_TIME_LIMIT`, `CELERY_TASK_TIME_LIMIT`, `max_memory_per_child` ([tasks.md](tasks.md)). |
| Any request | A slow client or query | Gunicorn timeout (30 s), request line and header limits, PostgreSQL statement and idle-in-transaction timeouts, nginx `limit_req`. |

An attacker who reaches one of these in volume meets the throttle of its scope first; an abuse that a throttle cannot see (many IPs) is the deployer's WAF or provider's job.

### Log inventory

| Layer | What | Where | Format |
| --- | --- | --- | --- |
| nginx | Access and error | The host's nginx logs | nginx's |
| Gunicorn | Access line per request: client IP, method, path, status, duration, request id | stdout | JSON in production |
| Django | Errors (`django.request`: 5xx), `django.security.DisallowedHost`, `core.cache` outages | stdout | JSON in production |
| Security events | `login`, `logout`, `login_failed`, `login_rate_limited`, `admin_locked_out`, `signup`, `reauthenticated`, `password_*`, `email_*`, `permission_denied`, `*_code_rejected` | stdout, logger `apps.users.security` | JSON with `security_event`, `user_id`, `request_id` ([security.md#security-events](security.md#security-events)) |
| Celery | Task start, end, errors, with the request id of the request that queued it | stdout | JSON |
| Sentry (optional) | Unhandled errors, no PII | Sentry | Sentry's |

Nothing is written to a file inside the container. Passwords, tokens, codes and email addresses are never logged. Collecting stdout, protecting it from edits, and sending it to a separate system is the deployer's ([security.md#security-events](security.md#security-events)).
