"""No API route captures an integer primary key."""

from __future__ import annotations

import pytest

from core.tests.routes import all_routes
from core.tests.routes import api_integer_pk_route_problems
from core.tests.routes import root_urlpatterns

pytestmark = pytest.mark.django_db


def test_api_routes_do_not_capture_integer_pk() -> None:
    assert api_integer_pk_route_problems(all_routes(root_urlpatterns())) == []
