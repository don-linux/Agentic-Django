# Email

Signup needs working email: verification is mandatory. Production sends through Django's SMTP backend (`MAILERS`, `DJANGO_MAILER_*`) and refuses example values.

## How it works

- allauth sends codes in the request, never through the broker. Verification codes last 10 minutes, reset codes 3; 3 attempts each.
- The request waits for the SMTP server, up to `DJANGO_MAILER_TIMEOUT` (10 s) per step: a dead provider slows every signup and reset, and enough of them take every Gunicorn thread.
- A verification code can be sent again twice (`POST .../auth/email/verify/resend`), once every 10 s; after that 409. A reset code cannot: request a new one.
- STARTTLS (`DJANGO_MAILER_USE_TLS`, port 587) is the default; `DJANGO_MAILER_USE_SSL` (port 465) replaces it. `check --deploy` accepts plain SMTP only for a relay on a private network.
- An SMTP failure is logged without the body or recipient, and the request succeeds: the client asks for another code.
- Django verifies the server's certificate. For a private CA, set `SSL_CERT_FILE`.
- Every account email carries `Auto-Submitted` and a `Message-ID` on the From domain.
- Error reports go to `DJANGO_ADMINS` (empty by default, off while `SENTRY_DSN` is set).
- Dev sends to Mailpit (<http://localhost:8025>); tests use locmem.

## Templates

Plain text in `templates/account/email/`, each extending `base_message.txt` (signature from `DJANGO_EMAIL_SIGNATURE_NAME`). Shipped: verification codes, password reset code, account already exists, unknown account, and notifications for password and address changes, with allauth's own sentence inside `base_notification.txt` (`ACCOUNT_EMAIL_NOTIFICATIONS = True`, [why](auth/threat-model.md#email-change)).

Before enabling another allauth flow (`login_code`, MFA), add its `_subject.txt` and `_message.txt` ([allauth: email templates](https://docs.allauth.org/en/latest/common/email.html)).

## Your own email

Two templates. `templates/orders/email/shipped_subject.txt` holds the subject inside `{% autoescape off %}`, or `&` arrives as `&amp;`. `shipped_message.txt` extends `account/email/base_message.txt` and fills its `content` block. allauth's adapter sends them with the same subject prefix, signature, headers and failure log:

```python
from allauth.account.adapter import get_adapter

transaction.on_commit(
    partial(
        get_adapter().send_mail,
        "orders/email/shipped",
        order.customer.email,
        {"order": order},
    )
)
```

Pass an address that somebody typed through `get_adapter().clean_email(...)` first: `EmailField` accepts some that Django's SMTP backend refuses.

It works in a request, a command or a task, so the templates have no `request` or `current_site`. For many emails, or to try again after a failure, render the message with `get_adapter().render_mail(...)` and send it from a task: [cookbook/email-through-celery.md](cookbook/email-through-celery.md).

## Provider checklist

- [ ] Pick a provider and set `DJANGO_MAILER_HOST`, `DJANGO_MAILER_PORT`, TLS or SSL, `DJANGO_MAILER_USERNAME`, `DJANGO_MAILER_PASSWORD`.
- [ ] `DJANGO_DEFAULT_FROM_EMAIL` on a domain verified with the provider.
- [ ] `FRONTEND_URL` is the real frontend.
- [ ] SPF, DKIM and DMARC (`p=none` first) published ([Google sender guidelines](https://support.google.com/a/answer/81126)).
- [ ] From the server: `docker compose -f docker/prod/compose.yaml exec django python manage.py sendtestemail you@your-domain`, received in Gmail and Outlook, not in spam.

| Provider | Host | Port |
| --- | --- | --- |
| Amazon SES | `email-smtp.<region>.amazonaws.com` | 587 |
| Postmark (its server token is both username and password) | `smtp.postmarkapp.com` | 587 |
| Resend | `smtp.resend.com` | 587 |
| Brevo | `smtp-relay.brevo.com` | 587 |
| Mailgun | `smtp.mailgun.org` | 587 |

Don't run your own mail server. Gmail is only for prototypes.

## If the VPS blocks SMTP ports

Use the provider's HTTPS API with [django-anymail](https://anymail.dev/):

1. Pin `django-anymail[<provider>]` with `==` (`uv add --no-sync`) and add `"anymail"` to `THIRD_PARTY_APPS`.
2. In `config/settings/production.py`, replace `MAILERS["default"]` with the provider's backend and its options; `MAILERS["admin-logging"]` copies them. The API key can stay in `DJANGO_MAILER_PASSWORD`: `"OPTIONS": {"server_token": _env.DJANGO_MAILER_PASSWORD.get_secret_value()}` for Postmark. Add the option to `MailerOptions` in `config/settings/shapes.py`.
3. In `AccountAdapter.send_mail`, catch `(OSError, AnymailError)`: some of its errors, such as every Amazon SES one, are not an `OSError`, and would turn a signup into a 500. It has no types: add `"anymail.*"` to a `[[tool.mypy.overrides]]` with `ignore_missing_imports = true`.
4. Remove the other `DJANGO_MAILER_*` fields of `ProductionEnv`, their lines in `docker/prod/.env.example` and `docker/prod/Dockerfile`, and the tests of the SMTP settings: the ones that `scripts/check.sh` now reports as failing.
