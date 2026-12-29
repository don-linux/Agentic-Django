# Append-only tables

For rows that are never corrected in place: ledgers and stock movements, events, consent records. A correction is a new row, and a selector computes the current state.

A database trigger refuses the change, whoever sends it: the ORM, a bulk query, raw SQL or another client. [django-pgtrigger](https://github.com/ambitioneng/django-pgtrigger) declares it on the model and writes its migration.

1. `uv add --no-sync django-pgtrigger` with `==`, then rebuild (`docker compose -f docker/dev/compose.yaml up -d --build`).
2. Declare the trigger, and run `makemigrations`:

```diff
# config/settings/base.py
     "axes",
+    "pgtrigger",
 ]
```

```python
# apps/ledger/models.py
from __future__ import annotations

from typing import override

import pgtrigger
from django.db import models

from core.models import BaseModel


class LedgerEntry(BaseModel):
    amount = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        triggers = [
            pgtrigger.Protect(
                name="append_only", operation=pgtrigger.Update | pgtrigger.Delete
            )
        ]

    @override
    def __str__(self) -> str:
        return str(self.amount)
```

An update or a delete raises `django.db.ProgrammingError`: a bug in the caller, so the API answers 500 and Sentry reports it.

```python
# apps/ledger/admin.py
from __future__ import annotations

from typing import TYPE_CHECKING, override

from django.contrib import admin

from .models import LedgerEntry

if TYPE_CHECKING:
    from django.http import HttpRequest


@admin.register(LedgerEntry)
class LedgerEntryAdmin(admin.ModelAdmin[LedgerEntry]):
    """Staff read entries. Only the service adds one, with whatever goes beside it."""

    @override
    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    @override
    def has_change_permission(
        self, request: HttpRequest, obj: LedgerEntry | None = None
    ) -> bool:
        return False

    @override
    def has_delete_permission(
        self, request: HttpRequest, obj: LedgerEntry | None = None
    ) -> bool:
        return False
```

- Foreign keys to and from the table use `PROTECT`: a cascade would delete rows the trigger protects.
- `TRUNCATE` still works. Tests with `transaction=True` empty the tables with it.
- An erasure request cannot change these rows: keep personal data out of them and point to the user.

```python
# apps/ledger/tests/test_ledger.py
from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from django.db import ProgrammingError, transaction

from apps.ledger.models import LedgerEntry

if TYPE_CHECKING:
    from collections.abc import Callable

    from django.test import Client

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize(
    "change",
    [
        LedgerEntry.save,
        LedgerEntry.delete,
        lambda entry: LedgerEntry.objects.filter(pk=entry.pk).update(amount=2),
    ],
    ids=["save", "delete", "update"],
)
def test_the_database_refuses_a_change(change: Callable[[LedgerEntry], object]) -> None:
    entry = LedgerEntry.objects.create(amount=1)

    with pytest.raises(ProgrammingError, match="append_only"), transaction.atomic():
        change(entry)


def test_staff_only_read_entries(admin_client: Client) -> None:
    entry = LedgerEntry.objects.create(amount=1)

    page = admin_client.get(f"/admin/ledger/ledgerentry/{entry.pk}/change/")

    assert page.status_code == 200
    assert 'type="submit" name=' not in page.text
```
