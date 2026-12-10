# Email in production

Verification is mandatory, so without working email nobody can finish signing up. Production uses Django's SMTP backend through `MAILERS` and the `DJANGO_MAILER_*` variables, which works with any provider, and it refuses to start with example values (`config/settings/guards.py`).

## How it works

- allauth sends verification and password-reset codes synchronously, inside the request. That is on purpose: the code never sits in the Celery broker. To send email through Celery instead, see [Optional: sending email through Celery](#optional-sending-email-through-celery).
- The request waits up to `DJANGO_MAILER_TIMEOUT` seconds (default 10) for each SMTP step.
- Production sends through Django's SMTP backend, which checks the provider's certificate and host name on STARTTLS and on implicit TLS, against the system's CA bundle: without a client certificate its `ssl_context` is `ssl.create_default_context()` ([Django: SMTP backend](https://docs.djangoproject.com/en/6.1/topics/email/#smtp-backend)). `core/tests/test_mail.py` refuses a self-signed server and a certificate for another host name. A provider with a private CA needs that CA in the image's bundle (or `SSL_CERT_FILE`). Production refuses any other SMTP backend. Production refuses plain SMTP: `DJANGO_MAILER_USE_TLS` (STARTTLS) or `DJANGO_MAILER_USE_SSL` (implicit TLS) must be on, a relay on the host included ([OWASP ASVS 5.0 12.3.1](https://github.com/OWASP/ASVS/blob/v5.0.0/5.0/en/0x21-V12-Secure-Communication.md), encrypted outbound connections with no fallback). The verification and reset codes sign users in, and the SMTP password travels in the same session.
- A verification code works for 10 minutes (`ACCOUNT_EMAIL_VERIFICATION_BY_CODE_TIMEOUT`) and a password-reset code for 3 (allauth's default), each for 3 attempts. Verifying the signup code signs the account in, and ASVS 5.0 V6.5.5 caps such a code at 10 minutes.
- When SMTP fails, `apps.users.adapters.AccountAdapter` logs the error and the request still returns the normal pending flow. The client can ask for a new code at `POST /_allauth/app/v1/auth/email/verify/resend`, up to two times per flow; logging in again starts a new flow.
- Error reports go to `DJANGO_ADMINS` (nobody by default, and nobody while `SENTRY_DSN` is set, since Sentry already reports errors) through the `admin-logging` mailer, which drops the message instead of failing when SMTP is down.
- Development sends to Mailpit (<http://localhost:8025>), and tests use the in-memory backend.

Failures and addressing:

- Only transport errors are swallowed: `smtplib.SMTPException` is an `OSError`, like a refused connection, a timeout or a certificate the system does not trust. A template error still fails the request. The log line names the template and the error class, with no traceback: never log an email body (it holds the verification or reset code) or the recipient (`SMTPRecipientsRefused` carries it).
- Error emails must never raise while Django is already handling a 500, and with `MAILERS` defined `AdminEmailHandler` no longer passes `fail_silently` on its own, so the `admin-logging` mailer sets it.
- `DJANGO_ADMINS` is a comma-separated list of addresses, each optionally `"Name" <email>` (no commas in names). In `docker/prod/.env`, quote the whole value for Compose.
- Every account email shares `DJANGO_DEFAULT_FROM_EMAIL` and the subject prefix `DJANGO_EMAIL_SUBJECT_PREFIX`. allauth's prefix must be set, because without `django.contrib.sites` it has no site name to fall back to.
- Every account email carries `Auto-Submitted: auto-generated`, so vacation replies and other autoresponders do not answer it ([RFC 3834, section 5](https://www.rfc-editor.org/rfc/rfc3834#section-5)), and a `Message-ID` on the domain of `DJANGO_DEFAULT_FROM_EMAIL`. Django would name it after the host, which in a container is the container's random id rather than a domain ([RFC 5322, section 3.6.4](https://www.rfc-editor.org/rfc/rfc5322#section-3.6.4)); a provider's API may still replace it.
- The context keys `email_signature_name` and `frontend_url` are defaults for `base_message.txt`; a value allauth already put in the context wins.

What production checks:

- Production refuses to start until `DJANGO_MAILER_HOST`, `DJANGO_DEFAULT_FROM_EMAIL` and `FRONTEND_URL` are real. `DJANGO_MAILER_HOST` cannot be loopback, which inside the container is the container itself: a relay on the host is `host.docker.internal`, with `extra_hosts: ["host.docker.internal:host-gateway"]` on the services that send email. Also refused: no `example.com` or `localhost` in From and `FRONTEND_URL`, not TLS and SSL at once, and neither of them (plain SMTP). The SMTP variables are `DJANGO_MAILER_HOST`, `DJANGO_MAILER_PORT`, `DJANGO_MAILER_USERNAME`, `DJANGO_MAILER_PASSWORD`, `DJANGO_MAILER_USE_TLS` and `DJANGO_MAILER_USE_SSL`, one per option of Django's `MAILERS` setting. Gmail only suits a prototype.

## Templates

allauth renders plain-text emails only; the API renders no HTML. The overrides live in `templates/account/email/`, and each message extends `base_message.txt`. Its signature starts with the RFC 3676 delimiter, two dashes and a space. The trailing space is part of it, so the template keeps a comment right after it that stops editors and hooks from stripping the space. The signature name comes from `DJANGO_EMAIL_SIGNATURE_NAME`.

Every account email the template sends, and its files:

| Email | Sent when | Templates |
| --- | --- | --- |
| Verification code after signup | Signup, a resend, a login while the address is unverified | `email_confirmation_signup_message.txt`, subject `email_confirmation_subject.txt` |
| Verification code for an added address | `POST /_allauth/app/v1/account/email` | `email_confirmation_message.txt`, subject `email_confirmation_subject.txt` |
| Password reset code | A reset request for an address with an account | `password_reset_code_message.txt`, `password_reset_code_subject.txt` |
| Account already exists | A signup with an address that has an account (enumeration prevention) | `account_already_exists_message.txt`, `account_already_exists_subject.txt` |
| No account | A reset request for an address without an account (enumeration prevention) | `unknown_account_message.txt`, `unknown_account_subject.txt` |
| Password changed or reset | A password change, or a reset by code; to the primary address | `password_changed_*`, `password_reset_*` |
| Address added | A new address is verified (allauth adds it then); to the primary address (`apps/users/notifications.py`) | `email_added_*` |
| Primary address changed | Another address becomes primary; to the old one | `email_changed_*` |
| Address removed | An address is removed; to the primary address | `email_deleted_*` |

These notifications extend `base_notification.txt`, which adds the client IP and the time of the change, always in UTC whatever `DJANGO_TIME_ZONE` is (a local abbreviation such as `IST` or `CST` is ambiguous), and tells the owner to reset the password if it was not them. They leave out the user agent allauth passes: it is text the client chose. `ACCOUNT_EMAIL_NOTIFICATIONS = True` turns them on; why is in [auth/threat-model.md](auth/threat-model.md#email-change).

Flows the template leaves off fall back to allauth's stock English templates, which talk about a browser and a site. Add your own `templates/account/email/` files before turning one on:

- `password_set`, sent when a user without a usable password sets one. The template cannot reach it: setting a password asks for reauthentication, and such a user has no password to reauthenticate with until MFA is on ([auth/mfa.md](auth/mfa.md)).
- Login by code (`ACCOUNT_LOGIN_BY_CODE_ENABLED`), and reauthentication by code if `ACCOUNT_REAUTHENTICATION_METHODS` adds `"code"`: `login_code`.
- MFA ([auth/mfa.md](auth/mfa.md)): its notifications live in `templates/mfa/email/` (`totp_activated`, `totp_deactivated`, `recovery_codes_generated`, `webauthn_added`, `webauthn_removed`).

Each needs a `_subject.txt` and a `_message.txt` that extends `account/email/base_message.txt`. `base_message.txt` turns autoescaping off for every block, because a plain-text email is not HTML; a subject template stands alone, so it turns it off itself.

## Choosing a provider

Any transactional provider with SMTP works without code changes. Typical values (confirm them in the provider's docs, they change):

| Provider | `DJANGO_MAILER_HOST` | Port | Username / password |
| --- | --- | --- | --- |
| Amazon SES | `email-smtp.<region>.amazonaws.com` | 587 | SMTP credentials created in the SES console (not your IAM keys) |
| Postmark | `smtp.postmarkapp.com` | 587 | The server API token as both username and password |
| Resend | `smtp.resend.com` | 587 | Username `resend`, password an API key |
| Brevo | `smtp-relay.brevo.com` | 587 | Your SMTP login and an SMTP key |
| Mailgun | `smtp.mailgun.org` | 587 | The domain's SMTP user and password |

- Port 587 uses STARTTLS: `DJANGO_MAILER_USE_TLS=True`, `DJANGO_MAILER_USE_SSL=False`.
- Port 465 uses implicit TLS: `DJANGO_MAILER_USE_SSL=True`, `DJANGO_MAILER_USE_TLS=False`. Never both; production refuses that.
- Gmail is fine for a prototype only: it needs an app password (<https://myaccount.google.com/apppasswords>), has a low daily limit, and rewrites any From that is not the account or one of its aliases.

## DNS for deliverability

- Send from an address on your own domain (`DJANGO_DEFAULT_FROM_EMAIL`).
- Verify the domain with the provider, then publish the SPF include and the DKIM records it gives you.
- Add DMARC, starting with `v=DMARC1; p=none; rua=mailto:dmarc@<domain>` and tightening to `quarantine` and then `reject` once the reports are clean.
- If the provider supports a custom return-path, use a subdomain such as `mail.<domain>`.

Without SPF and DKIM aligned with the From domain, Gmail and Outlook send verification codes to spam or reject them.

## VPS notes

- Do not run your own mail server.
- Many VPS providers block outbound port 25, and some block 465 and 587 on new accounts until you ask support.
- Test from the server:

  ```bash
  docker compose -f docker/prod/compose.yaml exec django python manage.py sendtestemail you@your-domain
  ```

- If the SMTP ports stay blocked, use a provider's HTTP API instead: see [Optional: provider HTTP API with django-anymail](#optional-provider-http-api-with-django-anymail).

## Optional: provider HTTP API with django-anymail

The template sends through SMTP, which every provider offers. Switch to the provider's HTTPS API (port 443) when the VPS blocks outbound SMTP ports, or when you want the provider's webhooks for bounces and complaints. [django-anymail](https://anymail.dev/) does it and supports Django 6.1's `MAILERS`. This is a recipe: the template does not ship the dependency.

1. On the host, `uv add --no-sync "django-anymail[postmark]==15.2"`, with your provider's extra (`amazon-ses`, `brevo`, `mailgun`, `postmark`, `resend`, ...), then `uv sync --locked` in the dev container.
2. Add `"anymail"` to `THIRD_PARTY_APPS` in `config/settings/base.py`. Anymail asks for it always, and its webhook views need it.
3. Add the key to `ProductionEnv` in `config/settings/env.py` (`DJANGO_POSTMARK_SERVER_TOKEN: SecretStr`, required). In `config/settings/production.py`, replace the SMTP `MAILERS["default"]` with the provider's backend and read the key from `_env`. Option names differ per provider: Postmark takes `server_token`, Mailgun `api_key` and `sender_domain`, and Amazon SES uses boto3's credentials. Check your provider's page on anymail.dev.

   ```python
   MAILERS: dict[str, dict[str, Any]] = {
       "default": {
           "BACKEND": "anymail.backends.postmark.EmailBackend",
           "OPTIONS": {
               "server_token": _env.DJANGO_POSTMARK_SERVER_TOKEN.get_secret_value()
           },
       },
   }
   ```

   Keep the `MAILERS["admin-logging"]` block below it. It copies the default backend and adds `fail_silently`, so a provider outage during an error report never turns a 500 into a dropped connection.
4. Remove the SMTP settings production no longer reads: the `DJANGO_MAILER_*` fields of `ProductionEnv` (`DJANGO_MAILER_HOST` has no default there, so production would refuse to start without it), their lines in `docker/prod/.env.example` and their rows in `docs/environment/production.md`. Add the new variable to the example and to the table. `scripts/checks/env_reference.py` fails while the class, the example and the table disagree. The production guard (`config/settings/guards.py`) already accepts `anymail.*` backends; it still requires a real From address and `FRONTEND_URL`.
5. Optionally, mount `anymail.urls` for the provider's tracking webhooks (with the webhook secret the provider page describes), and stop sending to addresses that bounced or complained.

## Optional: sending email through Celery

Email that carries no secret and may wait (notifications, digests, receipts) can go through the worker; codes and reset links never do: [cookbook/email-through-celery.md](cookbook/email-through-celery.md).

## Bounces and complaints

Watch the provider's dashboard. Repeated bounces and spam complaints hurt the domain's reputation, and with it every verification code you send. The rate limits on resend and password reset exist partly for this reason: per address, at most 20 password-reset emails and 10 verification codes an hour (`ACCOUNT_RATE_LIMITS` in `config/settings/base.py`), on top of allauth's per-minute and per-IP limits. Raise or lower them per project.

## Checklist

- [ ] `DJANGO_MAILER_HOST`, `DJANGO_MAILER_PORT`, TLS or SSL (not both), `DJANGO_MAILER_USERNAME`, `DJANGO_MAILER_PASSWORD`
- [ ] `DJANGO_DEFAULT_FROM_EMAIL` on the verified domain
- [ ] `FRONTEND_URL` set to the real frontend (it signs every email)
- [ ] SPF, DKIM and DMARC published
- [ ] `sendtestemail` received in Gmail and Outlook, and not in spam
