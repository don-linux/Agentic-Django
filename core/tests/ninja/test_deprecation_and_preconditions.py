"""A deprecated operation announces its end and then answers 410.

Through Ninja: the temporal response argument carries the headers, and
response_docs documents the 410.
"""

from __future__ import annotations

from datetime import UTC
from datetime import datetime
from datetime import timedelta
from http import HTTPStatus

import pytest
from django.http import HttpRequest  # runtime: Ninja signature
from django.http import HttpResponse  # runtime: response argument
from django.utils import timezone
from ninja import Router
from ninja.testing import TestClient

from core.api.deprecation import deprecate
from core.api.responses import CURSOR_LIST_ERRORS
from core.api.responses import GONE_ERRORS
from core.api.responses import LIST_ERRORS
from core.api.responses import LOOKUP_ERRORS
from core.api.responses import PUBLIC_ERRORS
from core.api.responses import response_docs
from core.tests.ninja.support import make_api

SINCE = datetime(2027, 1, 1, tzinfo=UTC)
LINK = "https://example.com/docs/api#legacy"
_GONE = {**PUBLIC_ERRORS, **GONE_ERRORS}


def _client(*, sunset: datetime | None = None) -> TestClient:
    api = make_api(throttle=[])
    router = Router()

    @router.get(
        "/legacy/",
        auth=None,
        response={200: dict[str, bool], **_GONE},
        openapi_extra=response_docs(_GONE),
        deprecated=True,
    )
    def legacy(request: HttpRequest, response: HttpResponse) -> dict[str, bool]:
        deprecate(response, since=SINCE, link=LINK, sunset=sunset)
        return {"ok": True}

    api.add_router("/", router)
    return TestClient(api)


def test_a_deprecated_operation_says_so_in_its_headers() -> None:
    sunset = timezone.now() + timedelta(days=30)
    response = _client(sunset=sunset).get("/legacy/")

    assert response.status_code == HTTPStatus.OK
    assert response["Deprecation"] == f"@{int(SINCE.timestamp())}"
    assert response["Sunset"].endswith(" GMT")
    assert response["Link"] == f'<{LINK}>; rel="deprecation"'


def test_without_a_sunset_there_is_no_sunset_header() -> None:
    response = _client().get("/legacy/")

    assert response.status_code == HTTPStatus.OK
    assert not response.has_header("Sunset")


def test_after_its_sunset_the_operation_is_gone() -> None:
    response = _client(sunset=timezone.now() - timedelta(seconds=1)).get("/legacy/")

    assert response.status_code == HTTPStatus.GONE
    assert response.json()["code"] == "gone"
    assert LINK in response.json()["detail"]


def test_the_schema_publishes_the_deprecation_and_the_410() -> None:
    api = make_api(throttle=[])
    router = Router()

    @router.get(
        "/thing/",
        auth=None,
        response={200: dict[str, bool], **_GONE},
        openapi_extra=response_docs(_GONE),
        deprecated=True,
    )
    def thing(request: HttpRequest) -> dict[str, bool]:
        return {"ok": True}

    api.add_router("/", router)
    operation = api.get_openapi_schema(path_prefix="")["paths"]["/thing/"]["get"]

    assert operation["deprecated"] is True
    assert "content" in operation["responses"][200]
    assert operation["responses"][410]["description"].startswith("Gone")


@pytest.mark.parametrize(
    ("errors", "expected"),
    [
        (LOOKUP_ERRORS, "Not found, or not visible to the caller."),
        (CURSOR_LIST_ERRORS, "a cursor the server did not issue"),
    ],
)
def test_a_cursor_list_404_mentions_the_cursor_and_a_lookup_404_does_not(
    errors: dict[int, object], expected: str
) -> None:
    assert expected in response_docs(errors)["responses"][404]["description"]


def test_a_page_number_list_documents_400_and_no_404() -> None:
    responses = response_docs(LIST_ERRORS)["responses"]

    assert HTTPStatus.NOT_FOUND not in responses
    assert responses[HTTPStatus.BAD_REQUEST]["description"].startswith("Validation")
