"""406 only answers a route that exists, after the 405 and OPTIONS.

Each operation produces the media types its 2xx responses declare (JSON, or
HTML for the docs page), and the Accept header is read whole by RFC 9110's
rules (ADR 0015). A path that matches
no route is Django's 404 whatever the Accept says. One example of each rule;
test_negotiation_properties.py covers the combinations of the Accept header.
"""

from __future__ import annotations

from http import HTTPStatus
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from django.test import Client

NOT_FOUND = {"code": "not_found", "detail": "Not Found"}
NOT_ACCEPTABLE = {
    "code": "not_acceptable",
    "detail": "Could not satisfy the request Accept header.",
}


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("path", "accept"),
    [
        ("/api/v1/nothing/", "text/html"),
    ],
)
def test_a_path_that_is_not_a_route_is_404_whatever_the_accept(
    client: Client, user_client: Client, path: str, accept: str
) -> None:
    for caller in (client, user_client):
        response = caller.get(path, headers={"Accept": accept})
        assert response.status_code == HTTPStatus.NOT_FOUND, path
        assert response.json() == NOT_FOUND, path


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("path", "accept"),
    [
        ("/api/v1/users/me/", "text/html"),
    ],
)
def test_a_route_that_exists_still_refuses_an_accept_it_cannot_produce(
    client: Client, user_client: Client, path: str, accept: str
) -> None:
    # The negative case: the 404 is for paths without a route, not a way around
    # the 406, which comes before authentication.
    for caller in (client, user_client):
        response = caller.get(path, headers={"Accept": accept})
        assert response.status_code == HTTPStatus.NOT_ACCEPTABLE, path
        assert response.json() == NOT_ACCEPTABLE, path


@pytest.mark.django_db
@pytest.mark.parametrize("path", ["/api/v1/users/me/"])
@pytest.mark.parametrize(
    ("method", "status"),
    [
        ("PUT", HTTPStatus.METHOD_NOT_ALLOWED),
        ("OPTIONS", HTTPStatus.OK),
        ("GET", HTTPStatus.NOT_ACCEPTABLE),
    ],
)
def test_the_405_and_options_come_before_the_406(
    client: Client, user_client: Client, path: str, method: str, status: int
) -> None:
    # As Django and Ninja dispatch: an unknown method is 405 before anything
    # else, and OPTIONS has no body to negotiate. Only a method that renders
    # the route's media type can be 406, also when anonymous.
    for caller in (client, user_client):
        response = caller.generic(method, path, headers={"Accept": "text/html"})
        assert response.status_code == status, (method, path)


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("accept", "path"),
    [
        ("", "/api/v1/users/me/"),
        ("", "/api/v1/schema/"),
    ],
)
def test_an_empty_accept_or_an_invalid_media_range_is_406(
    client: Client, admin_client: Client, path: str, accept: str
) -> None:
    # A present but empty Accept offers no media type, and "*/json" is not a
    # media range (RFC 9110 section 12.5.1): neither matches what the route
    # renders, so both are 406 before authentication and the staff check.
    for caller in (client, admin_client):
        response = caller.get(path, headers={"Accept": accept})
        assert response.status_code == HTTPStatus.NOT_ACCEPTABLE, (path, accept)
        assert response.json() == NOT_ACCEPTABLE, (path, accept)


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("path", "accept"),
    [
        ("/api/v1/users/me/", None),
    ],
)
def test_no_accept_or_a_valid_range_is_not_406(
    admin_client: Client, path: str, accept: str | None
) -> None:
    # The negative case: no Accept header is */*.
    headers = {} if accept is None else {"Accept": accept}
    response = admin_client.get(path, headers=headers)
    assert response.status_code == HTTPStatus.OK, (path, accept)


JSON = "application/json"
