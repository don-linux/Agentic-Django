from __future__ import annotations

from core.api.api import api


def _schema() -> dict:
    return api.get_openapi_schema()


def test_every_user_field_is_required_in_responses() -> None:
    user = _schema()["components"]["schemas"]["UserOut"]
    assert set(user["required"]) == {"id", "name", "url"}


def test_request_components_keep_their_own_required_list() -> None:
    body = _schema()["components"]["schemas"]["UserUpdateIn"]
    assert "required" not in body or "name" not in body.get("required", [])


def test_a_page_requires_its_items_and_count() -> None:
    page = _schema()["components"]["schemas"]["PagedUserOut"]
    assert set(page["required"]) == {"items", "count"}


def test_a_declared_optional_field_stays_optional() -> None:
    error = _schema()["components"]["schemas"]["ErrorSchema"]
    assert "extra" in error["properties"]
    assert "extra" not in error["required"]
