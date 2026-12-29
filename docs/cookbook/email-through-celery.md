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
    message = EmailMessage(
        subject=subject, body=body, from_email=from_email, to=to, headers=headers
    )
    try:
        message.send()
    except OSError as error:
        # Celery logs the message of the error, and smtplib puts the address in it.
        raise ConnectionError(type(error).__name__) from None
```

A service enqueues it with `core.tasks.enqueue_on_commit(send_rendered_email, to=[...], subject=..., body=..., from_email=...)`: the email leaves after the commit, and never on a rollback.
