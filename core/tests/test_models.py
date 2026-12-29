"""BaseModel, which no model of the template inherits."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from django.db import models
from django.test.utils import isolate_apps

from core.models import BaseModel

if TYPE_CHECKING:
    from collections.abc import Generator


@pytest.fixture
def note() -> Generator[type[BaseModel]]:
    with isolate_apps("core"):

        class Note(BaseModel):
            class Meta:
                app_label = "core"

        yield Note


def test_a_model_gets_a_public_id_of_its_own_and_its_times(
    note: type[BaseModel],
) -> None:
    first, second = note(), note()

    # Version 7 grows with time, so new rows go to the end of the index.
    assert first.public_id.version == second.public_id.version == 7
    assert first.public_id != second.public_id
    options = {field.name: field for field in note._meta.concrete_fields}
    assert options["public_id"].unique
    assert not any(options[name].editable for name in options if name != "id")
    first._meta.get_field("created_at").pre_save(first, add=True)
    first._meta.get_field("updated_at").pre_save(first, add=False)
    assert first.created_at <= first.updated_at


def test_updated_at_goes_with_every_partial_save(
    note: type[BaseModel], monkeypatch: pytest.MonkeyPatch
) -> None:
    saved: list[dict[str, object]] = []
    monkeypatch.setattr(
        models.Model, "save", lambda _note, **options: saved.append(options)
    )

    note().save(update_fields=["public_id"], force_update=True, using="other")
    note().save(update_fields=[], force_insert=True)
    note().save()

    fields = [options["update_fields"] for options in saved]
    # An empty list still saves nothing, as in Django.
    assert fields == [{"public_id", "updated_at"}, [], None]
    assert (saved[0]["force_update"], saved[0]["using"]) == (True, "other")
    assert saved[1]["force_insert"]
