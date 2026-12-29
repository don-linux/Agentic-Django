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

```python
# apps/users/tests/test_tasks.py
from __future__ import annotations

from unittest import mock

import pytest
from celery.exceptions import Retry
from django.core import mail

from apps.users.tasks import send_rendered_email

EMAIL = {
    "to": ["ana@example.com"],
    "subject": "Your receipt",
    "body": "Thank you.",
    "from_email": "Project <noreply@example.com>",
}


def test_the_task_sends_the_text_it_was_given() -> None:
    send_rendered_email.apply(kwargs=EMAIL)

    assert [(m.to, m.subject, m.body) for m in mail.outbox] == [
        (["ana@example.com"], "Your receipt", "Thank you.")
    ]


def test_a_failed_send_is_retried_without_the_address_in_the_error() -> None:
    refused = OSError("550 ana@example.com: no such user")

    with (
        mock.patch("django.core.mail.EmailMessage.send", side_effect=refused),
        pytest.raises(Retry) as retry,
    ):
        send_rendered_email.apply(kwargs=EMAIL)

    assert "ana@example.com" not in str(retry.value)
```
