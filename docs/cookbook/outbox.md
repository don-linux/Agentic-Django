# Work that must not be lost (outbox)

`enqueue_on_commit` gives up when the broker is down: it logs the error, and the task never runs. That is right for a report, which the client can ask for again. It is wrong for a charge, or for a webhook a partner depends on. For that work, write an outbox row in the same transaction as the change it belongs to. The row is the record of what is owed, and a periodic task delivers whatever is still pending.

```python
# apps/orders/models.py
from __future__ import annotations

from typing import TYPE_CHECKING
from typing import override

from django.db import models

from core.models import BaseModel  # docs/cookbook/base-model.md

if TYPE_CHECKING:
    from django.db.models.expressions import Combinable

    type Payload = dict[str, object]


class OutboxMessage(BaseModel):
    """Work that must happen after a commit, kept until it has happened."""

    class Status(models.TextChoices):
        PENDING = "pending"
        DONE = "done"

    kind: models.CharField[str | int | Combinable, str] = models.CharField(
        max_length=50
    )
    # blank: a message may need no data besides its kind.
    payload: models.JSONField[Payload | Combinable, Payload] = models.JSONField(
        default=dict, blank=True
    )
    status: models.CharField[str | int | Combinable, str] = models.CharField(
        max_length=10, choices=Status, default=Status.PENDING
    )

    class Meta(BaseModel.Meta):
        indexes = [
            # The sweep reads only what is still pending.
            models.Index(
                fields=["created_at"],
                name="orders_outbox_pending_idx",
                condition=models.Q(status="pending"),
            ),
        ]

    @override
    def __str__(self) -> str:
        return f"{self.kind} ({self.status})"
```

```python
# apps/orders/services.py
from __future__ import annotations

import datetime as dt

from django.db import transaction
from django.db.models.functions import Now

# The module, not the tasks: tasks.py imports this file too.
from apps.orders import tasks
from apps.orders.models import OutboxMessage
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


def outbox_sweep() -> int:
    """Enqueue again what is still pending after SWEEP_AFTER."""
    pending = OutboxMessage.objects.filter(
        status=OutboxMessage.Status.PENDING,
        created_at__lt=Now() - SWEEP_AFTER,
    ).order_by("created_at")
    message_ids = list(pending.values_list("pk", flat=True)[:SWEEP_BATCH])
    for message_id in message_ids:
        enqueue_on_commit(tasks.outbox_deliver, message_id=message_id)
    return len(message_ids)


def _send(message: OutboxMessage) -> None:
    """Do the work: an HTTP POST, a payment capture. Raise when it fails."""
    raise NotImplementedError
```

```python
# apps/orders/tasks.py
from __future__ import annotations

from celery import shared_task

# The module, not the functions: services.py imports this file too.
from apps.orders import services


@shared_task(name="orders.outbox_deliver")
def outbox_deliver(*, message_id: int) -> None:
    services.outbox_deliver(message_id=message_id)


@shared_task(name="orders.outbox_sweep")
def outbox_sweep() -> None:
    services.outbox_sweep()
```

A service records the message together with its own write:

```python
@transaction.atomic
def order_pay(*, order: Order) -> Order:
    order.status = Order.Status.PAID
    order.full_clean()
    order.save(update_fields=["status"])
    outbox_add(kind="order.paid", payload={"order": str(order.public_id)})
    return order
```

The sweep runs every minute (`config/settings/base.py`), and needs the [beat profile](../tasks.md#periodic-tasks-beat):

```python
CELERY_BEAT_SCHEDULE = {
    "orders-outbox-sweep": {"task": "orders.outbox_sweep", "schedule": 60.0},
}
```

- **The row and the change commit together.** A rollback removes both and a commit keeps both, whatever the broker does.
- **The task enqueued with the row is the fast path.** The sweep is the guarantee: it enqueues again whatever is still pending after two minutes.
- **At least once, not exactly once.** If `_send` succeeds and the commit after it fails, the message is sent again. Send the row's `public_id` as an idempotency key, so the receiver can drop the repeat.
- **A send that fails raises.** The transaction rolls back, the row stays pending, and the next sweep tries again. In a real project, count the attempts and alert when a message stays pending for long.
- **Delete what is done** from another periodic task, once it is older than support needs.
