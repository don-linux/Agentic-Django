"""Every list operation orders by an indexed column (docs/ARCHITECTURE.md#indexes).

LIST_SELECTORS maps each list operation of the API to its selector; a list
operation missing from it fails, so a new app cannot skip the check. Selectors
return lazy querysets: an unsaved user builds one without a database.
"""

from __future__ import annotations

from typing import TYPE_CHECKING
from typing import Any

from django.db import models

from apps.users.models import User
from apps.users.selectors import user_list
from core.api.api import api

if TYPE_CHECKING:
    from collections.abc import Callable

RULE = "docs/ARCHITECTURE.md#indexes: a list orders by an indexed column"
# The selector behind each list operation of the API, by operationId, once per
# ordering a client may choose.
LIST_SELECTORS: dict[str, Callable[[User], models.QuerySet[Any]]] = {
    "users_list": lambda user: user_list(user=user),
}


def _is_indexed(model: type[models.Model], name: str) -> bool:
    if name == "pk":
        return True
    field = model._meta.get_field(name)
    if (
        getattr(field, "primary_key", False)
        or getattr(field, "unique", False)
        or getattr(field, "db_index", False)
        or isinstance(field, models.ForeignKey)
    ):
        return True
    leading = {
        index.fields[0].lstrip("-") for index in model._meta.indexes if index.fields
    }
    leading |= {
        constraint.fields[0]
        for constraint in model._meta.constraints
        # Expression-only constraints (UniqueConstraint(Lower("email"))) have no fields.
        if isinstance(constraint, models.UniqueConstraint) and constraint.fields
    }
    return name in leading


def problems() -> list[str]:
    paths = api.get_openapi_schema()["paths"]
    lists = {
        operation["operationId"]
        for item in paths.values()
        for operation in item.values()
        if operation["operationId"].endswith("_list")
    }
    found = [
        f"{name} has no entry in LIST_SELECTORS"
        for name in sorted(lists - set(LIST_SELECTORS))
    ]
    user = User(email="checks@example.com")
    for label, selector in LIST_SELECTORS.items():
        queryset = selector(user)
        model = queryset.model
        ordering = queryset.query.order_by or model._meta.ordering or ()
        found += [
            f"{label} orders by unindexed {field}"
            for field in (str(field).lstrip("-") for field in ordering[:1])
            if field != "__all__" and not _is_indexed(model, field)
        ]
    return found
