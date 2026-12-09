# Authentication threat model

How accounts can be attacked in this template, what stops each attack, and what is left to the project. The flows are allauth headless's under `/_allauth/app/v1/` (signup, login, logout, email verification and password reset by code, password change, email management, reauthentication), the `X-Session-Token` the API takes, and the Django admin login. Reviewed in December 2026 against Django 6.1, django-allauth 65.23 and django-axes 9.1, with STRIDE per flow. Every threat below was also tried with real HTTP requests against Gunicorn running the template, with production's Argon2 cost.

Sources: allauth's headless API specification (`allauth/headless/spec/doc/description.md`, shipped with the package and published at <https://docs.allauth.org/en/latest/headless/openapi-specification/>), and the OWASP [Session Management](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html), [Authentication](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) and [Forgot Password](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html) cheat sheets.

## Data flow

```mermaid
flowchart LR
  subgraph Internet["Untrusted: the Internet"]
    App["App client<br/>(mobile, desktop, SPA)"]
    Staff["Staff browser"]
    Attacker["Attacker"]
  end
  subgraph Host["Host"]
    Nginx["nginx<br/>TLS, limit_req"]
    subgraph Django["Gunicorn: Django"]
      Allauth["allauth headless<br/>/_allauth/app/v1/"]
      Api["Ninja API<br/>/api/v1/"]
      Admin["Django admin<br/>ADMIN_URL, axes"]
    end
    Valkey[("Valkey<br/>cached sessions,<br/>rate limits, axes")]
    Postgres[("PostgreSQL<br/>users, addresses,<br/>django_session")]
  end
  Smtp["SMTP relay"]
  Mailbox["Owner's mailbox"]

  App -- "JSON + X-Session-Token" --> Nginx
  Staff -- "session cookie + CSRF" --> Nginx
  Attacker -. "same requests" .-> Nginx
  Nginx -- "X-Forwarded-For" --> Django
  Allauth --> Valkey
  Allauth --> Postgres
  Api --> Valkey
  Admin --> Valkey
  Allauth -- "codes, notifications" --> Smtp --> Mailbox
  Mailbox -. "code typed into the app" .-> App
```

Trust boundaries:

1. **Client to proxy.** Everything a client sends is untrusted: bodies, headers, `X-Session-Token`, `User-Agent`. TLS ends at nginx ([../deploy.md](../deploy.md)).
2. **Proxy to Gunicorn.** Only the last `DJANGO_TRUSTED_PROXY_COUNT` entries of `X-Forwarded-For` are believed; allauth's rate limits, the API throttles and axes all count by that address ([../api.md#throttling](../api.md#throttling)).
3. **Django to its stores.** Valkey and PostgreSQL hold live session keys in clear. Whoever reads either store can act as any signed-in user ([../security.md#valkey-access](../security.md#valkey-access)).
4. **Django to the mailbox.** Verification and reset codes, and the notifications, travel by email. Control of the mailbox is control of the account: that is what password reset means.

## Threats

S, T, R, I, D, E: spoofing, tampering, repudiation, information disclosure, denial of service, elevation of privilege. "Mitigated" means the template ships the control and a test proves it; "residual" is a risk the template accepts and the project may lower ([Residual risks](#residual-risks)).

| ID | Flow | STRIDE | Threat | Mitigation | Tests | Verdict |
| --- | --- | --- | --- | --- | --- | --- |
| T1 | Session token | S | Guessing a token | A Django session key: 32 characters of `[a-z0-9]` from `secrets`, about 165 bits | Django's own | Mitigated |
| T2 | Session token | I | Token stolen from the client's storage or from logs | Stored by the client ([Session tokens](#session-tokens)); never logged, filtered from Sentry ([../security.md#error-tracking](../security.md#error-tracking)); read from the header only, while a session cookie counts for staff only, with CSRF | `core/tests/test_sentry.py`, `core/tests/http/test_csrf_and_credentials.py` | Mitigated server side; client storage is the project's |
| T3 | Session token | S, E | Stolen token used for long | Ends after 7 days without a request or 14 days after the login, whichever comes first ([../security.md#session-lifetime](../security.md#session-lifetime)); ended by logout, password change, reset and deactivation | `core/tests/http/test_session_lifetime.py`, `apps/users/tests/http/test_account_journey.py`, `core/tests/http/test_negative_paths.py`, `apps/users/tests/services/test_user_deactivate.py` | Mitigated; residual: a stolen token works up to 14 days if it keeps being used |
| T4 | Login, signup | S | Session fixation: a token issued before authentication, or planted by an attacker, becomes authenticated | Django's `login()` gives the session a new key; the old token answers 410 | `apps/users/tests/http/test_session_fixation.py` | Mitigated |
| T5 | Login | S | Password guessing | allauth rate limits (`login` 30/min per IP, `login_failed` 10/min per IP and 5 per 5 minutes per address), Argon2id, password validators | `apps/users/tests/http/test_allauth_contract.py`, `apps/users/tests/http/test_security_events.py` | Mitigated |
| T6 | Login | I | Account enumeration by answer or timing | Same answer for an unknown address, a wrong password and the right password of a deactivated account, which also counts as a failed login ([../user-deletion/deactivate.md](../user-deletion/deactivate.md)); one password hash either way (allauth's and Django's backends hash a dummy password for an unknown address) | `core/tests/http/test_negative_paths.py` | Mitigated (probed: 93 ms against 94 ms, medians); **Fixed**: a deactivated account answered its right password with 401 |
| T7 | Signup, reset | I | Account enumeration by answer | Enumeration prevention: a taken address gets the same 401 `verify_email` answer and an "account already exists" email; a reset for any address gets the same pending flow, and a wrong reset code the same 400 `incorrect_code` whether or not the address has an account (`apps.users.views.PasswordResetView`; allauth answered 500 for an unknown one) | `apps/users/tests/http/test_headless_auth.py` | Mitigated |
| T8 | Signup | I | **Account enumeration by timing** | `AccountAdapter.send_account_already_exists_mail` hashes a throwaway password, so a taken address costs what a new account costs ([Signup](#signup)) | `apps/users/tests/http/test_signup_timing.py` | **Fixed** (was 26 ms vs 82 ms) |
| T9 | Signup, reset, resend | D | Email bombing an address | Per-address caps: `confirm_email` 1 per 10 s and 10 per hour, `reset_password` 5 per minute and 20 per hour, two resends per flow | `apps/users/tests/http/test_rate_limits.py` | Residual: up to about 30 emails an hour per address |
| T10 | Codes | S | Guessing a verification or reset code | 20^8 codes (about 2.6e10), three guesses per code, then the flow ends; verification codes last 10 minutes, reset codes 3 | `apps/users/tests/http/test_code_guessing.py`, `apps/users/tests/http/test_verification_code_lifetime.py` | Mitigated |
| T11 | Codes | S | Reusing a code, or using it from another session | A code works once, and only in the session that asked for it | `apps/users/tests/http/test_code_guessing.py` | Mitigated |
| T12 | Codes | R | Code guessing goes unseen | `email_verification_code_rejected` and `password_reset_code_rejected` logged at WARNING for the account ([../security.md#security-events](../security.md#security-events)) | `apps/users/tests/http/test_security_events.py` | **Fixed** (was not logged) |
| T13 | Password reset | S | A reset leaves the attacker's sessions alive | A reset ends every session of the account | `apps/users/tests/http/test_account_recovery.py` | Mitigated |
| T14 | Password reset | S | A reset code requested in another session still works after a reset | Lives at most 3 minutes, and only for whoever reads the mailbox | none | Residual |
| T15 | Email change | E | **Account takeover by adding an address, making it primary and removing the old one** | Reauthentication by password before each step; the primary address hears of an added address, the old address of a new primary, and the account of a removed address, a password change and a reset ([Email change](#email-change)) | `apps/users/tests/http/test_reauthentication.py`, `apps/users/tests/http/test_notifications.py` | **Fixed** (the owner was told nothing) |
| T16 | Email change | S | Claiming an address another account has | An address is verified once, for one account (`ACCOUNT_UNIQUE_EMAIL`); adding a taken address answers like a free one and sends its code to the address, which only its owner reads | `apps/users/tests/http/test_account_recovery.py` | Mitigated |
| T17 | Password change | S | Changing the password with a stolen token | The current password is required, at most five tries a minute, and each wrong one is a `current_password_rejected` security event; other sessions end, the current one gets a new token | `apps/users/tests/http/test_account_journey.py`, `apps/users/tests/http/test_security_events.py` | Mitigated; **Fixed**: a wrong current password was not logged |
| T18 | Concurrent sessions | S, R | An attacker's session hides among the owner's | Every login is logged by account; the user lists and ends their own sessions (`allauth.usersessions`, [../security.md#session-list](../security.md#session-list)); a password change ends all other sessions; staff can sign an account out in the admin | `apps/users/tests/http/test_security_events.py`, `apps/users/tests/http/test_session_list.py`, `apps/users/tests/http/test_account_journey.py`, `apps/users/tests/http/test_admin.py` | Residual: ending a session needs no reauthentication ([Residual risks](#residual-risks)) |
| T19 | Logout | S | Logout only forgets the token on the client | `DELETE /auth/session` deletes the session in PostgreSQL and Valkey; the token then answers 410 and the API 401 | `apps/users/tests/http/test_account_journey.py`, `core/tests/http/test_csrf_and_credentials.py` | Mitigated |
| T20 | Browser flow | T | CSRF through a session cookie | `HEADLESS_CLIENTS = ("app",)`: allauth's browser client, the one that uses cookies, is not mounted; the API takes the cookie only from staff, with CSRF | `apps/users/tests/http/test_headless_auth.py`, `core/tests/http/test_csrf_and_credentials.py` | Mitigated |
| T21 | Admin login | S | Password guessing on the admin | Secret `ADMIN_URL`; axes locks a username from one IP for 15 minutes after 5 failures; nginx limits each IP | `apps/users/tests/http/test_admin_lockout.py` | Residual: a distributed attack is only slowed |
| T22 | Admin login | D | Locking a staff member out | Locks are per username and IP, never per username alone | `apps/users/tests/http/test_admin_lockout.py` | Mitigated |
| T23 | Deactivation | E | A deactivated user keeps using a token | Deactivation deletes the user's sessions; a live session of an inactive user authenticates nobody | `apps/users/tests/services/test_user_deactivate.py`, `core/tests/http/test_negative_paths.py` | Mitigated |
| T24 | Stores | I | Reading session keys from PostgreSQL, Valkey or a backup | Valkey requires a password; production refuses weak secrets; the daily dumps leave out the rows of every table with session keys ([NEXT-STEPS.md#backups](../NEXT-STEPS.md#backups)) | `core/tests/test_production_valkey_guard.py`, `core/tests/test_backups.py` | Residual: keys are stored in clear |

## Session tokens

allauth's app client keeps the session in an `X-Session-Token` header, not a cookie. The token is the Django session key. allauth's specification asks the client to store the token from `meta.session_token`, overwrite it whenever a response carries a new one, send it on every request, and drop it on a 410.

Where the client stores it:

- A mobile or desktop app: the platform's protected store (Keychain on iOS and macOS, Keystore-backed storage on Android, the OS credential store on desktop). Not plain preferences, files or `AsyncStorage`.
- A single-page app in a browser: memory, or `sessionStorage` at most. Never `localStorage`: any script on the page reads it, so one XSS steals the session, and it outlives the tab ([OWASP: HTML5 Web Storage](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html#html5-web-storage-api)). Since the token is readable by JavaScript, the frontend's own XSS defenses (a strict CSP, no `innerHTML` with user data) are what protect it. A browser frontend that should not hold the token at all needs allauth's browser client, which uses an `HttpOnly` cookie and CSRF; the template does not mount it ([A browser client](#a-browser-client)).

Lifetime, rotation and revocation:

- A session ends after `SESSION_COOKIE_AGE` (7 days) without a request, or `SESSION_ABSOLUTE_AGE` (14 days) after the login however active it is ([../security.md#session-lifetime](../security.md#session-lifetime)). A stolen token therefore stops working two weeks after the login at the latest, sooner if nobody uses it for a week.
- The token changes at every authentication: signup verification, login and a password change hand out a new one ([Session fixation](#session-fixation)). Reauthentication keeps it: it only opens a 300-second window for email changes, for the client that already holds the token.
- Logout, a password change or reset, deactivation and a `SECRET_KEY` rotation without fallback end sessions on the server ([../security.md#rotating-secret_key](../security.md#rotating-secret_key)).

### A browser client

The template does not mount allauth's browser client because what it needs depends on where the frontend is served, which the template does not know. Mounting it (`HEADLESS_CLIENTS = ("browser", "app")`) also needs:

- **The frontend and the API on one site.** The session is a cookie, so allauth asks for one domain with path routing, or subdomains that share the session cookie's domain (`SESSION_COOKIE_DOMAIN`, `CSRF_COOKIE_DOMAIN`) ([allauth: headless specification, section "Browser Usage"](https://docs.allauth.org/en/latest/headless/openapi-specification/)). A cookie with a `Domain` cannot keep the `__Host-` prefix production gives it ([MDN: cookie prefixes](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie#cookie_prefixes)), so subdomain routing gives up the prefix; one domain keeps it.
- **A CSRF cookie the frontend can read.** The frontend sends the token from the cookie, as allauth's React example does, so `CSRF_COOKIE_HTTPONLY` goes back to Django's default, `False`; Django notes the flag adds no protection ([Django: CSRF_COOKIE_HTTPONLY](https://docs.djangoproject.com/en/6.0/ref/settings/#csrf-cookie-httponly)). The frontend's origin goes in `DJANGO_CSRF_TRUSTED_ORIGINS`, and `CORS_ALLOW_CREDENTIALS = True` if it is another origin.
- **The session cookie on `/api/v1/` for every user.** `cookieAuth` accepts only staff today ([../api.md#permissions-and-public-endpoints](../api.md#permissions-and-public-endpoints)); with Ninja's CSRF check it would serve any user, which changes the contract's security scheme and [ADR 0002](../decisions/0002-accounts-through-allauth-headless.md).

## Session fixation

An attacker who gets a victim's app to use a token the attacker knows waits for the victim to log in with it. allauth hands any anonymous client a token (a reset request is enough), so the attack starts easily. It fails because Django's `login()` gives the session a new key when it authenticates: the response carries the new token and the old one answers 410. Probed with a token from a reset request planted before a login, and with the signup token after its code was verified.

## Codes

Verification and reset codes are 8 characters from a 20-letter alphabet with no vowels, so about 2.6e10 values. allauth ends the flow after three wrong guesses: the right code is refused afterwards, and the client must start again, which sends a new code within the email caps. A code works once, only within the session that asked for it, and expires after 10 minutes (verification, `ACCOUNT_EMAIL_VERIFICATION_BY_CODE_TIMEOUT`) or 3 minutes (reset; the 3 minutes restart once the code is confirmed). An attacker who tries three codes per new flow, at the 20 resets an hour the caps allow, has one chance in about 4e8 per hour.

Each wrong code is logged as a security event for the account it belonged to, so an alert can watch for guessing.

## Signup

allauth's enumeration prevention answers a signup with a taken address like a new one: the same 401 with a pending `verify_email` flow, and an email to the address instead of an account. The answer gave nothing away, but its time did: a new account costs a password hash and the taken address did not, so with production's Argon2 cost a taken address answered in 26 ms and a new one in 82 ms (medians of 8, the ranges did not overlap). `AccountAdapter.send_account_already_exists_mail` now hashes a throwaway password, as allauth's login backend does for an unknown address. Measured again: 90 ms against 104 ms, with overlapping ranges. What remains are the two rows a new account inserts. An attacker gets at most 10 samples an hour per address (the `confirm_email` cap), too few to tell 14 ms apart through network jitter.

Email bombing: every signup with a taken address, reset request and resend sends an email. The caps per address (`confirm_email`, `reset_password`, and two resends per flow) hold one address to about 30 emails an hour, whatever the number of IPs (`ACCOUNT_RATE_LIMITS` in `config/settings/base.py`, merged with allauth's defaults). Lower them if that is still too many for your domain's reputation.

## Squatted addresses

Anyone can sign up with an address they do not own. With mandatory verification the account cannot sign in, but it holds the address: `User.email` is unique, so the owner, signed in with another address, can add and verify it but not make it primary (400 `email_taken`, [../api.md](../api.md)). allauth lets only one account verify an address (`ACCOUNT_UNIQUE_EMAIL`), so once the owner verifies it the other claim can never be verified.

When an address is verified, by a code, a link or a password reset, `apps/users/email_claims.py` anonymizes every account that holds it unverified and was never used: no sign-in (`last_login` empty), no verified address, not staff or superuser (`email_release_unverified_claims` in `apps/users/services.py`, then [anonymize](../user-deletion/anonymize.md)). The address is free at once, and `unverified_account_anonymized` is logged for the anonymized account ([../security.md#security-events](../security.md#security-events)). An account that was used keeps its claim, and an operator decides. The owner of the address can also take the squatting account itself: signing up with the address sends "account already exists", and a password reset verifies the address and ends the squatter's sessions.

## Email change

With a stolen session token alone, an attacker cannot change the account's addresses: adding, removing or promoting one asks for the password again ([../security.md#reauthentication](../security.md#reauthentication)). With the token and the password (a phished or reused password), the chain was: add an address the attacker owns, verify it, make it primary, remove the owner's. After that the attacker resets the password at will, and the owner received no email at all.

The template now sends account notifications (`ACCOUNT_EMAIL_NOTIFICATIONS = True`), the "notification-only email to the current address" the OWASP Authentication cheat sheet describes for an account without MFA:

- an added address, once verified, to the primary address (`apps/users/notifications.py`: allauth sends nothing for it);
- a new primary address, to the old one;
- a removed address, a password change and a password reset, to the primary address.

Each names the IP address and time of the change and tells the owner to reset the password, which ends every session. The notification does not stop the takeover: an owner who reads it in time takes the account back. Requiring a confirmation from the old address before a new one becomes primary, as the cheat sheet recommends, is not something allauth offers; MFA ([mfa.md](mfa.md)) is the stronger answer.

## Concurrent sessions

A user may be signed in on any number of devices. Logout ends only the session it is sent with; a password change ends all the others. Every login is a security event by account ([../security.md#security-events](../security.md#security-events)). A user lists their sessions, with the IP address and user agent of each login, and ends any of them: `GET` and `DELETE /_allauth/app/v1/auth/sessions` from `allauth.usersessions` ([../security.md#session-list](../security.md#session-list)). Ending one asks for no reauthentication, so a stolen token can end the owner's other sessions; it cannot keep the owner out, who logs in again and changes the password.

## CSRF

CSRF needs a credential the browser sends on its own: a cookie. The app client uses none, and the browser client, which does, is not mounted (`/_allauth/browser/v1/` is a 404). The one cookie the API reads is the staff session of the admin and, outside production, of Swagger, and Ninja then checks the CSRF token on every write ([../api.md#permissions-and-public-endpoints](../api.md#permissions-and-public-endpoints)). The admin is Django's, with its CSRF middleware.

## Residual risks

- **Sessions of up to two weeks.** A stolen token that keeps being used works until logout, a password change or 14 days after the login. For data worth more than that, lower `SESSION_COOKIE_AGE` and `SESSION_ABSOLUTE_AGE` ([../security.md#session-lifetime](../security.md#session-lifetime)) and let the app log in again, or add MFA.
- **Client storage is the client's.** The server cannot see where a token is kept; follow [Session tokens](#session-tokens).
- **Session keys in clear in the stores (T24).** Django stores the key, not a hash of it. Anyone who reads PostgreSQL, Valkey or a backup of either can use every live session. Keep both off the network, require the Valkey password, encrypt backups. The documented daily dump leaves out `django_session` and the session list's `usersessions_usersession`, which stores the same keys; the one-off dump before a PostgreSQL major upgrade keeps them ([deploy.md#postgresql-major-upgrade](../deploy.md#postgresql-major-upgrade)).
- **Ending a session needs no reauthentication (T18).** A user who suspects a stolen token sees it in the session list and ends it, or changes the password, or asks staff to run "Sign out selected users" ([../security.md#session-list](../security.md#session-list)). allauth does not ask for the password again before ending a session, so the thief can end the owner's other sessions too.
- **Pending reset codes (T14).** A reset does not cancel a code requested in another session; it expires within 3 minutes and only helps someone who already reads the mailbox.
- **Mailbox takeover is account takeover.** Codes and notifications go to the address; MFA is the only defense against a stolen mailbox.
- **Email volume (T9).** About 30 emails an hour can reach one address; alert on bounces and complaints ([../email.md#bounces-and-complaints](../email.md#bounces-and-complaints)).
- **Admin guessing from many IPs (T21).** axes counts per username and IP; a secret `ADMIN_URL` and nginx's per-IP limit slow a distributed attack, they do not stop it. Put the admin behind a VPN or an IP allowlist if it matters.
- **Notifications do not block (T15).** They tell the owner after the fact.
