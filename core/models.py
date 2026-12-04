from __future__ import annotations

import uuid
from typing import TYPE_CHECKING
from typing import override

from django.db import models
from django.db.models.functions import Now

if TYPE_CHECKING:
    from collections.abc import Iterable
    from datetime import date
    from datetime import datetime

    from django.db.models.base import ModelBase
    from django.db.models.expressions import Combinable

    type _DateTimeIn = str | datetime | date | Combinable


class PublicIdModel(models.Model):
    """
    A public UUIDv7 identifier for the API; the integer pk stays internal.

    See docs/ARCHITECTURE.md#layers.
    """

    # Field annotations repeat django-stubs' set/get types so ty and pyright see
    # them (they do not run the mypy plugin, which also checks them against null=).
    # See docs/typing.md#model-field-annotations.
    public_id: models.UUIDField[str | uuid.UUID, uuid.UUID] = models.UUIDField(
        default=uuid.uuid7, unique=True, editable=False
    )

    class Meta:
        abstract = True


class BaseQuerySet[M: models.Model](models.QuerySet[M]):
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
    managers derive from `BaseManager`.
    See docs/ARCHITECTURE.md#layers.
    """

    created_at: models.DateTimeField[_DateTimeIn, datetime] = models.DateTimeField(
        db_default=Now(), editable=False
    )
    updated_at: models.DateTimeField[_DateTimeIn, datetime] = models.DateTimeField(
        db_default=Now(), editable=False
    )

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
