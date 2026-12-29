"""Another server: OAuth client credentials (docs/clients.md#another-server)."""

import re
from http import HTTPStatus
from typing import TYPE_CHECKING

import pytest
from allauth.idp.oidc.adapter import get_adapter
from allauth.idp.oidc.models import Client as OAuthClient
from django.urls import path
from ninja import NinjaAPI

from config.urls import urlpatterns as project_urlpatterns
from core.api.auth import ClientRequest, ClientToken
from core.api.exceptions import register_exception_handlers
from core.tests.accounts import oauth_client, post_client_login

if TYPE_CHECKING:
    from django.test import Client
    from pytest_django.fixtures import Settings

pytestmark = [pytest.mark.django_db, pytest.mark.urls(__name__)]

api = NinjaAPI(urls_namespace="test-client-token")
register_exception_handlers(api)


@api.get("/stock/", auth=ClientToken(scope="stock:read"))
def _stock(request: ClientRequest) -> dict[str, object]:
    return {"client": request.auth.client_id, "user": request.user.is_authenticated}


@api.get("/orders/", auth=ClientToken(scope="orders:write"))
def _orders(request: ClientRequest) -> None:
    return None


urlpatterns = [path("machine/", api.urls), *project_urlpatterns]


@pytest.fixture
def erp(settings: Settings) -> tuple[str, str]:
    """The id and secret of a client that may read the stock."""
    settings.IDP_OIDC_SCOPE_CHOICES = ["stock:read", "orders:write"]
    return oauth_client("stock:read")


def test_a_server_reaches_only_what_its_scope_opens(
    client: Client, erp: tuple[str, str]
) -> None:
    token = post_client_login(*erp).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    stock = client.get("/machine/stock/", headers=headers)

    assert stock.json() == {"client": erp[0], "user": False}
    for url in ("/machine/orders/", "/api/v1/users/me/"):
        refused = client.get(url, headers=headers)
        assert refused.status_code == HTTPStatus.UNAUTHORIZED


def test_a_wrong_secret_gets_no_token(erp: tuple[str, str]) -> None:
    response = post_client_login(erp[0], "wrong")

    assert response.status_code == HTTPStatus.UNAUTHORIZED
    assert response.json() == {"error": "invalid_client"}


def test_a_generated_secret_needs_no_escaping() -> None:
    assert re.fullmatch(r"[A-Za-z0-9_-]{43}", get_adapter().generate_client_secret())


def test_deleting_the_client_ends_its_tokens(
    client: Client, erp: tuple[str, str]
) -> None:
    token = post_client_login(*erp).json()["access_token"]

    OAuthClient.objects.get(pk=erp[0]).delete()

    response = client.get(
        "/machine/stock/", headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == HTTPStatus.UNAUTHORIZED


@pytest.mark.parametrize("page", ["authorize", "device", "logout"])
def test_the_pages_for_people_are_not_mounted(client: Client, page: str) -> None:
    assert client.get(f"/identity/o/{page}").status_code == HTTPStatus.NOT_FOUND


def test_the_schema_publishes_a_bearer_token() -> None:
    schemes = api.get_openapi_schema()["components"]["securitySchemes"]

    assert schemes["ClientToken"]["type"] == "http"
    assert schemes["ClientToken"]["scheme"] == "bearer"
