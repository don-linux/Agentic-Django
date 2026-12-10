# Authentication threat model

The account flows are allauth headless's under `/_allauth/app/v1/`, the `X-Session-Token` the API takes, and the admin login. Sources: [allauth headless specification](https://docs.allauth.org/en/latest/headless/openapi-specification/), OWASP [Session Management](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html), [Authentication](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) and [Forgot Password](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html). The full STRIDE table of the original review is on the [`evidence` branch](https://github.com/don-linux/Agentic-Django/blob/evidence/docs/auth/threat-model.md).

Trust boundaries: everything a client sends is untrusted; only the last `DJANGO_TRUSTED_PROXY_COUNT` `X-Forwarded-For` hops are believed; Valkey and PostgreSQL hold live session keys; control of the mailbox is control of the account.

## Controls

- Guessing: allauth rate limits per IP and per address, Argon2id, password validators.
- Enumeration: the same answer and the same hashing time for unknown, wrong and deactivated accounts, on login and [signup](#signup).
- Stolen tokens: never logged, filtered from Sentry, ended by idle and absolute lifetimes ([../security.md#session-lifetime](../security.md#session-lifetime)).
- [Session fixation](#session-fixation), [codes](#codes), [squatted addresses](#squatted-addresses), [email change](#email-change): below.

## Session tokens

The client stores `meta.session_token`, replaces it whenever a response carries a new one, and drops it on a 410.

- Mobile or desktop: the platform's protected store (Keychain, Keystore).
- Browser SPA: memory or `sessionStorage`, never `localStorage`. A browser frontend that should not hold the token needs allauth's browser client (`HEADLESS_CLIENTS`), an `HttpOnly` cookie and CSRF on one site.

## Session fixation

Django's `login()` gives the session a new key on every authentication; the old token answers 410.

## Codes

Verification and reset codes are 8 characters from a 20-letter alphabet. Three wrong guesses end the flow; codes expire after 10 minutes (verification) or 3 (reset). Each wrong code is a security event.

## Signup

A taken address gets the same 401 and the same hashing time as a new one, plus an email to the owner. Caps per address keep email bombing to about 30 emails an hour (`ACCOUNT_RATE_LIMITS`).

## Squatted addresses

Anyone can sign up with an address they do not own. When the owner verifies it, every unused, unverified account holding it is [anonymized](../user-deletion.md#anonymize) (`apps/users/email_claims.py`). An account that was used keeps its claim; an operator decides.

## Email change

Changing addresses needs the password again ([../security.md#reauthentication](../security.md#reauthentication)). With token and password, an attacker could still swap the addresses, so the owner gets a notification for an added, promoted or removed address and for password changes. MFA ([README.md#mfa](README.md#mfa)) is the stronger answer.

## Concurrent sessions

Users list their sessions and end any of them ([../security.md#session-list](../security.md#session-list)). A password change ends all the others.

## CSRF

The app client sends no cookie, and the browser client is not mounted. The only cookie the API reads is the staff session, and Ninja checks CSRF on every write.

## Residual risks

- A stolen token in use works for up to 14 days: shorten the lifetimes or add MFA for valuable data.
- Client storage is the client's job.
- Session keys are stored in clear in PostgreSQL and Valkey: keep both off the network and encrypt backups.
- Ending a session needs no reauthentication, so a thief can end the owner's other sessions.
- A reset does not cancel a code requested in another session; it expires in 3 minutes.
