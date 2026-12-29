# Audit log

Who changed what, from which value to which. Django's `admin.LogEntry` keeps no values. [django-auditlog](https://django-auditlog.readthedocs.io/) records every create, change and delete that goes through `save()` or `delete()`: the admin with its inlines, services and commands.

1. `uv add --no-sync django-auditlog` with `==`, then `uv sync --locked` in the container. deptry sees no import: add it to `DEP002` in `pyproject.toml`.
2. In `config/settings/base.py`, add `"auditlog"` to `THIRD_PARTY_APPS`, and `"auditlog.middleware.AuditlogMiddleware"` to `MIDDLEWARE` after `AuthenticationMiddleware`.
3. Choose the models there too, as below.
4. Run `migrate`. The admin gains a read-only "Log entries" page.

```python
AUDITLOG_INCLUDE_TRACKING_MODELS = [
    {"model": "orders.Order", "exclude_fields": ["updated_at"]},
    # Never email or name: an entry outlives the erasure of the account.
    {
        "model": "users.User",
        "include_fields": ["is_active", "is_staff", "is_superuser"],
        "m2m_fields": ["groups", "user_permissions"],
    },
]
# The request id, as in the logs, where the client's address is too.
AUDITLOG_CID_HEADER = "X-Request-ID"
AUDITLOG_DISABLE_REMOTE_ADDR = True
```

What to know:

- **Each save of an audited model reads the stored row first**: one more query in the budgets of `test_query_budget.py`.
- **A bulk write leaves no entry**: `QuerySet.update()`, `bulk_create()` and `bulk_update()` send no signal. Use `save()` on an audited model.
- **The actor is the user of the session cookie.** Ninja reads `X-Session-Token` later, so a service called with one names its user:

```python
from auditlog.context import set_actor

with set_actor(user):
    order.save(update_fields=["status"])
```

auditlog ships no types: for that import, add `"auditlog.*"` to the mypy override of `allauth.*`.

- **Entries hold the email** of the actor (`actor_email`) and of a changed user (`object_repr`). Clear both in `user_anonymize` ([user-deletion.md](../user-deletion.md#anonymize)):

```python
LogEntry.objects.filter(actor=user).update(actor_email=None)
LogEntry.objects.get_for_object(user).update(object_repr=anonymous)
```

- **Retention:** `python manage.py auditlogflush --before-date 2026-01-01 --yes`.
- Rows that nobody may change, not even with SQL: [append-only.md](append-only.md).

Test that a change in the admin records its actor and values, inlines included, and that no entry names the user after `anonymize_user`.
