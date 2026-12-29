"""Every admin search of a local model can use an index (docs/ARCHITECTURE.md#indexes).

A prefix search ("^email") is an istartswith, UPPER(column) LIKE 'TERM%', and a
plain index on the column cannot serve it. With only bitmap scans left, PostgreSQL
uses an index whenever one fits the term, however small the table: its plan has an
"Index Cond" on it. Other scans may read a whole index and filter every row.
"""

from __future__ import annotations

import re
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

# Text and a valid UUID: Django runs no query for a term that a field cannot hold.
# Without dashes, as psycopg writes it; _plan drops those of PostgreSQL.
TERM = "00000000000070008000000000000000"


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
        for scan in ("seqscan", "indexscan", "indexonlyscan"):
            cursor.execute(f"SET LOCAL enable_{scan} = off")
        cursor.execute(f"EXPLAIN {sql}")
        return "\n".join(row[0].replace("-", "") for row in cursor.fetchall())


def test_every_searchable_admin_is_checked() -> None:
    assert _searchable_models()


@pytest.mark.parametrize("model", _searchable_models(), ids=lambda m: m._meta.label)
def test_an_admin_search_uses_an_index(
    model: type[models.Model], admin_client: Client
) -> None:
    opts = model._meta
    url = reverse(f"admin:{opts.app_label}_{opts.model_name}_changelist")

    with CaptureQueriesContext(connection) as queries:
        admin_client.get(url, {"q": TERM})

    searches = [
        query["sql"]
        for query in queries.captured_queries
        if f'FROM "{opts.db_table}"' in query["sql"] and TERM in query["sql"]
    ]
    assert searches
    for sql in searches:
        assert re.search(rf"Index Cond: .*{TERM}", _plan(sql)), sql
