"""The OpenAPI document and the Swagger page (config/api.py)."""

from http import HTTPStatus
from typing import TYPE_CHECKING
from typing import Any

import pytest
from django.urls import reverse
from ninja.openapi.schema import OpenAPISchema

from config.api import api
from core.api.schemas import ERRORS
from core.api.throttling import AnonThrottle
from core.api.throttling import UserThrottle

if TYPE_CHECKING:
    from django.test import Client

    from apps.users.models import User


@pytest.mark.django_db
@pytest.mark.parametrize("route", ["api:openapi-json", "api:openapi-view"])
def test_the_schema_and_the_docs_are_for_staff(
    client: Client, user: User, admin_client: Client, route: str
) -> None:
    url = reverse(route)

    anonymous = client.get(url)
    client.force_login(user)
    not_staff = client.get(url)

    login = f"{reverse('admin:login')}?next={url}"
    assert (anonymous.status_code, anonymous["Location"]) == (HTTPStatus.FOUND, login)
    assert (not_staff.status_code, not_staff["Location"]) == (HTTPStatus.FOUND, login)
    assert admin_client.get(url).status_code == HTTPStatus.OK


def test_the_api_is_throttled() -> None:
    assert isinstance(api.throttle, list)
    assert [type(throttle) for throttle in api.throttle] == [AnonThrottle, UserThrottle]


def test_no_path_parameter_is_an_integer_pk() -> None:
    # Integer pks never leave the server: a path takes the public_id, a UUID.
    integers = [
        (operation["operationId"], parameter["name"])
        for path in api.get_openapi_schema()["paths"].values()
        for operation in path.values()
        for parameter in operation.get("parameters", [])
        if parameter["in"] == "path" and parameter["schema"].get("type") == "integer"
    ]

    assert integers == []


def test_every_operation_declares_the_shared_errors() -> None:
    # oasdiff does not flag a missing error response, so a view that forgets
    # **ERRORS would go unnoticed.
    paths = api.get_openapi_schema()["paths"]
    missing = [
        operation["operationId"]
        for path in paths.values()
        for operation in path.values()
        if not ERRORS.keys() <= operation["responses"].keys()
    ]

    assert paths
    assert missing == []


def test_two_components_of_the_contract_do_not_share_a_name(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Ninja keeps the last one: with a nested `Status` in two models, the contract
    # gives both the values of one of them. Name them TaskStatus and OrderStatus.
    clashes: list[str] = []
    add_definitions = OpenAPISchema.add_schema_definitions

    def checked(schema: OpenAPISchema, definitions: dict[str, Any]) -> None:
        clashes.extend(
            name
            for name, definition in definitions.items()
            if schema.schemas.get(name, definition) != definition
        )
        add_definitions(schema, definitions)

    monkeypatch.setattr(OpenAPISchema, "add_schema_definitions", checked)
    api.get_openapi_schema()

    assert clashes == []
