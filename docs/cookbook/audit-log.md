# Audit log

Who changed what, from which value to which. Django's `admin.LogEntry` keeps no values. [django-auditlog](https://django-auditlog.readthedocs.io/) records every create, change and delete that goes through `save()` or `delete()`: the admin with its inlines, services and commands.

`uv add --no-sync django-auditlog` with `==`, then rebuild (`docker compose -f docker/dev/compose.yaml up -d --build`). It ships no types:

```diff
# pyproject.toml
-module = [ "allauth.*" ]
+module = [ "allauth.*", "auditlog.*" ]
```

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

    from django.http import HttpRequest, HttpResponseBase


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

Choose the models:

```diff
# config/settings/base.py
     "axes",
+    "auditlog",
@@
     "django.contrib.auth.middleware.AuthenticationMiddleware",
+    "core.audit.audit_middleware",
@@
 CELERY_BEAT_SCHEDULE: dict[str, dict[str, object]] = {}
+
+AUDITLOG_CID_GETTER = "core.audit.request_id"
+AUDITLOG_INCLUDE_TRACKING_MODELS = [
+    # Never an encrypted field, nor its hash: an entry holds the values in clear.
+    {"model": "orders.Order", "exclude_fields": ["updated_at"]},
+    # Never email or name: an entry outlives the erasure of the account.
+    {
+        "model": "users.User",
+        "include_fields": ["is_active", "is_staff", "is_superuser"],
+        "m2m_fields": ["groups", "user_permissions"],
+    },
+]
```

An entry about a user is titled with `str(user)`, the email:

```diff
# apps/users/signals.py
+from auditlog.models import LogEntry
 from axes.signals import user_locked_out
+from django.contrib.auth import get_user_model
@@
 from django.dispatch import receiver
+from django.db.models.signals import pre_save
@@
+@receiver(pre_save, sender=LogEntry)
+def _audit_without_email(*, instance: LogEntry, **_: object) -> None:
+    if instance.content_type.model_class() is get_user_model():
+        instance.object_repr = f"user {instance.object_id}"
+
+
 @receiver(list(_USER_EVENTS))
```

Run `migrate`. The admin gains a read-only "Log entries" page, whose search asks for a first name that this user model lacks:

```diff
# apps/users/admin.py
+from auditlog.admin import LogEntryAdmin
 from django.contrib import admin, messages
@@
+LogEntryAdmin.search_fields = ["object_repr", "^actor__email"]
+
+
 def _is_superuser(user: AbstractBaseUser | AnonymousUser) -> bool:
```

What to know:

- **Each save of an audited model reads the stored row first**, and a second query writes the entry.
- **A bulk write leaves no entry**: `QuerySet.update()`, `bulk_create()` and `bulk_update()` send no signal. Use `save()` on an audited model.
- **Change groups from the user**, as the admin does: `group.user_set.add(user)` files the entry under the group, with the user's email, and `user.groups.clear()` lists every group as removed.
- **In a command or a task**, name the user with `with set_extra_data({"actor": user, "actor_email": None}):`. Never inside a request: the middleware's own would not be undone.
- **Retention:** `python manage.py auditlogflush --before-date 2026-01-01 --yes`.

```python
# core/tests/test_audit.py
from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from auditlog.models import LogEntry
from django.contrib.auth.models import Group
from django.core.management import call_command

from apps.orders.tests.factories import OrderFactory

if TYPE_CHECKING:
    from django.test import Client

    from apps.users.models import User

pytestmark = pytest.mark.django_db


def test_a_change_through_the_api_names_its_user(
    user: User, user_client: Client
) -> None:
    order = OrderFactory.create(customer=user)

    response = user_client.patch(
        f"/api/v1/orders/{order.public_id}/",
        {"note": "Gift"},
        content_type="application/json",
    )

    entry = LogEntry.objects.get_for_object(order).latest()
    assert (entry.actor, entry.actor_email) == (user, None)
    assert entry.changes == {"note": ["", "Gift"]}
    assert entry.cid == response["X-Request-ID"]


def test_a_change_in_the_admin_names_its_staff(
    user: User, admin_user: User, admin_client: Client
) -> None:
    admin_client.post(
        "/admin/users/user/",
        {"action": "deactivate_users", "_selected_action": [user.pk]},
    )

    entry = LogEntry.objects.get_for_object(user).latest()
    assert entry.actor == admin_user
    assert entry.changes == {"is_active": ["True", "False"]}


@pytest.mark.parametrize("command", ["anonymize_user", "hard_delete_user"])
def test_no_entry_keeps_the_email_of_an_erased_account(
    user: User, command: str
) -> None:
    email = user.email
    user.groups.add(Group.objects.create(name="Support"))

    call_command(command, str(user.public_id), "--noinput", "--confirm", email)

    entries = list(LogEntry.objects.values())
    assert entries
    assert email not in str(entries)
```

The new queries, in the budgets of the template:

```diff
# apps/users/tests/http/test_query_budget.py
-    with django_assert_num_queries(11):
+    with django_assert_num_queries(12):
@@
-    with django_assert_num_queries(10):
+    with django_assert_num_queries(11):
@@
-    with django_assert_max_num_queries(26):
+    with django_assert_max_num_queries(27):
```
