"""ApiContractMiddleware negotiates the media types each operation declares.

An operation produces the content of its 2xx responses in the OpenAPI
document: JSON for every operation the template ships, a file type for a
download that declares one (docs/files.md#endpoint). One that declares no content on
success, such as a 204, has nothing to negotiate.
"""

from __future__ import annotations

from typing import TYPE_CHECKING
from typing import Any

from core.api.negotiation import acceptable
from core.api.negotiation import produced_media_types

if TYPE_CHECKING:
    from django.test import RequestFactory

JSON = "application/json"
DOWNLOAD: dict[str, Any] = {
    "GET": {
        "responses": {
            "200": {"content": {"application/pdf": {}}},
            "404": {"content": {JSON: {}}},
        }
    }
}
DELETE: dict[str, Any] = {
    "DELETE": {
        "responses": {
            "204": {"description": "No Content"},
            "404": {"content": {JSON: {}}},
        }
    }
}


def test_an_operation_produces_what_its_success_declares() -> None:
    assert produced_media_types(DOWNLOAD, "GET") == ["application/pdf"]
    # HEAD runs the GET operation.
    assert produced_media_types(DOWNLOAD, "HEAD") == ["application/pdf"]
    assert produced_media_types(DELETE, "DELETE") == []


def test_a_media_type_is_compared_without_its_parameters() -> None:
    operations: dict[str, Any] = {
        "GET": {"responses": {"200": {"content": {f"{JSON}; v=1": {}}}}}
    }
    assert produced_media_types(operations, "GET") == [JSON]


def test_an_operation_without_content_has_nothing_to_negotiate(
    rf: RequestFactory,
) -> None:
    request = rf.delete("/", headers={"Accept": "text/html"})
    assert acceptable(request, produced_media_types(DELETE, "DELETE")) is True
