# Authentication threat model

How accounts can be attacked in this template, what stops each attack, and what is left to the project. The flows are allauth headless's under `/_allauth/app/v1/` (signup, login, logout, email verification and password reset by code, password change, email management, reauthentication), the `X-Session-Token` the API takes, and the Django admin login. Reviewed in December 2026 against Django 6.1, django-allauth 65.23 and django-axes 9.1, with STRIDE per flow. Every threat below was also tried with real HTTP requests against Gunicorn running the template, with production's Argon2 cost.

Sources: allauth's headless API specification (`allauth/headless/spec/doc/description.md`, shipped with the package and published at <https://docs.allauth.org/en/latest/headless/openapi-specification/>), and the OWASP [Session Management](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html), [Authentication](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) and [Forgot Password](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html) cheat sheets.

## Signup

allauth's enumeration prevention answers a signup with a taken address like a new one: the same 401 with a pending `verify_email` flow, and an email to the address instead of an account. The answer gave nothing away, but its time did: a new account costs a password hash and the taken address did not, so with production's Argon2 cost a taken address answered in 26 ms and a new one in 82 ms (medians of 8, the ranges did not overlap). `AccountAdapter.send_account_already_exists_mail` now hashes a throwaway password, as allauth's login backend does for an unknown address. Measured again: 90 ms against 104 ms, with overlapping ranges. What remains are the two rows a new account inserts. An attacker gets at most 10 samples an hour per address (the `confirm_email` cap), too few to tell 14 ms apart through network jitter.

Email bombing: every signup with a taken address, reset request and resend sends an email. The caps per address (`confirm_email`, `reset_password`, and two resends per flow) hold one address to about 30 emails an hour, whatever the number of IPs (`ACCOUNT_RATE_LIMITS` in `config/settings/base.py`, merged with allauth's defaults). Lower them if that is still too many for your domain's reputation.

## Email change

With a stolen session token alone, an attacker cannot change the account's addresses: adding, removing or promoting one asks for the password again ([../security.md#reauthentication](../security.md#reauthentication)). With the token and the password (a phished or reused password), the chain was: add an address the attacker owns, verify it, make it primary, remove the owner's. After that the attacker resets the password at will, and the owner received no email at all.

The template now sends account notifications (`ACCOUNT_EMAIL_NOTIFICATIONS = True`), the "notification-only email to the current address" the OWASP Authentication cheat sheet describes for an account without MFA:

- an added address, once verified, to the primary address (`apps/users/notifications.py`: allauth sends nothing for it);
- a new primary address, to the old one;
- a removed address, a password change and a password reset, to the primary address.

Each names the IP address and time of the change and tells the owner to reset the password, which ends every session. The notification does not stop the takeover: an owner who reads it in time takes the account back. Requiring a confirmation from the old address before a new one becomes primary, as the cheat sheet recommends, is not something allauth offers; MFA ([mfa.md](mfa.md)) is the stronger answer.
