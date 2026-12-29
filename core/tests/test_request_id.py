from __future__ import annotations

import re
from typing import TYPE_CHECKING

import pytest
from django.http import HttpResponse
from django.http import StreamingHttpResponse
from django.test import Client
from django.test import RequestFactory
from django.urls import path

from core.middleware import NO_REQUEST_ID
from core.middleware import RequestIdMiddleware
from core.middleware import request_id_var

if TYPE_CHECKING:
    from collections.abc import Iterator

    from django.http import HttpRequest
    from django.http import HttpResponseBase

GENERATED = re.compile(r"[0-9a-f]{32}")


def _run(
    headers: dict[str, str] | None = None,
) -> tuple[HttpResponseBase, str]:
    seen: dict[str, str] = {}

    def view(_request: HttpRequest) -> HttpResponse:
        seen["during"] = request_id_var.get()
        return HttpResponse("ok")

    response = RequestIdMiddleware(view)(RequestFactory().get("/", headers=headers))
    return response, seen["during"]


def test_generates_an_id_when_missing() -> None:
    response, during = _run()

    assert GENERATED.fullmatch(response["X-Request-ID"])
    assert response["X-Request-ID"] == during


def test_keeps_a_valid_incoming_id() -> None:
    response, during = _run({"X-Request-ID": "nginx-7f3a.b_2"})

    assert response["X-Request-ID"] == during == "nginx-7f3a.b_2"


@pytest.mark.parametrize(
    "incoming",
    # The id is echoed in a header and written into log lines.
    ["x" * 129, "two words", "rid\n", "rid<script>", "r\u00edd"],
    ids=["too-long", "space", "trailing-newline", "markup", "non-ascii"],
)
def test_replaces_an_invalid_incoming_id(incoming: str) -> None:
    response, _ = _run({"X-Request-ID": incoming})

    assert GENERATED.fullmatch(response["X-Request-ID"])


def _stream(_request: HttpRequest) -> StreamingHttpResponse:
    def lines() -> Iterator[str]:
        yield request_id_var.get()

    return StreamingHttpResponse(lines())


urlpatterns = [path("stream/", _stream)]


@pytest.mark.urls(__name__)
def test_a_streaming_response_runs_under_the_id_until_it_is_sent() -> None:
    response = Client().get("/stream/", headers={"X-Request-ID": "rid-stream"})

    assert response.getvalue() == b"rid-stream"
    assert request_id_var.get() == NO_REQUEST_ID
