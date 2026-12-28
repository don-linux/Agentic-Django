"""The base of every domain model. See docs/ARCHITECTURE.md#models."""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING
from typing import override

from django.db import models

if TYPE_CHECKING:
    from collections.abc import Iterable

    from django.db.models.base import ModelBase


class BaseModel(models.Model):
    """A public UUIDv7 id for the API, and when the row was created and last saved."""

    public_id = models.UUIDField(default=uuid.uuid7, unique=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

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
        # Django leaves an auto_now field out of update_fields: updated_at would go
        # stale without an error.
        if update_fields is not None and (fields := set(update_fields)):
            update_fields = {*fields, "updated_at"}
        super().save(
            force_insert=force_insert,
            force_update=force_update,
            using=using,
            update_fields=update_fields,
        )
