from __future__ import annotations

import pytest

from core.tests.ninja.pagination_views import create_users
from core.tests.ninja.pagination_views import list_page
from core.tests.ninja.pagination_views import page_number_api

pytestmark = pytest.mark.django_db

DEFAULT_PAGE_SIZE = 20
MAX_PAGE_SIZE = 100


def test_page_size_is_20_by_default_and_at_most_100() -> None:
    create_users(MAX_PAGE_SIZE + 1)

    default = list_page(page_number_api())
    capped = list_page(page_number_api(), "?page_size=500")

    assert len(default.json()["items"]) == DEFAULT_PAGE_SIZE
    assert len(capped.json()["items"]) == MAX_PAGE_SIZE
