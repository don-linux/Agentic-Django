# Authentication threat model

The account flows are allauth headless's under `/_allauth/`, the session token or cookie the API takes, and the admin login. Sources: [allauth headless specification](https://docs.allauth.org/en/latest/headless/openapi-specification/), OWASP [Session Management](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html), [Authentication](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) and [Forgot Password](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

Trust boundaries: everything a client sends is untrusted; only the last `DJANGO_TRUSTED_PROXY_COUNT` `X-Forwarded-For` hops are believed; PostgreSQL holds live session keys; control of the mailbox is control of the account.

## Controls

- Guessing: allauth rate limits per IP and per address, Argon2id, password validators.
- Enumeration: login answers alike, in the same hashing time, for unknown, wrong and deactivated accounts, and so does a password-reset request. [Signup](#signup) does not hide it from someone who looks closer ([residual risks](#residual-risks)).
- Stolen tokens: never logged, filtered from Sentry, ended by idle and absolute lifetimes ([../security.md#session-lifetime](../security.md#session-lifetime)).
- [Session fixation](#session-fixation), [codes](#codes), [squatted addresses](#squatted-addresses), [email change](#email-change): below.

## Session tokens

- Browser: an `HttpOnly`, `SameSite=Lax` cookie that scripts cannot read ([../clients.md#browser](../clients.md#browser)). Do not use the app client in a browser: any script on the page could take the token.
- Mobile or desktop: the token, in the platform's protected store ([../clients.md#mobile-and-desktop](../clients.md#mobile-and-desktop)). Sent as a cookie it is ignored, so a staff member's token does not open the admin; a cookie sent as a token is ignored too.

## Session fixation

Django's `login()` gives the session a new key on every authentication; the old token answers 410.

## Codes

Verification and reset codes are 8 characters from a 20-letter alphabet. Three wrong guesses end the flow; codes expire after 10 minutes (verification) or 3 (reset). Each wrong code is a security event.

## Signup

A taken address gets the same 401 as a new one, plus an email to the owner. Caps per address keep email bombing to about 30 emails an hour (`ACCOUNT_RATE_LIMITS`).

## Squatted addresses

Anyone can sign up with an address they do not own, but cannot use the account without its code. The owner

- without an account takes that one over by resetting the password, which ends the other password;
- with an account can add and verify the address, and sign in with it. Making it primary is 400 `email_taken` while the other account holds it: an operator [anonymizes](../user-deletion.md#anonymize) that account.

## Email change

Changing addresses needs the password again ([../security.md#reauthentication](../security.md#reauthentication)). With token and password, an attacker could still swap the addresses, so the owner gets a notification for an added, promoted or removed address and for password changes. A reset does not remove an address the attacker added, so the notice says to remove it. MFA ([README.md#mfa](README.md#mfa)) is the stronger answer.

## Concurrent sessions

Users list their sessions and end any of them ([../security.md#session-list](../security.md#session-list)). A password change ends all the others.

## CSRF

A request with the session token needs no CSRF check, since a browser never adds that header by itself. With the session cookie, Ninja checks CSRF on every write to the API and Django on every `/_allauth/browser/` write.

## Residual risks

- A stolen token in use works for up to 30 days, a cookie for 14: shorten the lifetimes or add MFA for valuable data.
- Client storage is the client's job.
- Whether an address has an account can be learned at signup: a taken one is answered sooner, since no password is hashed, and the error of a login with the same password afterwards says whether it was. Each try emails the address, and signups are limited per IP.
- An attacker with the token and the password who removes the owner's address keeps the account until an operator steps in.
- Session keys are stored in clear in PostgreSQL: keep it off the network and encrypt backups.
- Ending a session needs no reauthentication, so a thief can end the owner's other sessions.
