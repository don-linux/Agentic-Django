"""Every admin search of a local model can use an index (docs/ARCHITECTURE.md#indexes).

A prefix search ("^email") is an istartswith, UPPER(column) LIKE 'TERM%', and a
plain index on the column cannot serve it. With sequential scans priced out,
PostgreSQL picks an index whenever one fits, so a "Seq Scan" left in the plan of
a search query means no index fits it.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from django.apps import apps
from django.conf import settings
from django.contrib import admin
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

if TYPE_CHECKING:
    from django.db import models
    from django.test import Client

pytestmark = pytest.mark.django_db


def _searchable_models() -> list[type[models.Model]]:
    return [
        model
        for model in apps.get_models()
        if model._meta.app_config.name in settings.LOCAL_APPS
        and admin.site.is_registered(model)
        and admin.site.get_model_admin(model).search_fields
    ]


def _plan(sql: str) -> str:
    with connection.cursor() as cursor:
        cursor.execute("SET LOCAL enable_seqscan = off")
        cursor.execute(f"EXPLAIN {sql}")
        return "\n".join(row[0] for row in cursor.fetchall())


def test_every_searchable_admin_is_checked() -> None:
    assert _searchable_models()


@pytest.mark.parametrize("model", _searchable_models(), ids=lambda m: m._meta.label)
def test_an_admin_search_uses_an_index(
    model: type[models.Model], admin_client: Client
) -> None:
    opts = model._meta
    url = reverse(f"admin:{opts.app_label}_{opts.model_name}_changelist")

    with CaptureQueriesContext(connection) as queries:
        admin_client.get(url, {"q": "term"})

    searches = [
        query["sql"]
        for query in queries.captured_queries
        if f'FROM "{opts.db_table}"' in query["sql"] and "LIKE" in query["sql"]
    ]
    assert searches
    for sql in searches:
        assert f"Seq Scan on {opts.db_table}" not in _plan(sql), sql
