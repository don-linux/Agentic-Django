# Recipe: the base for domain models

Add this as `core/models.py` with the first domain model; later models inherit `BaseModel`. In the same pull request, add `"core.models"` to the domain layer of the import contract in `pyproject.toml`.

- `public_id`: UUIDv7 for the API; the pk stays internal.
- `created_at`, `updated_at`: database clock (`Now()`). `save(update_fields=[...])` and `QuerySet.update()` bump `updated_at`; `bulk_update()` does not.
- Add an index on `created_at` per model when a list uses it.

## Code

```python
from __future__ import annotations

import uuid
from typing import TYPE_CHECKING
from typing import override

from django.db import models
from django.db.models.functions import Now

if TYPE_CHECKING:
    from collections.abc import Iterable

    from django.db.models.base import ModelBase


class PublicIdModel(models.Model):
    """
    A public UUIDv7 identifier for the API; the integer pk stays internal.

    See docs/ARCHITECTURE.md#layers.
    """

    public_id = models.UUIDField(default=uuid.uuid7, unique=True, editable=False)

    class Meta:
        abstract = True


class BaseQuerySet[M: models.Model, Row = M](models.QuerySet[M, Row]):
    """
    A QuerySet whose bulk `update()` also bumps `updated_at`.

    `bulk_update()` does not: include "updated_at" in its fields.
    See docs/ARCHITECTURE.md#layers.
    """

    @override
    def update(self, **kwargs: object) -> int:
        fields = {field.name for field in self.model._meta.concrete_fields}
        if "updated_at" in fields and "updated_at" not in kwargs:
            kwargs["updated_at"] = Now()
        return super().update(**kwargs)


BaseManager = models.Manager.from_queryset(BaseQuerySet)


class BaseModel(PublicIdModel):
    """
    Shared fields for domain models: `public_id`, `created_at`, `updated_at`.

    Both timestamps come from the database clock (`Now()`). User builds on
    AbstractBaseUser and PermissionsMixin and declares its own `public_id`. Custom
    querysets derive from `BaseQuerySet`.
    See docs/ARCHITECTURE.md#layers.
    """

    created_at = models.DateTimeField(db_default=Now(), editable=False)
    updated_at = models.DateTimeField(db_default=Now(), editable=False)

    objects = BaseManager()

    class Meta(PublicIdModel.Meta):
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
        if update_fields is not None:
            update_fields_set = set(update_fields)
            if not update_fields_set:
                # Django skips the write, so nothing would refresh an assigned
                # Now(): leave updated_at untouched.
                super().save(
                    force_insert=force_insert,
                    force_update=force_update,
                    using=using,
                    update_fields=update_fields,
                )
                return
            update_fields = [*update_fields_set | {"updated_at"}]
        self.updated_at = Now()
        super().save(
            force_insert=force_insert,
            force_update=force_update,
            using=using,
            update_fields=update_fields,
        )
```

## Custom querysets

Subclass `BaseQuerySet` and set `objects` from it. mypy needs the `ClassVar` to accept the override, and `Row` keeps what `annotate()` and `values()` return.

```python
class ItemQuerySet[Row = "Item"](BaseQuerySet["Item", Row]):
    def titled(self) -> Self:
        return self.exclude(title="")


class Item(BaseModel):
    title = models.CharField(max_length=120)

    objects: ClassVar = ItemQuerySet.as_manager()
```

## Tests to write with it

- Create: `created_at` and `updated_at` come from the database (equal to `SELECT now()` in the same transaction).
- `save()` moves `updated_at` past `created_at`; `save(update_fields=["title"])` writes only `title` and `updated_at`; `save(update_fields=[])` writes nothing.
- `Model.objects.filter(...).update(title=...)` bumps `updated_at`; `update(updated_at=x)` keeps `x`.
- `full_clean()` accepts an unsaved instance (the `db_default` fields are not required).
