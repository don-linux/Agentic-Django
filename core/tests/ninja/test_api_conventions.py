"""Ninja routes look up by public_id, and are named after their functions.

Without url_name, Ninja names an operation's URL after its view function
(NinjaAPI.get_operation_url_name), so an operation id equal to its URL name
is the function's name: reverse("api:users_get") reads like the view. The
actions are list, get, create, update and delete (docs/api.md#paths).
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest
from django.conf import settings
from django.urls import Resolver404
from django.urls import resolve

from apps.users.tests.factories import UserFactory
from core.api.api import api
from core.tests.routes import api_routes
from core.tests.routes import root_urlpatterns

# Ninja's own routes: the API root, the schema and the docs.
NINJA_ROUTES = {"api-root", "openapi-json", "openapi-view"}
# Other common names of the same actions, which the template does not use.
OTHER_ACTION_NAMES = ("_retrieve", "_partial_update", "_destroy")


@pytest.mark.django_db
def test_registered_routes_lookup_by_public_id() -> None:
    user = UserFactory()
    match = resolve(f"/api/v1/users/{user.public_id}/")
    assert match.view_name == "api:users_get"
    with pytest.raises(Resolver404):
        resolve(f"/api/v1/users/{user.pk}/")


def _operation_ids() -> set[str]:
    paths = api.get_openapi_schema()["paths"]
    return {op["operationId"] for item in paths.values() for op in item.values()}


def _url_name_lines(source: str) -> list[int]:
    """Lines of every url_name keyword argument in source."""
    return [
        node.value.lineno
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.keyword) and node.arg == "url_name"
    ]


def test_every_operation_id_is_the_name_of_its_url() -> None:
    names = {name for _, name in api_routes(root_urlpatterns())} - NINJA_ROUTES

    assert names == _operation_ids()


def test_no_operation_sets_url_name() -> None:
    base = Path(settings.BASE_DIR)
    sources = [*base.glob("apps/*/api/**/*.py"), base / "config" / "api.py"]

    found = [
        f"{path.relative_to(base)}:{line}"
        for path in sorted(sources)
        for line in _url_name_lines(path.read_text())
    ]

    assert sources
    assert found == []


def test_the_url_name_scan_finds_the_keyword() -> None:
    source = '@router.get("/", url_name="thing-list")\ndef things_list(r): ...\n'

    assert _url_name_lines(source) == [1]
    assert _url_name_lines('@router.get("/")\ndef things_list(r): ...\n') == []


def test_operation_ids_use_the_template_actions() -> None:
    ids = _operation_ids()

    assert ids
    assert [i for i in sorted(ids) if i.endswith(OTHER_ACTION_NAMES)] == []
