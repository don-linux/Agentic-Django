# Sending email through Celery

The template has a Celery worker ([tasks.md](../tasks.md)), and it does not use it for email. A verification or reset code is a secret that works once, and a task's arguments are stored in Valkey, in its append-only file on disk, until a worker takes them. Sent inside the request, the code only exists in memory and in the SMTP conversation.

Send through Celery when the email carries no secret and may wait: notifications, digests, receipts, anything in bulk. The request renders the message, and the task only sends the text:

```python
# apps/users/tasks.py
from __future__ import annotations

from celery import shared_task
from django.core.mail import EmailMessage


@shared_task(
    name="users.send_rendered_email",
    autoretry_for=(OSError,),
    retry_backoff=True,
    retry_backoff_max=600,
    retry_jitter=True,
    max_retries=5,
)
def send_rendered_email(
    *,
    to: list[str],
    subject: str,
    body: str,
    from_email: str,
    headers: dict[str, str] | None = None,
) -> None:
    EmailMessage(
        subject=subject, body=body, from_email=from_email, to=to, headers=headers
    ).send()
```

A service enqueues it with `core.tasks.enqueue_on_commit(send_rendered_email, to=[...], subject=..., body=..., from_email=...)`: the email leaves after the commit, and never on a rollback.

To move allauth's emails as well, knowing that each code then waits in Valkey for a moment, replace the `try` block of `AccountAdapter.send_mail` (`apps/users/adapters.py`):

```python
        # Rendered here, in the request: the worker gets the finished text.
        message = self.render_mail(template_prefix, email, context)
        enqueue_on_commit(
            send_rendered_email,
            to=message.to,
            subject=message.subject,
            body=message.body,
            from_email=message.from_email,
            # Auto-Submitted and the Message-ID on the sender's domain
            # (AccountAdapter.render_mail): the same id on every retry.
            headers=message.extra_headers,
        )
```

- The request no longer waits for SMTP, and a failed send is retried with backoff instead of being dropped.
- The email is sent when the request commits. Tests that read `mail.outbox` have to wrap the request in `django_capture_on_commit_callbacks(execute=True)`.
- If the broker is down the email is not sent: the error is logged, and the client asks for a new code.
- Treat Valkey as you treat the database: it now holds login codes, for as long as a message waits ([security.md](../security.md#valkey-access)).
