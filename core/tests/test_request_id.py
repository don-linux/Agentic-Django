from __future__ import annotations

import re
from typing import TYPE_CHECKING
from typing import Any
from typing import override

import pytest
import sentry_sdk
from django.http import HttpResponse
from django.test import RequestFactory
from sentry_sdk.transport import Transport

from core.middleware import NO_REQUEST_ID
from core.middleware import RequestIdMiddleware
from core.middleware import request_id_var

if TYPE_CHECKING:
    from django.http import HttpRequest
    from django.http import HttpResponseBase
    from sentry_sdk.envelope import Envelope

GENERATED = re.compile(r"[0-9a-f]{32}")


def _run(
    headers: dict[str, str] | None = None,
) -> tuple[HttpRequest, HttpResponseBase, str]:
    seen: dict[str, str] = {}

    def view(request: HttpRequest) -> HttpResponse:
        seen["during"] = request_id_var.get()
        return HttpResponse("ok")

    request = RequestFactory().get("/", headers=headers or {})
    response = RequestIdMiddleware(view)(request)
    return request, response, seen["during"]


def test_generates_an_id_when_missing() -> None:
    request, response, during = _run()

    assert GENERATED.fullmatch(response["X-Request-ID"])
    assert response["X-Request-ID"] == during
    # request_id_var is the only home of the id (core/middleware.py).
    assert not hasattr(request, "request_id")


def test_keeps_a_valid_incoming_id() -> None:
    _, response, during = _run({"X-Request-ID": "nginx-7f3a.b_2"})

    assert response["X-Request-ID"] == during == "nginx-7f3a.b_2"


@pytest.mark.parametrize("incoming", ["has space", "x" * 129, "semi;colon", ""])
def test_replaces_an_invalid_incoming_id(incoming: str) -> None:
    _, response, _ = _run({"X-Request-ID": incoming})

    assert GENERATED.fullmatch(response["X-Request-ID"])


def test_resets_the_context_after_the_request() -> None:
    _run()

    assert request_id_var.get() == "-"


class _Capture(Transport):
    """Keeps the events instead of sending them."""

    def __init__(self) -> None:
        super().__init__()
        self.events: list[dict[str, Any]] = []

    @override
    def capture_envelope(self, envelope: Envelope) -> None:
        event = envelope.get_event()
        if event is not None:
            self.events.append(dict(event))


def test_an_event_sent_during_the_request_carries_its_id() -> None:
    capture = _Capture()

    def view(_request: HttpRequest) -> HttpResponse:
        sentry_sdk.capture_message("inside the view")
        return HttpResponse("ok")

    # A client on an isolation scope only: no integration, nothing global.
    with sentry_sdk.isolation_scope() as scope:
        scope.set_client(
            sentry_sdk.Client(
                dsn="https://public@sentry.tests.invalid/1",
                transport=capture,
                default_integrations=False,
            )
        )
        response = RequestIdMiddleware(view)(RequestFactory().get("/"))

    [event] = capture.events
    assert event["tags"] == {"request_id": response["X-Request-ID"]}


def test_resets_the_context_when_the_view_raises() -> None:
    def view(_request: HttpRequest) -> HttpResponse:
        msg = "view boom"
        raise RuntimeError(msg)

    request = RequestFactory().get("/")
    with pytest.raises(RuntimeError, match="view boom"):
        RequestIdMiddleware(view)(request)

    assert request_id_var.get() == NO_REQUEST_ID
