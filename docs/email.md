# Email in production

Verification is mandatory, so signup needs working email. Production uses Django's SMTP backend via `MAILERS` and `DJANGO_MAILER_*` (any provider) and refuses example values (`config/settings/guards.py`).

## How it works

- allauth sends codes synchronously in the request, so a code never sits in the broker ([Celery option](#optional-sending-email-through-celery) for other mail). Each SMTP step waits up to `DJANGO_MAILER_TIMEOUT` (10 s).
- TLS is required: `DJANGO_MAILER_USE_TLS` (STARTTLS) or `DJANGO_MAILER_USE_SSL` (implicit), not both, host relays included ([ASVS 12.3.1](https://github.com/OWASP/ASVS/blob/v5.0.0/5.0/en/0x21-V12-Secure-Communication.md)). Django's backend verifies certificate and host name against the system bundle ([docs](https://docs.djangoproject.com/en/6.1/topics/email/#smtp-backend); `core/tests/test_mail.py`); a private CA goes in the bundle or `SSL_CERT_FILE`. Other backends are refused (except `anymail.*`).
- Codes: verification 10 minutes (`ACCOUNT_EMAIL_VERIFICATION_BY_CODE_TIMEOUT`, ASVS V6.5.5), reset 3 minutes, 3 attempts each.
- SMTP failure: `AccountAdapter` logs it (template name and error class only: never the body, which holds the code, nor the recipient) and returns the normal pending flow; the client resends (`POST /_allauth/app/v1/auth/email/verify/resend`, twice per flow). Only transport errors (`OSError`) are swallowed; template errors fail the request.
- Error reports go to `DJANGO_ADMINS` (none by default, none while `SENTRY_DSN` is set) through the `admin-logging` mailer, which sets `fail_silently` (with `MAILERS`, `AdminEmailHandler` no longer does). `DJANGO_ADMINS` is comma separated, optionally `"Name" <email>`; quote the whole value for Compose.
- All account mail shares `DJANGO_DEFAULT_FROM_EMAIL` and `DJANGO_EMAIL_SUBJECT_PREFIX` (required: without `django.contrib.sites` allauth has no site name).
- Every account email carries `Auto-Submitted: auto-generated` ([RFC 3834](https://www.rfc-editor.org/rfc/rfc3834#section-5)) and a `Message-ID` on the From domain (Django would use the container id).
- `email_signature_name` and `frontend_url` are context defaults for `base_message.txt`.
- Dev sends to Mailpit (<http://localhost:8025>); tests use locmem.

What production checks: real `DJANGO_MAILER_HOST`, `DJANGO_DEFAULT_FROM_EMAIL`, `FRONTEND_URL`; the host is not loopback (a host relay is `host.docker.internal` with `extra_hosts: ["host.docker.internal:host-gateway"]`); no example/localhost From or `FRONTEND_URL`; exactly one of TLS/SSL.

## Templates

Plain text only, in `templates/account/email/`, each extending `base_message.txt`. Its signature starts with the RFC 3676 delimiter (two dashes and a space); the comment after it keeps editors from stripping the trailing space. Name from `DJANGO_EMAIL_SIGNATURE_NAME`.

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

- Notifications extend `base_notification.txt`: client IP and time in UTC (local abbreviations are ambiguous), and a reset prompt; the client-chosen user agent is left out. `ACCOUNT_EMAIL_NOTIFICATIONS = True` ([why](auth/threat-model.md#email-change)).
- Flows left off fall back to allauth's browser-oriented English templates; add your own (`_subject.txt` + `_message.txt` extending `account/email/base_message.txt`) before enabling: `password_set` (unreachable until MFA, [auth/mfa.md](auth/mfa.md)), `login_code`, and MFA notifications in `templates/mfa/email/`.
- `base_message.txt` turns autoescaping off for its blocks; a subject template turns it off itself.

## Choosing a provider

Any SMTP provider works. Typical values (confirm in the provider's docs):

| Provider | `DJANGO_MAILER_HOST` | Port | Username / password |
| --- | --- | --- | --- |
| Amazon SES | `email-smtp.<region>.amazonaws.com` | 587 | SMTP credentials created in the SES console (not your IAM keys) |
| Postmark | `smtp.postmarkapp.com` | 587 | The server API token as both username and password |
| Resend | `smtp.resend.com` | 587 | Username `resend`, password an API key |
| Brevo | `smtp-relay.brevo.com` | 587 | Your SMTP login and an SMTP key |
| Mailgun | `smtp.mailgun.org` | 587 | The domain's SMTP user and password |

- Port 587: `DJANGO_MAILER_USE_TLS=True`; port 465: `DJANGO_MAILER_USE_SSL=True`. Never both.
- Gmail only for a prototype (app password, low limit, rewrites From).

## DNS for deliverability

Send from your own domain, verify it with the provider, publish its SPF and DKIM records, and add DMARC starting at `p=none` with reports, tightening once clean. Use a custom return-path subdomain if offered. Without aligned SPF/DKIM, Gmail and Outlook spam or reject codes.

## VPS notes

- Do not run your own mail server.
- Many VPS providers block port 25, some 465/587 on new accounts. Test from the server:

  ```bash
  docker compose -f docker/prod/compose.yaml exec django python manage.py sendtestemail you@your-domain
  ```

- Ports still blocked: use the provider's HTTP API ([django-anymail](#optional-provider-http-api-with-django-anymail)).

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

Mail with no secret that may wait (notifications, digests) can use the worker; codes and reset links never: [cookbook/email-through-celery.md](cookbook/email-through-celery.md).

## Bounces and complaints

Watch the provider's dashboard; bounces and complaints hurt deliverability of every code. Per address, at most 20 reset emails and 10 verification codes an hour (`ACCOUNT_RATE_LIMITS` in `config/settings/base.py`), on top of allauth's per-minute and per-IP limits.

## Checklist

- [ ] `DJANGO_MAILER_HOST`, `DJANGO_MAILER_PORT`, TLS or SSL (not both), `DJANGO_MAILER_USERNAME`, `DJANGO_MAILER_PASSWORD`
- [ ] `DJANGO_DEFAULT_FROM_EMAIL` on the verified domain
- [ ] `FRONTEND_URL` set to the real frontend (it signs every email)
- [ ] SPF, DKIM and DMARC published
- [ ] `sendtestemail` received in Gmail and Outlook, and not in spam
