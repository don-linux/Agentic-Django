# Work that must not be lost (outbox)

`enqueue_on_commit` gives up when the broker is down: it logs the error, and the task never runs. That is right for a report, which the client can ask for again. It is wrong for a charge, or for a webhook a partner depends on. For that work, write an outbox row in the same transaction as the change it belongs to. The row is the record of what is owed, and a periodic task delivers whatever is still pending.

```python
# apps/outbox/models.py
from __future__ import annotations

from typing import override

from django.db import models
from django.db.models.functions import Now

from core.models import BaseModel


class OutboxMessage(BaseModel):
    """Work that must happen after a commit, kept until it has happened."""

    class Status(models.TextChoices):
        PENDING = "pending"
        DONE = "done"

    kind = models.CharField(max_length=50)
    # blank: a message may need no data besides its kind.
    payload = models.JSONField(default=dict, blank=True)
    status = models.CharField(max_length=10, choices=Status, default=Status.PENDING)
    # When the task was last enqueued.
    enqueued_at = models.DateTimeField(db_default=Now())

    class Meta:
        indexes = [
            # The sweep reads only what is still pending.
            models.Index(
                fields=["enqueued_at"],
                name="outbox_pending_idx",
                condition=models.Q(status="pending"),
            ),
        ]

    @override
    def __str__(self) -> str:
        return f"{self.kind} ({self.status})"
```

```python
# apps/outbox/services.py
from __future__ import annotations

import datetime as dt

from django.db import transaction
from django.db.models.functions import Now

# The module, not the tasks: tasks.py imports this file too.
from apps.outbox import tasks
from apps.outbox.models import OutboxMessage
from core.tasks import enqueue_on_commit

# A message this old was not delivered by the task enqueued with it.
SWEEP_AFTER = dt.timedelta(minutes=2)
SWEEP_BATCH = 100


def outbox_add(*, kind: str, payload: dict[str, object]) -> OutboxMessage:
    """Record work that must not be lost. Call it inside the write's transaction."""
    message = OutboxMessage(kind=kind, payload=payload)
    message.full_clean()
    message.save()
    # The fast path. If the broker is down the row stays, and the sweep finds it.
    enqueue_on_commit(tasks.outbox_deliver, message_id=message.pk)
    return message


@transaction.atomic
def outbox_deliver(*, message_id: int) -> None:
    message = OutboxMessage.objects.select_for_update().get(pk=message_id)
    if message.status == OutboxMessage.Status.DONE:
        return
    # If this raises, the row stays pending and the sweep tries again.
    _send(message)
    message.status = OutboxMessage.Status.DONE
    message.full_clean()
    message.save(update_fields=["status"])


@transaction.atomic
def outbox_sweep() -> int:
    """Enqueue again what is still pending after SWEEP_AFTER."""
    pending = (
        # A message that a worker is delivering now is locked: leave it alone.
        OutboxMessage.objects.select_for_update(skip_locked=True)
        .filter(
            status=OutboxMessage.Status.PENDING,
            enqueued_at__lt=Now() - SWEEP_AFTER,
        )
        .order_by("enqueued_at")
    )
    message_ids = list(pending.values_list("pk", flat=True)[:SWEEP_BATCH])
    # To the back of the queue: rows that keep failing do not hold up the rest.
    OutboxMessage.objects.filter(pk__in=message_ids).update(enqueued_at=Now())
    for message_id in message_ids:
        enqueue_on_commit(tasks.outbox_deliver, message_id=message_id)
    return len(message_ids)


def _send(message: OutboxMessage) -> None:
    """Do the work: an HTTP POST, a payment capture. Raise when it fails."""
    raise NotImplementedError
```

```python
# apps/outbox/tasks.py
from __future__ import annotations

from celery import shared_task

# The module, not the functions: services.py imports this file too.
from apps.outbox import services


@shared_task(name="outbox.deliver")
def outbox_deliver(*, message_id: int) -> None:
    services.outbox_deliver(message_id=message_id)


@shared_task(name="outbox.sweep")
def outbox_sweep() -> None:
    services.outbox_sweep()
```

A service calls `outbox_add(kind="order.paid", payload={"order": str(order.public_id)})` in the transaction of its own write.

The sweep runs every minute, and needs the [beat profile](../tasks.md#periodic-tasks-beat):

```diff
# config/settings/base.py
-CELERY_BEAT_SCHEDULE: dict[str, dict[str, object]] = {}
+CELERY_BEAT_SCHEDULE: dict[str, dict[str, object]] = {
+    "outbox-sweep": {"task": "outbox.sweep", "schedule": 60.0},
+}
```

- **The row and the change commit together.** A rollback removes both and a commit keeps both, whatever the broker does.
- **The task enqueued with the row is the fast path.** The sweep is the guarantee: it enqueues again whatever is still pending after two minutes.
- **At least once, not exactly once.** If `_send` succeeds and the commit after it fails, the message is sent again. Send the row's `public_id` as an idempotency key, so the receiver can drop the repeat.
- **A send that fails raises.** The transaction rolls back, the row stays pending, and a sweep tries again two minutes later, for as long as it takes. Alert when a message has been pending for long: `created_at` says since when.
- **Delete what is done** from another periodic task, once it is older than support needs.

```python
# apps/outbox/tests/test_outbox.py
from __future__ import annotations

from typing import TYPE_CHECKING
from unittest import mock

import pytest

from apps.outbox import tasks
from apps.outbox.models import OutboxMessage
from apps.outbox.services import SWEEP_AFTER, outbox_add

if TYPE_CHECKING:
    from collections.abc import Iterator

    from pytest_django.fixtures import DjangoCaptureOnCommitCallbacks

pytestmark = pytest.mark.django_db


@pytest.fixture
def message() -> OutboxMessage:
    return outbox_add(kind="order.paid", payload={"order": "1"})


@pytest.fixture
def send() -> Iterator[mock.Mock]:
    with mock.patch("apps.outbox.services._send") as patched:
        yield patched


def _deliver(message: OutboxMessage) -> str:
    tasks.outbox_deliver.apply(kwargs={"message_id": message.pk})
    message.refresh_from_db()
    return message.status


def test_a_message_is_sent_once(message: OutboxMessage, send: mock.Mock) -> None:
    assert [_deliver(message), _deliver(message)] == ["done", "done"]
    send.assert_called_once_with(message)


def test_the_sweep_enqueues_what_was_not_delivered(
    message: OutboxMessage,
    send: mock.Mock,
    django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
) -> None:
    send.side_effect = ConnectionError
    with pytest.raises(ConnectionError):
        _deliver(message)
    late = message.enqueued_at - 2 * SWEEP_AFTER
    OutboxMessage.objects.update(enqueued_at=late)

    with mock.patch.object(tasks.outbox_deliver, "apply_async") as publish:
        # The second sweep finds it enqueued a moment ago.
        for _ in range(2):
            with django_capture_on_commit_callbacks(execute=True):
                tasks.outbox_sweep.apply()

    publish.assert_called_once_with(kwargs={"message_id": message.pk})
    send.side_effect = None
    assert _deliver(message) == "done"
```
