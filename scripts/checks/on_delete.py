"""Foreign keys default to PROTECT; CASCADE only for owned children listed here."""

from __future__ import annotations

from django.apps import apps
from django.conf import settings
from django.db import models

RULE = "docs/ARCHITECTURE.md#layers: PROTECT, or CASCADE listed in CASCADE_ALLOWED"
# "<app_label>.<Model>.<field>": why the child row belongs to its parent.
CASCADE_ALLOWED: dict[str, str] = {}


def problems() -> list[str]:
    local_apps = set(settings.LOCAL_APPS)
    existing = set()
    found = []
    for model in apps.get_models():
        if model._meta.app_config.name not in local_apps:
            continue
        for field in model._meta.get_fields():
            if not isinstance(field, models.ForeignKey):  # OneToOneField included
                continue
            path = f"{model._meta.app_label}.{model.__name__}.{field.name}"
            existing.add(path)
            if field.remote_field.on_delete is models.CASCADE and path not in (
                CASCADE_ALLOWED
            ):
                found.append(f"{path} cascades")
    found += [
        f"{path} is allowed but no longer exists"
        for path in sorted(set(CASCADE_ALLOWED) - existing)
    ]
    return found
