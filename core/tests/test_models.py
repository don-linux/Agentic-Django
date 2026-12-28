"""BaseModel, which no model of the template inherits."""

from __future__ import annotations

from typing import TYPE_CHECKING

from django.db import models
from django.test.utils import isolate_apps

from core.models import BaseModel

if TYPE_CHECKING:
    import pytest


@isolate_apps("core")
def test_updated_at_goes_with_every_partial_save(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class Note(BaseModel):
        class Meta:
            app_label = "core"

    saved: list[object] = []

    def save(_note: Note, **options: object) -> None:
        saved.append(options["update_fields"])

    monkeypatch.setattr(models.Model, "save", save)

    Note().save(update_fields=["public_id"])
    Note().save(update_fields=[])
    Note().save()

    # An empty list still saves nothing, as in Django.
    assert saved == [{"public_id", "updated_at"}, [], None]
