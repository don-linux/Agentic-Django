# Audit log

Who changed what, from which value to which. Django's `admin.LogEntry` keeps no values. [django-auditlog](https://django-auditlog.readthedocs.io/) records every create, change and delete that goes through `save()` or `delete()`: the admin with its inlines, services and commands.

`uv add --no-sync django-auditlog` with `==`, then rebuild (`docker compose -f docker/dev/compose.yaml up -d --build`). It ships no types: add `"auditlog.*"` to the mypy override of `allauth.*`.

Write `core/audit.py`. auditlog's own middleware misses the user of an `X-Session-Token`, which Ninja reads later, and copies the client's `X-Request-ID` unchecked:

```python
# core/audit.py
from __future__ import annotations

from typing import TYPE_CHECKING

from auditlog.context import set_extra_data
from django.utils.functional import SimpleLazyObject

from core.middleware import request_id_var

if TYPE_CHECKING:
    from collections.abc import Callable

    from django.http import HttpRequest
    from django.http import HttpResponseBase


def audit_middleware(
    get_response: Callable[[HttpRequest], HttpResponseBase],
) -> Callable[[HttpRequest], HttpResponseBase]:
    """Name the request's user in the entries that it writes."""

    def middleware(request: HttpRequest) -> HttpResponseBase:
        # Lazy: read when an entry is saved. The entry points at the user by id, and
        # keeps no copy of the email.
        actor = SimpleLazyObject(lambda: request.user)
        with set_extra_data({"actor": actor, "actor_email": None}):
            return get_response(request)

    return middleware


def request_id() -> str:
    """The id that the logs and the X-Request-ID of the response carry."""
    return request_id_var.get()
```

In `config/settings/base.py`, add `"auditlog"` to `THIRD_PARTY_APPS`, `"core.audit.audit_middleware"` to `MIDDLEWARE` after `AuthenticationMiddleware`, and choose the models:

```python
AUDITLOG_CID_GETTER = "core.audit.request_id"
AUDITLOG_INCLUDE_TRACKING_MODELS = [
    # Never an encrypted field, nor its hash: an entry holds the values in clear.
    {"model": "orders.Order", "exclude_fields": ["updated_at"]},
    # Never email or name: an entry outlives the erasure of the account.
    {
        "model": "users.User",
        "include_fields": ["is_active", "is_staff", "is_superuser"],
        "m2m_fields": ["groups", "user_permissions"],
    },
]
```

An entry about a user is titled with `str(user)`, the email. In `apps/users/signals.py`:

```python
@receiver(pre_save, sender=LogEntry)
def _audit_without_email(*, instance: LogEntry, **_: object) -> None:
    if instance.content_type.model_class() is get_user_model():
        instance.object_repr = f"user {instance.object_id}"
```

Run `migrate`. The admin gains a read-only "Log entries" page, whose search asks for a first name that this user model lacks. In `apps/users/admin.py`:

```python
from auditlog.admin import LogEntryAdmin

LogEntryAdmin.search_fields = ["object_repr", "^actor__email"]
```

What to know:

- **Each save of an audited model reads the stored row first**, and a second query writes the entry: raise the budgets of `test_query_budget.py`.
- **A bulk write leaves no entry**: `QuerySet.update()`, `bulk_create()` and `bulk_update()` send no signal. Use `save()` on an audited model.
- **Change groups from the user**, as the admin does: `group.user_set.add(user)` files the entry under the group, with the user's email, and `user.groups.clear()` lists every group as removed.
- **In a command or a task**, name the user with `with set_extra_data({"actor": user, "actor_email": None}):`. Never inside a request: the middleware's own would not be undone.
- **Retention:** `python manage.py auditlogflush --before-date 2026-01-01 --yes`.

Test that a change in the admin and one through the API record their actor and values, inlines included, and that no entry holds the user's email after `anonymize_user` or `hard_delete_user`.
