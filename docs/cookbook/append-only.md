# Append-only tables

Use it for rows that are never corrected in place: ledgers and balance movements, events, consent records, audit trails. A correction is a new row, often in a separate table (a `LedgerReversal` that points to the movement it cancels), and a selector computes the effective state.

Four layers, because each one alone leaves a gap: the model and its queryset stop the ORM, the admin mixin stops staff, and a database trigger stops raw SQL and every other client of the database.

## Error

```python
# core/exceptions.py
class AppendOnlyError(ApplicationError):
    """An update or delete on an append-only table (409 append_only)."""

    def __init__(self, message: str = "This record is append-only.") -> None:
        super().__init__(message, code="append_only")
```

`core.api.exceptions.register_exception_handlers` maps every `ApplicationError`, so the API answers `409 {"code": "append_only", ...}` with no other change. Register `append_only` in the "Error codes" table of [api.md](../api.md) when you adopt the recipe.

## Model and queryset

```python
# core/append_only.py
from __future__ import annotations

import uuid
from typing import TYPE_CHECKING
from typing import override

from django.db import models
from django.db.models.functions import Now

from core.exceptions import AppendOnlyError

if TYPE_CHECKING:
    from collections.abc import Collection
    from collections.abc import Iterable
    from collections.abc import Mapping

    from django.db.models.base import ModelBase


class AppendOnlyQuerySet[M: models.Model](models.QuerySet[M]):
    """Refuses every ORM write except an insert."""

    @override
    def update(self, **kwargs: object) -> int:
        raise AppendOnlyError

    @override
    def delete(self) -> tuple[int, dict[str, int]]:
        raise AppendOnlyError

    @override
    def bulk_update(
        self, objs: Iterable[M], fields: Iterable[str], batch_size: int | None = None
    ) -> int:
        raise AppendOnlyError

    @override
    def update_or_create(
        self,
        defaults: Mapping[str, object] | None = None,
        create_defaults: Mapping[str, object] | None = None,
        **kwargs: object,
    ) -> tuple[M, bool]:
        raise AppendOnlyError

    @override
    def bulk_create(
        self,
        objs: Iterable[M],
        batch_size: int | None = None,
        ignore_conflicts: bool = False,
        update_conflicts: bool = False,
        update_fields: Collection[str] | None = None,
        unique_fields: Collection[str] | None = None,
    ) -> list[M]:
        # update_conflicts turns the insert into an upsert, which changes rows.
        if update_conflicts:
            raise AppendOnlyError
        return super().bulk_create(
            objs,
            batch_size=batch_size,
            ignore_conflicts=ignore_conflicts,
            update_fields=update_fields,
            unique_fields=unique_fields,
        )


AppendOnlyManager = models.Manager.from_queryset(AppendOnlyQuerySet)


class AppendOnlyModel(models.Model):
    """Rows are inserted once and never updated or deleted."""

    public_id = models.UUIDField(default=uuid.uuid7, unique=True, editable=False)
    created_at = models.DateTimeField(db_default=Now(), editable=False)

    objects = AppendOnlyManager()

    class Meta:
        abstract = True

    @override
    def save(
        self,
        *,
        force_insert: bool | tuple[ModelBase, ...] = False,
        force_update: bool = False,
        using: str | None = None,
        update_fields: Iterable[str] | None = None,
    ) -> None:
        if not self._state.adding:
            raise AppendOnlyError
        super().save(
            force_insert=force_insert,
            force_update=force_update,
            using=using,
            update_fields=update_fields,
        )

    @override
    def delete(
        self, using: object = None, keep_parents: bool = False
    ) -> tuple[int, dict[str, int]]:
        raise AppendOnlyError
```

There is no `updated_at`: nothing changes after the insert. `bulk_create()` and `create()` still insert, but `bulk_create(update_conflicts=True)` is an upsert and raises. The async variants (`aupdate()`, `adelete()`, `abulk_create()`) call the methods above.

## Admin

```python
# core/admin.py
from typing import TYPE_CHECKING
from typing import override

from django.contrib import admin
from django.db import models

if TYPE_CHECKING:
    from django.http import HttpRequest


class AppendOnlyAdmin[M: models.Model](admin.ModelAdmin[M]):
    """Staff can read append-only rows, never change or delete them."""

    @override
    def has_change_permission(self, request: HttpRequest, obj: M | None = None) -> bool:
        return False

    @override
    def has_delete_permission(self, request: HttpRequest, obj: M | None = None) -> bool:
        return False
```

An append-only model's admin derives from it (`class LedgerEntryAdmin(AppendOnlyAdmin[LedgerEntry])`). Without change permission the change page is read-only, and without delete permission the admin also drops the "Delete selected" action.

## Database trigger

```python
# core/migration_helpers.py
from django.db import migrations


def append_only_trigger(table: str) -> migrations.RunSQL:
    """
    Reject UPDATE, DELETE and TRUNCATE on `table`, from any client.

    `table` is the model's db_table, a constant from your code, never user input.
    """
    function = f"{table}_append_only"
    return migrations.RunSQL(
        sql=[
            f"""
            CREATE FUNCTION {function}() RETURNS trigger LANGUAGE plpgsql AS $$
            BEGIN
                RAISE EXCEPTION '% on % is not allowed: the table is append-only',
                    TG_OP, TG_TABLE_NAME
                    USING ERRCODE = 'restrict_violation';
            END;
            $$
            """,
            f"""
            CREATE TRIGGER {table}_no_update_delete
                BEFORE UPDATE OR DELETE ON {table}
                FOR EACH ROW EXECUTE FUNCTION {function}()
            """,
            f"""
            CREATE TRIGGER {table}_no_truncate
                BEFORE TRUNCATE ON {table}
                FOR EACH STATEMENT EXECUTE FUNCTION {function}()
            """,
        ],
        reverse_sql=[
            f"DROP TRIGGER IF EXISTS {table}_no_truncate ON {table}",
            f"DROP TRIGGER IF EXISTS {table}_no_update_delete ON {table}",
            f"DROP FUNCTION IF EXISTS {function}()",
        ],
    )
```

Each concrete model adds it to its initial migration, after `CreateModel`:

```python
operations = [
    migrations.CreateModel(name="LedgerEntry", fields=[...]),
    append_only_trigger("ledger_ledgerentry"),
]
```

The trigger raises SQLSTATE `restrict_violation`, which Django turns into an `IntegrityError`. Through the ORM, `AppendOnlyError` fires first, so the API never reaches it.

## Rules

- Foreign keys that point to an append-only model use `on_delete=models.PROTECT`: a cascade would try to delete rows the trigger protects.
- Corrections are new rows; a selector computes the current state (for example the sum of movements and reversals).

## Test checklist

- `instance.save()` on an existing row, `instance.delete()`, `queryset.update()`, `queryset.delete()`, `bulk_update()` and `update_or_create()` raise `AppendOnlyError`.
- A raw `UPDATE` through `connection.cursor()` fails because of the trigger (`IntegrityError`), and so do `DELETE` and `TRUNCATE`.
- The admin denies change and delete, and has no "Delete selected" action.
- An API write that hits the model returns 409 with `code == "append_only"`.
